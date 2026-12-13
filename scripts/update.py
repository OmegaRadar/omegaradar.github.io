#!/usr/bin/env python3
"""OmegaRadar: coleta feeds documentados, sem chaves no navegador."""
from __future__ import annotations
import argparse
import concurrent.futures
import datetime as dt
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path
from zoneinfo import ZoneInfo
from http_client import fetch, HTTPFailure
from localize_titles import tmdb_title_profile, apply_profile, item_profile

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "site" / "data"
CONFIG = ROOT / "config.json"
BR = ZoneInfo("America/Sao_Paulo")
TODAY = dt.datetime.now(BR).date()
NOW = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
TMDB = "https://api.themoviedb.org/3"
TVMAZE = "https://api.tvmaze.com"
TOKEN = os.getenv("TMDB_READ_TOKEN", "").strip()
CONFIG_DATA = json.loads(CONFIG.read_text()) if CONFIG.exists() else {}
PAST = int(CONFIG_DATA.get("past_days", 30))
FUTURE = int(CONFIG_DATA.get("future_days", 730))
START, END = (TODAY - dt.timedelta(days=PAST)).isoformat(), (TODAY + dt.timedelta(days=FUTURE)).isoformat()


def get_json(url, params=None, tmdb=False, allow_404=False):
    if params:
        url += "?" + urllib.parse.urlencode(params,doseq=True)
    headers = {"Accept": "application/json"}
    if tmdb:
        headers["Authorization"] = "Bearer " + TOKEN
    try:
        return json.loads(fetch(url, headers=headers))
    except HTTPFailure as e:
        if e.status == 404 and allow_404:
            return None
        raise


def tmdb(path, **params):
    return get_json(TMDB + path, {"language": "pt-BR", **params}, tmdb=True)


def read(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def date(value):
    if isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value[:10]):
        try:
            return dt.date.fromisoformat(value[:10]).isoformat()
        except ValueError:
            pass
    return None


def plain(value):
    return " ".join(html.unescape(re.sub(r"<[^>]*>", " ", value or "")).split())


def synopsis(value):
    value = plain(value)
    return value if len(value) <= 420 else value[:417].rsplit(" ", 1)[0] + "…"


def title(value):
    return None if not value or value.strip().lower() in {"tba", "tbd", "to be announced", "to be determined"} else value.strip()


def episode_title(value, number):
    value = title(value)
    return None if value and re.fullmatch(r"(?i)(episode|epis[oó]dio)\s*#?\s*"+str(number), value) else value


def release(kind, when, region, source, url, provider=None, status=None, precision="day", **extra):
    return {"kind": kind, "date": when, "precision": precision, "region": region,
            "status": status or ("prevista" if when else "por_definir"),
            "provider": provider, "source": source, "url": url, **extra}


def record(id, kind, name, original, year, imdb, poster, summary, url, **extra):
    return {"id": id, "kind": kind, "title": name, "original_title": original,
            "year": year, "imdb": imdb, "poster": poster, "synopsis": summary,
            "url": url, "releases": [], "seasons": [], "availability": [], **extra}


def year_from(value):
    return (date(value) or "")[:4] or None


def tv_episode(ep, region, channel, kind):
    stamp = ep.get("airstamp") if ep.get("airtime") else None
    when, time_br = date(ep.get("airdate")), None
    if stamp:
        try:
            converted = dt.datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone(BR)
            when, time_br = converted.date().isoformat(), converted.strftime("%H:%M")
        except (ValueError, TypeError):
            stamp = None
    return {"number": ep.get("number"), "title": episode_title(ep.get("name"), ep.get("number")),
            "title_language": "original", "date": when, "original_date": date(ep.get("airdate")),
            "time_br": time_br, "original_time": ep.get("airtime") or None, "timestamp": stamp,
            "duration": ep.get("runtime"), "region": region, "provider": channel, "kind": kind,
            "status": "prevista" if when else "por_definir", "source": "TVmaze", "url": ep.get("url")}


