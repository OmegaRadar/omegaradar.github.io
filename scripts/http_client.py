"""HTTP compartilhado: limites por origem, cache condicional e respeito a Retry-After."""
from __future__ import annotations
import datetime as dt
import email.utils
import hashlib
import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

AGENT = "OmegaRadarBot/1.1 (https://github.com/OmegaRadar/OmegaRadar)"
CACHE = Path(__file__).resolve().parents[1] / ".radar-cache"
RATE = {"api.tvmaze.com": 1.0, "api.themoviedb.org": 5.0}
TIMEOUT = 30
MAX_BODY = 25 * 1024 * 1024
_lock = threading.Lock()
_next = {}
_paused = {}


class HTTPFailure(RuntimeError):
    def __init__(self, status, url, text=""):
        self.status = status
        super().__init__(f"HTTP {status}: {urllib.parse.urlsplit(url).netloc}{urllib.parse.urlsplit(url).path} {text}".strip())


def wait_slot(host):
    """Reserve as requisições sem ultrapassar a taxa, mesmo com threads."""
    while True:
        with _lock:
            now = time.monotonic()
            wait = max(_next.get(host, 0), _paused.get(host, 0)) - now
            if wait <= 0:
                _next[host] = now + 1.0 / RATE.get(host, 1.0)
                return
            if wait > 120:
                raise RuntimeError(f"{host}: pausa longa exigida pela origem; tentar próxima coleta.")
        time.sleep(min(wait, 1.0))


def retry_seconds(value, attempt):
    if value:
        try:
            return max(1, int(value))
        except ValueError:
            try:
                stamp = email.utils.parsedate_to_datetime(value)
                return max(1, (stamp - dt.datetime.now(dt.timezone.utc)).total_seconds())
            except (ValueError, TypeError, OverflowError):
                pass
    return 2 ** attempt + 3


def cached_paths(url):
    key = hashlib.sha256(url.encode()).hexdigest()
    return CACHE / (key + ".body"), CACHE / (key + ".json")


def load_cached(url):
    body, meta = cached_paths(url)
    try:
        return body.read_bytes(), json.loads(meta.read_text())
    except (OSError, ValueError):
        return None, {}


def save_cached(url, data, headers):
    values = {k: headers.get(k) for k in ("ETag", "Last-Modified") if headers.get(k)}
    if not values:
        return
    CACHE.mkdir(parents=True, exist_ok=True)
    body, meta = cached_paths(url)
    # A gravação é atômica; o mesmo URL não é coletado simultaneamente.
    tmp = body.with_suffix(".part")
    tmp.write_bytes(data)
    tmp.replace(body)
    mt = meta.with_suffix(".partmeta")
    mt.write_text(json.dumps(values))
    mt.replace(meta)


def fetch(url, headers=None, *, cache=True, max_body=MAX_BODY, retries=3):
    """Cache apenas mediante validadores HTTP; nunca substitui erro por dado antigo silenciosamente."""
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError("Apenas origens HTTPS configuradas são aceitas.")
    host = parsed.hostname
    body, meta = load_cached(url) if cache else (None, {})
    request_headers = {"User-Agent": AGENT, "Accept": "*/*", **(headers or {})}
    if body is not None:
        for k, v in meta.items():
            request_headers[{"ETag": "If-None-Match", "Last-Modified": "If-Modified-Since"}[k]] = v
    for attempt in range(retries + 1):
        wait_slot(host)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=request_headers), timeout=TIMEOUT) as res:
                data = res.read(max_body + 1)
                if len(data) > max_body:
                    raise RuntimeError(f"Resposta acima do limite: {host}")
                if cache:
                    save_cached(url, data, res.headers)
                return data
        except urllib.error.HTTPError as exc:
            if exc.code == 304 and body is not None:
                return body
            if exc.code not in (429, 500, 502, 503, 504):
                raise HTTPFailure(exc.code, url) from exc
            delay = retry_seconds(exc.headers.get("Retry-After"), attempt)
            if exc.code == 429 or exc.headers.get("Retry-After"):
                with _lock:
                    _paused[host] = max(_paused.get(host, 0), time.monotonic() + delay)
            if attempt >= retries:
                raise HTTPFailure(exc.code, url) from exc
            if delay > 120:
                raise HTTPFailure(exc.code, url, "origem solicitou espera longa; manter última coleta") from exc
            time.sleep(delay)
        except (OSError, TimeoutError) as exc:
            if attempt >= retries:
                raise RuntimeError(f"Falha na rede: {host} ({type(exc).__name__})") from exc
            time.sleep(2 ** attempt + 1)
    raise RuntimeError(f"Falha: {host}")