def discovery_windows():
    """Non-overlapping near, medium and distant windows through the configured horizon."""
    today = TODAY.isoformat()
    near_end = min(END, (TODAY + dt.timedelta(days=180)).isoformat())
    windows = [(START, near_end, int(CONFIG_DATA.get("tmdb_pages_per_query", 5)))]
    # Far releases have their own pages instead of competing with near releases.
    far_pages = int(CONFIG_DATA.get("tmdb_far_pages_per_query", 2))
    start = dt.date.fromisoformat(near_end) + dt.timedelta(days=1)
    while start.isoformat() <= END:
        if start <= TODAY + dt.timedelta(days=365):
            end = min(dt.date.fromisoformat(END), TODAY + dt.timedelta(days=365))
        else:
            end = min(dt.date.fromisoformat(END), start + dt.timedelta(days=364))
        windows.append((start.isoformat(), end.isoformat(), far_pages))
        start = end + dt.timedelta(days=1)
    return windows


def tvmaze_ranked(groups, shows):
    def rank(sid):
        show = shows[sid]
        return (0 if ((show.get("webChannel") or show.get("network") or {}).get("country") or {}).get("code") == "BR" else
                1 if show.get("webChannel") and not show["webChannel"].get("country") else 2,
                -(show.get("weight") or 0), sid)
    near_end = min(END, (TODAY + dt.timedelta(days=180)).isoformat())
    near, far = [], []
    for sid in sorted(groups, key=rank):
        dates = [d for ep in groups[sid] if (d := date(ep.get("airdate")))]
        (near if any(d <= near_end for d in dates) else far).append(sid)
    total = max(0, int(CONFIG_DATA.get("tvmaze_max_shows", 220)))
    near_quota = min(total, max(0, int(CONFIG_DATA.get("tvmaze_near_min_shows", 140))))
    # Reserve the previous near-term capacity, then spend remaining slots on
    # distant schedules. If there are few distant shows, fill with near shows.
    selected = near[:near_quota]
    selected.extend(far[:total-len(selected)])
    selected.extend(near[near_quota:near_quota+total-len(selected)])
    return selected


def upcoming_dates(item):
    today = TODAY.isoformat()
    dates = [e.get("date") for e in item.get("releases", [])]
    dates += [s.get("premiere") for s in item.get("seasons", [])]
    dates += [e.get("date") for s in item.get("seasons", []) for e in s.get("episodes", [])]
    return sorted(d for d in dates if d and today <= d <= END)


def tvmaze_collect(raw=None, enrich=True):
    events = raw if raw is not None else get_json(TVMAZE + "/schedule/full")
    if not isinstance(events, list) or not events:
        raise RuntimeError("TVmaze retornou agenda vazia.")
    # A agenda completa tem cache de 24 h; a agenda diária complementa datas próximas.
    if raw is None:
        by_ep={e["id"]:e for e in events}
        for offset in range(-7,4):
            d=(TODAY+dt.timedelta(days=offset)).isoformat()
            for endpoint,params in [("/schedule/web",{"date":d}),("/schedule",{"country":"BR","date":d})]:
                try:
                    for ep in get_json(TVMAZE+endpoint,params):
                        show=ep.get("show") or ep.get("_embedded",{}).get("show")
                        if show:
                            ep["_embedded"]={"show":show}
                            by_ep[ep["id"]]=ep
                except RuntimeError as e:
                    print(f"Agenda diária TVmaze: {e}",file=sys.stderr)
        events=list(by_ep.values())
    groups = defaultdict(list)
    shows = {}
    for ep in events:
        show = ep.get("_embedded", {}).get("show")
        when = date(ep.get("airdate"))
        if not show or not when or not START <= when <= END or ep.get("number") is None or ep.get("season", 0) <= 0:
            continue
        if show.get("type") not in ("Scripted", "Animation", "Reality", "Documentary", "Variety"):
            continue
        chan = show.get("webChannel") or show.get("network") or {}
        region = (chan.get("country") or {}).get("code") or "GLOBAL"
        # TV local internacional só para séries roteirizadas/animações; demais apenas BR ou web global.
        if region not in ("BR", "GLOBAL") and not show.get("webChannel") and show.get("type") not in ("Scripted", "Animation"):
            continue
        groups[show["id"]].append(ep)
        shows[show["id"]] = show
    ranked = tvmaze_ranked(groups, shows)
    old_items=read(DATA/"tvmaze.json",{}).get("items",[])
    old_by_id={int(x["id"].split(":")[1]):x for x in old_items}
    tracked=set(CONFIG_DATA.get("watchlist_tvmaze",[]))
    if enrich:
        # Se uma série some da agenda após ter datas futuras, consultar diretamente
        # por um ciclo limitado, para detectar adiamentos sem data.
        missing = [(dates[0], sid) for sid, x in old_by_id.items()
                   if sid not in groups and (dates := upcoming_dates(x))]
        limit = max(0, int(CONFIG_DATA.get("tvmaze_recheck_max_shows", 35)))
        tracked.update(sid for _, sid in sorted(missing)[:limit])
        for sid in sorted(tracked):
            if sid not in ranked:
                try:
                    shows[sid]=get_json(f"{TVMAZE}/shows/{sid}")
                    ranked.append(sid)
                except RuntimeError as e:
                    print(f"TVmaze série acompanhada {sid}: {e}", file=sys.stderr)
    items = []
    for sid in ranked:
        s = shows[sid]
        web, network = s.get("webChannel"), s.get("network")
        chan = web or network or {}
        region = (chan.get("country") or {}).get("code") or ("GLOBAL" if web else None)
        kind = "streaming" if web else "tv"
        name = chan.get("name")
        item = record(f"tvmaze:{sid}", "series", s["name"], s["name"], year_from(s.get("premiered")),
                      (s.get("externals") or {}).get("imdb"), (s.get("image") or {}).get("medium"),
                      None, s["url"], source="TVmaze", summary_original=synopsis(s.get("summary")),
                      summary_language="original", trailer=None, duration=s.get("averageRuntime") or s.get("runtime"),
                      official_site=s.get("officialSite"), platform=name, platform_region=region,
                      original_language="pt" if s.get("language")=="Portuguese" else None)
        grouped = defaultdict(list)
        for ep in groups[sid]:
            grouped[ep["season"]].append(ep)
        seasons_data = {}
        all_details = None
        if enrich:
            try:
                full_show=get_json(f"{TVMAZE}/shows/{sid}",{"embed[]":["seasons","episodes"]})
                embedded=full_show.get("_embedded",{})
                seasons_data={x["number"]:x for x in embedded.get("seasons",[]) if x.get("number",0)>0}
                all_details=embedded.get("episodes")
                if not grouped and sid in old_by_id:
                    for old_season in old_by_id[sid].get("seasons",[]):
                        grouped[old_season["number"]]=[]
                if sid in tracked and not grouped and seasons_data:
                    grouped[max(seasons_data)]=[]
            except RuntimeError as e:
                print(f"TVmaze detalhes {sid}: {e}",file=sys.stderr)
        if not grouped and sid in old_by_id and all_details is None:
            item["seasons"]=old_by_id[sid].get("seasons",[])
        for n, available in sorted(grouped.items()):
            season_meta = seasons_data.get(n) or {}
            eps = available
            complete = False
            if isinstance(all_details,list):
                full=[e for e in all_details if e.get("season")==n and e.get("number") is not None]
                # O detalhe é mais recente que a agenda completa em cache.
                by_id={e["id"]:e for e in available}
                by_id.update({e["id"]:e for e in full})
                eps=list(by_id.values())
                complete=bool(full)
            records = sorted((tv_episode(e, region, name, kind) for e in eps), key=lambda x: x["number"])
            total = season_meta.get("episodeOrder")
            item["seasons"].append({"number": n, "total": total if isinstance(total, int) and total > 0 else None,
                                    "schedule_complete": complete, "episodes": records})
        items.append(item)
    return items


def poster(path):
    return "https://image.tmdb.org/t/p/w342" + path if isinstance(path, str) and path.startswith("/") else None


def trailer(data):
    candidates = [v for v in data.get("results", []) if v.get("site") == "YouTube"
                  and v.get("type") in ("Trailer", "Teaser") and re.fullmatch(r"[\w-]{11}", v.get("key", ""))]
    candidates.sort(key=lambda v: (v.get("iso_639_1") == "pt", v.get("type") == "Trailer", v.get("official", False), v.get("published_at", "")), reverse=True)
    return "https://www.youtube.com/watch?v=" + candidates[0]["key"] if candidates else None


def providers(data):
    br = data.get("results", {}).get("BR", {})
    labels = {"flatrate": "Assinatura", "free": "Gratuito", "ads": "Com anúncios", "rent": "Aluguel", "buy": "Compra"}
    return [{"name": p["provider_name"], "mode": label, "region": "BR", "url": br.get("link"), "source": "JustWatch via TMDB"}
            for k, label in labels.items() for p in br.get(k, []) if p.get("provider_name")]


def tmdb_discover(kind, *, max_pages=None, **params):
    ids = []
    max_pages = max(0, int(max_pages if max_pages is not None else CONFIG_DATA.get("tmdb_pages_per_query", 5)))
    for page in range(1, max_pages + 1):
        d = tmdb(f"/discover/{kind}", page=page, sort_by="popularity.desc", include_adult="false", **params)
        ids.extend(x["id"] for x in d.get("results", []) if x.get("id"))
        if page >= d.get("total_pages", 1):
            break
    return ids


def tmdb_summary(d):
    trans=d.get("translations",{}).get("translations",[])
    pt=next((x.get("data",{}).get("overview") for x in trans if x.get("iso_639_1")=="pt" and x.get("iso_3166_1")=="BR" and x.get("data",{}).get("overview")),None)
    if not pt:
        pt=next((x.get("data",{}).get("overview") for x in trans if x.get("iso_639_1")=="pt" and x.get("data",{}).get("overview")),None)
    if not pt and d.get("original_language")=="pt":
        pt=d.get("overview")
    return synopsis(pt) or None

def tmdb_movie(mid):
    d = tmdb(f"/movie/{mid}", append_to_response="release_dates,watch/providers,videos,external_ids,translations,alternative_titles")
    url = f"https://www.themoviedb.org/movie/{mid}"
    original = d.get("original_title")
    item = record(f"tmdb:movie:{mid}", "movie", d.get("title") or original, original, year_from(d.get("release_date")),
                  d.get("imdb_id") or d.get("external_ids", {}).get("imdb_id"), poster(d.get("poster_path")),
                  tmdb_summary(d), url, source="TMDB", summary_original=synopsis(d.get("overview")) or None, duration=d.get("runtime") or None,
                  trailer=trailer(d.get("videos", {})), tmdb_id=mid)
    apply_profile(item, tmdb_title_profile(d, "movie"))
    local = []
    foreign = []
    for country in d.get("release_dates", {}).get("results", []):
        reg = country.get("iso_3166_1")
        for r in country.get("release_dates", []):
            k = {2: "cinema", 3: "cinema", 4: "digital"}.get(r.get("type"))
            when = date(r.get("release_date"))
            if k and when:
                (local if reg == "BR" else foreign).append(release(k, when, reg, "TMDB", url))
    # A descoberta pode devolver um clássico por causa de um relançamento.
    # Nunca escolher a primeira estreia histórica como se fosse a data atual.
    tracked = mid in CONFIG_DATA.get("watchlist_movies", [])
    item["tracked"] = tracked
    today = TODAY.isoformat()
    def in_radar(r):
        return START <= r["date"] and (tracked or r["date"] <= END)
    for k in ("cinema", "digital"):
        relevant = [r for r in local + foreign if r["kind"] == k and in_radar(r)]
        # Manter uma data recente e uma futura por modalidade, preferindo o BR
        # dentro de cada período. Assim a estreia recente não oculta a próxima.
        for slot, candidates in (
            ("recent", [r for r in relevant if r["date"] < today]),
            ("upcoming", [r for r in relevant if r["date"] >= today]),
        ):
            if not candidates:
                continue
            candidates = [r for r in candidates if r["region"] == "BR"] or candidates
            if slot == "recent":
                selected = max(candidates, key=lambda r: (r["date"], r["region"] == "US"))
            else:
                selected = min(candidates, key=lambda r: (r["date"], r["region"] != "US"))
            selected = {**selected, "release_slot": slot}
            # Uma data antiga no mesmo país não é a data do novo evento.
            if k == "cinema" and any(
                r["kind"] == k and r["region"] == selected["region"]
                and (dt.date.fromisoformat(selected["date"]) - dt.date.fromisoformat(r["date"])).days >= 365
                for r in local + foreign
            ):
                selected["note"] = "A fonte registra uma exibição anterior nesta região. Esta é a nova data informada (possível relançamento)."
            item["releases"].append(selected)
        if not any(r["kind"] == k and r["region"] == "BR" for r in item["releases"]):
            item["releases"].append(release(k, None, "BR", "TMDB", url))
    primary = date(d.get("release_date"))
    if primary and START <= primary and (tracked or primary <= END) and not any(
        r.get("date") for r in item["releases"]
    ):
        item["releases"].append(release("release", primary, None, "TMDB", url,
            note="Data principal da fonte; região e modalidade não identificadas."))
    item["availability"] = providers(d.get("watch/providers", {}))
    # Data digital genérica não é data de estreia de streaming/assinatura.
    item["releases"].append(release("streaming", None, "BR", "TMDB", url))
    return item


def tmdb_series(sid):
    d = tmdb(f"/tv/{sid}", append_to_response="watch/providers,videos,external_ids,translations,alternative_titles")
    url = f"https://www.themoviedb.org/tv/{sid}"
    item = record(f"tmdb:tv:{sid}", "series", d.get("name") or d.get("original_name"), d.get("original_name"),
                  year_from(d.get("first_air_date")), d.get("external_ids", {}).get("imdb_id"), poster(d.get("poster_path")),
                  tmdb_summary(d), url, source="TMDB", summary_original=synopsis(d.get("overview")) or None, duration=(d.get("episode_run_time") or [None])[0],
                  trailer=trailer(d.get("videos", {})), tmdb_id=sid)
    apply_profile(item, tmdb_title_profile(d, "series"))
    item["availability"] = providers(d.get("watch/providers", {}))
    # A data de exibição TMDB não prova a data ou o horário de estreia no Brasil.
    interesting = {x.get("season_number") for x in d.get("seasons", []) if x.get("season_number",0) > 0
                   and date(x.get("air_date")) and START <= date(x["air_date"]) <= END}
    for x in (d.get("next_episode_to_air") or {}, d.get("last_episode_to_air") or {}):
        if x.get("season_number", 0) > 0 and (not x.get("air_date") or START <= (date(x.get("air_date")) or "") <= END):
            interesting.add(x["season_number"])
    if not interesting and d.get("in_production"):
        numbers = [x["season_number"] for x in d.get("seasons", []) if x.get("season_number", 0) > 0]
        if numbers:
            interesting.add(max(numbers))
    metas = {x.get("season_number"): x for x in d.get("seasons", [])}
    next_season = (d.get("next_episode_to_air") or {}).get("season_number")
    last_season = (d.get("last_episode_to_air") or {}).get("season_number")
    # Do not let seasons announced far ahead crowd out the current/next season.
    def season_rank(n):
        when = date(metas.get(n, {}).get("air_date"))
        return (0 if n == next_season else 1 if n == last_season else 2,
                abs((dt.date.fromisoformat(when) - TODAY).days) if when else 99999, n)
    detail_limit = max(0, int(CONFIG_DATA.get("tmdb_max_season_details", 4)))
    details = set(sorted(interesting, key=season_rank)[:detail_limit])
    for n in sorted(interesting):
        meta = metas.get(n, {})
        if n not in details:
            premiere = date(meta.get("air_date"))
            item["seasons"].append({"number": n, "total": meta.get("episode_count") or None,
                                    "schedule_complete": False, "episodes": [], "premiere": premiere})
            if premiere:
                item["releases"].append(release("series", premiere, None, "TMDB", f"{url}/season/{n}", season=n))
            continue
        sd = tmdb(f"/tv/{sid}/season/{n}")
        episodes = [{"number": e.get("episode_number"), "title": episode_title(e.get("name"), e.get("episode_number")),
                     "title_language": "pt-BR/fornecido", "date": date(e.get("air_date")), "time_br": None,
                     "duration": e.get("runtime") or None, "region": None, "provider": None, "kind": "series",
                     "status": "prevista" if date(e.get("air_date")) else "por_definir",
                     "source": "TMDB", "url": f"{url}/season/{n}/episode/{e.get('episode_number')}"}
                    for e in sd.get("episodes", []) if e.get("episode_number") is not None]
        item["seasons"].append({"number": n, "total": meta.get("episode_count") or None,
                                "schedule_complete": True, "episodes": episodes,
                                "premiere": date(sd.get("air_date"))})
    if not item["seasons"]:
        item["releases"].append(release("series", date(d.get("first_air_date")), None, "TMDB", url))
    return item


def tmdb_collect():
    movie_ids = set(CONFIG_DATA.get("watchlist_movies", []))
    series_ids = set(CONFIG_DATA.get("watchlist_series", []))
    previously_scheduled = set()
    for start, end, pages in discovery_windows():
        future_start = max(start, TODAY.isoformat())
        # The same five discovery types as before, with independent budgets
        # for 0–180 days, 181–365 days and the second year.
        for k in ("2|3", "4"):
            movie_ids.update(tmdb_discover("movie", max_pages=pages, region="BR", with_release_type=k,
                                           **{"release_date.gte": start, "release_date.lte": end}))
        if future_start <= end:
            movie_ids.update(tmdb_discover("movie", max_pages=pages, **{"primary_release_date.gte": future_start, "primary_release_date.lte": end}))
        series_ids.update(tmdb_discover("tv", max_pages=pages, **{"air_date.gte": start, "air_date.lte": end}))
        if future_start <= end:
            series_ids.update(tmdb_discover("tv", max_pages=pages, **{"first_air_date.gte": future_start, "first_air_date.lte": end}))
    # Only additional rechecks consume this budget. Prefer the nearest dates
    # regardless of the source feed's numeric ID order.
    missing = []
    for old in read(DATA/"tmdb.json", {}).get("items", []):
        tid = old.get("tmdb_id")
        dates = upcoming_dates(old)
        if not tid or not dates:
            continue
        ids = movie_ids if old["kind"] == "movie" else series_ids
        if old["kind"] == "movie":
            previously_scheduled.add(tid)
        if tid not in ids:
            missing.append((dates[0], old["kind"], tid))
    limit = max(0, int(CONFIG_DATA.get("tmdb_recheck_max_titles", 180)))
    for _, kind, tid in sorted(missing)[:limit]:
        (movie_ids if kind == "movie" else series_ids).add(tid)
    jobs = [(tmdb_movie, x) for x in sorted(movie_ids)] + [(tmdb_series, x) for x in sorted(series_ids)]
    # Limite baixo e retry de 429.
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        collected = list(pool.map(lambda job: job[0](job[1]), jobs))
    # Não publicar filmes cuja única data era uma estreia histórica. Títulos
    # acompanhados ou com data futura anteriormente conhecida podem ficar
    # "Por definir" se a fonte retirar a data.
    return [x for x in collected if x["kind"] != "movie" or x.get("tracked")
            or x.get("tmdb_id") in previously_scheduled
            or any(r.get("date") for r in x["releases"])]


def event_dates(item):
    out = {}
    for r in item.get("releases", []):
        key=f"{r['kind']}:{r.get('region')}:{r.get('provider')}"
        if r.get("season"):key+=f":T{r['season']}"
        if r.get("release_slot"):key+=f":{r['release_slot']}"
        if str(item.get("id","")).startswith(("rss_","wikipedia:")):key+=f":{r.get('source')}"
        out[key] = (r.get("date"), r.get("precision"), r.get("status"))
    for s in item.get("seasons", []):
        for e in s.get("episodes", []):
            out[f"T{s['number']}E{e['number']}:{e.get('region')}"] = (e.get("date"), e.get("time_br"), e.get("status"))
    return out


def save_feed(name, items):
    path = DATA / f"{name}.json"
    old = read(path, {})
    prev = {x["id"]: x for x in old.get("items", [])}
    changes = []
    for item in items:
        previous = prev.get(item["id"])
        if previous:
            # Preserve verified aliases and identifiers even when a metadata
            # request or the cache is temporarily unavailable.
            apply_profile(item, item_profile(previous), prefer_equal=False)
        before = event_dates(previous) if previous else {}
        for key, new in event_dates(item).items():
            if key in before and before[key] != new:
                changes.append({"id": item["id"], "title": item["title"], "event": key,
                                "previous": before[key], "current": new, "detected_at": NOW})
    prior = old.get("changes", [])
    cutoff = (TODAY - dt.timedelta(days=30)).isoformat()
    prior = [c for c in prior if c.get("detected_at", "")[:10] >= cutoff]
    write(path, {"source": name, "updated_at": NOW, "items": items, "changes": (changes + prior)[:500]})
    print(f"{name}: {len(items)} títulos, {len(changes)} alterações.")


def main():
    # Expose the current module so collectors use the identical configuration and clock.
    sys.modules.setdefault("update", sys.modules[__name__])
    from web_sources import rss_collect, wikipedia_collect, RSS_SOURCES
    web_jobs = [(name, lambda name=name: rss_collect(name)) for name in RSS_SOURCES]
    web_jobs.append(("wikipedia", wikipedia_collect))
    p = argparse.ArgumentParser()
    p.add_argument("--tvmaze-file", type=Path, help="Agenda TVmaze previamente obtida (teste/reprodução).")
    p.add_argument("--no-enrich", action="store_true", help="Não consultar detalhes das temporadas.")
    p.add_argument("--source", choices=["all", "tvmaze", "tmdb"]+[n for n,_ in web_jobs], default="all")
    args = p.parse_args()
    state = read(DATA / "status.json", {"sources": {}})
    sources = state.setdefault("sources", {})
    for name, fn in [("tvmaze", lambda: tvmaze_collect(read(args.tvmaze_file, None) if args.tvmaze_file else None, not args.no_enrich)),
                     ("tmdb", tmdb_collect)]+web_jobs:
        if args.source not in ("all", name):
            continue
        old = read(DATA / f"{name}.json", {})
        if name == "tmdb" and not TOKEN:
            sources[name] = {"state": "not_configured", "last_success": old.get("updated_at"), "message": "TMDB ainda não configurado."}
            continue
        try:
            items = fn()
            if not items and name in ("tvmaze", "tmdb", "wikipedia"):
                raise RuntimeError("Nenhum título foi coletado; mantendo dados anteriores.")
            if name == "tvmaze":
                # Uma falha pontual nos detalhes não deve apagar episódios já conhecidos.
                # Se a agenda nova fornece o mesmo episódio, seus dados, inclusive data nula, prevalecem.
                oldmap = {x["id"]: x for x in old.get("items", [])}
                for item in items:
                    seasons = {s["number"]: s for s in oldmap.get(item["id"], {}).get("seasons", [])}
                    for s in item["seasons"]:
                        previous = seasons.get(s["number"], {})
                        if not s["schedule_complete"] and previous:
                            merged = {e["number"]: e for e in previous.get("episodes", [])}
                            merged.update({e["number"]: e for e in s["episodes"]})
                            s["episodes"] = sorted(merged.values(), key=lambda e: e["number"])
                            s["total"] = s["total"] or previous.get("total")
                # Preserve translations when exact original text is unchanged.
                for item in items:
                    previous = oldmap.get(item["id"], {})
                    if previous.get("summary_original") == item.get("summary_original"):
                        item["synopsis"] = previous.get("synopsis")
                        item["summary_language"] = previous.get("summary_language")
                    oldeps = {(s["number"],e["number"]):e for s in previous.get("seasons",[]) for e in s.get("episodes",[])}
                    for s in item["seasons"]:
                        for e in s["episodes"]:
                            prior = oldeps.get((s["number"],e["number"]),{})
                            if prior.get("title_original", prior.get("title")) == e.get("title") and prior.get("title_original"):
                                e.update(title=prior["title"], title_original=prior["title_original"], title_language=prior["title_language"])
            if name == "tmdb":
                previous_map={x["id"]: x for x in old.get("items",[])}
                for item in items:
                    previous=previous_map.get(item["id"],{})
                    if not item.get("synopsis") and item.get("summary_original")==previous.get("summary_original"):
                        item["synopsis"]=previous.get("synopsis")
                        item["summary_language"]=previous.get("summary_language")
            save_feed(name, items)
            sources[name] = {"state": "ok", "last_success": NOW, "message": None}
        except Exception as e:
            print(f"{name}: {type(e).__name__}: {e}", file=sys.stderr)
            sources[name] = {"state": "error", "last_success": old.get("updated_at"),
                             "message": "Falha na coleta; dados anteriores preservados."}
    state["checked_at"] = NOW
    write(DATA / "status.json", state)
    if not any(x.get("last_success") for x in sources.values()):
        raise SystemExit("Nenhuma fonte coletada com sucesso.")


if __name__ == "__main__":
    main()
