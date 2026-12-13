#!/usr/bin/env python3
"""Identifica títulos oficiais/localizados sem tradução automática nem alteração dos eventos."""
from __future__ import annotations

import datetime as dt
import re
import sys
import time
import unicodedata
from pathlib import Path

PT_BR_TRANSLATION = 100
BR_ALTERNATIVE = 90
BR_ORIGINAL = 88
TVMAZE_BR_ALIAS = 85
PT_BR_SOURCE = 75
PT_SOURCE = 70
ORIGINAL = 50
INTERNATIONAL = 20
MAX_LOOKUPS = 220
MAX_SECONDS = 300
FEEDS = ("tvmaze", "rss_cinema", "rss_jbox", "rss_ann", "rss_animeuk", "wikipedia", "announcements")


def clean_title(value):
    if not isinstance(value, str):
        return None
    value = " ".join(value.split())
    return value if 0 < len(value) <= 180 and value.lower() not in {"tba", "tbd", "por definir"} else None


def normalized(value):
    value = unicodedata.normalize("NFKD", clean_title(value) or "")
    return " ".join(re.sub(r"[^\w]+", " ", "".join(c for c in value if not unicodedata.combining(c)).casefold()).split())


def aliases(*values):
    seen, out = set(), []
    for v in values:
        for raw in v if isinstance(v, (list, tuple)) else [v]:
            name = clean_title(raw)
            # Preserve actual displayed spellings, including non-Latin scripts.
            key = name.casefold() if name else None
            if key and key not in seen:
                seen.add(key)
                out.append(name)
    return out[:35]


def imdb_id(value):
    return value if isinstance(value, str) and re.fullmatch(r"tt\d+", value) else None


def numeric_id(value):
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else None


def priority(item):
    value = item.get("title_priority")
    if isinstance(value, int):
        return value
    if item.get("title_localized") or (str(item.get("id", "")).startswith("announcement:") and
                                       item.get("title") != item.get("original_title")):
        return PT_SOURCE
    return INTERNATIONAL


def item_profile(item):
    return {"title": item.get("title"), "title_priority": priority(item),
            "title_source": item.get("title_source") or item.get("source"),
            "title_source_url": item.get("title_source_url") or item.get("url"),
            "original_title": item.get("original_title"),
            "original_verified": bool(item.get("original_title_verified")),
            "title_aliases": aliases(item.get("title"), item.get("original_title"), item.get("title_aliases")),
            "tmdb_id": numeric_id(item.get("tmdb_id")), "imdb": imdb_id(item.get("imdb"))}


def tmdb_title_profile(data, kind):
    """Only mark Brazilian titles when the response actually identifies Brazil."""
    field = "title" if kind == "movie" else "name"
    original = clean_title(data.get("original_" + field))
    displayed = clean_title(data.get(field))
    tr = (data.get("translations") or {}).get("translations") or []
    brazilian = [clean_title((t.get("data") or {}).get(field)) for t in tr
                 if t.get("iso_639_1") == "pt" and t.get("iso_3166_1") == "BR"]
    brazilian = [x for x in brazilian if x]
    alternate = data.get("alternative_titles") or {}
    br_names = [clean_title(t.get("title")) for t in (alternate.get("titles") or alternate.get("results") or [])
                if t.get("iso_3166_1") == "BR"]
    br_names = [x for x in br_names if x]
    languages = [clean_title((t.get("data") or {}).get(field)) for t in tr
                 if t.get("iso_639_1") in ("en", "pt")]
    if brazilian:
        name, rank = brazilian[0], PT_BR_TRANSLATION
    elif br_names:
        name, rank = (displayed if displayed in br_names else br_names[0]), BR_ALTERNATIVE
    elif original:
        countries = set(data.get("origin_country") or [])
        countries.update(c.get("iso_3166_1") for c in (data.get("production_countries") or []))
        name, rank = original, BR_ORIGINAL if data.get("original_language") == "pt" and "BR" in countries else ORIGINAL
    else:
        name, rank = displayed, INTERNATIONAL
    tid = numeric_id(data.get("id"))
    return {"title": name, "title_priority": rank, "title_source": "TMDB",
            "title_source_url": f"https://www.themoviedb.org/{'movie' if kind == 'movie' else 'tv'}/{tid}" if tid else None,
            "original_title": original, "original_verified": bool(original),
            "title_aliases": aliases(name, original, displayed, brazilian, br_names, languages),
            "tmdb_id": tid, "imdb": imdb_id(data.get("imdb_id") or (data.get("external_ids") or {}).get("imdb_id"))}


def apply_profile(item, profile, *, prefer_equal=True):
    """Never touch dates, releases, season records, timing, or primary source."""
    if not profile or not clean_title(profile.get("title")):
        return
    if item.get("imdb") and profile.get("imdb") and item["imdb"] != profile["imdb"]:
        return
    if item.get("tmdb_id") and profile.get("tmdb_id") and item["tmdb_id"] != profile["tmdb_id"]:
        return
    item["title_aliases"] = aliases(profile.get("title"), item.get("title"), item.get("original_title"),
                                    profile.get("original_title"), item.get("title_aliases"), profile.get("title_aliases"))
    if profile.get("original_verified") and profile.get("original_title") and (prefer_equal or not item.get("original_title_verified")):
        item["original_title"] = profile["original_title"]
        item["original_title_verified"] = True
    if profile["title_priority"] > priority(item) or (prefer_equal and profile["title_priority"] == priority(item)):
        item.update(title=profile["title"], title_priority=profile["title_priority"],
                    title_localized=profile["title_priority"] >= PT_SOURCE,
                    title_source=profile.get("title_source"), title_source_url=profile.get("title_source_url"))
    for key in ("imdb", "tmdb_id"):
        if not item.get(key) and profile.get(key):
            item[key] = profile[key]


def tvmaze_profile(item, results):
    br = [clean_title(a.get("name")) for a in results if (a.get("country") or {}).get("code") == "BR"]
    br = [v for v in br if v]
    native = [clean_title(a.get("name")) for a in results if a.get("country") is None]
    native = [v for v in native if v]
    # A country-null AKA means an alias in the original market, not necessarily Brazilian.
    if br:
        name, rank = br[0], TVMAZE_BR_ALIAS
    elif native and item.get("original_language") == "pt":
        name, rank = native[0], ORIGINAL
    else:
        name, rank = item.get("title"), priority(item)
    return {"title": name, "title_priority": rank,
            "title_source": "TVmaze" if br or (native and item.get("original_language") == "pt") else item.get("title_source") or item.get("source"),
            "title_source_url": item.get("url") if br or (native and item.get("original_language") == "pt") else item.get("title_source_url") or item.get("url"),
            "title_aliases": aliases(br, native, [a.get("name") for a in results]),
            "original_title": None, "imdb": imdb_id(item.get("imdb"))}


def exact_search_match(item, results):
    """Accept only one same-type result with exact name and matching year."""
    year = str(item.get("year") or "")
    if not re.fullmatch(r"\d{4}", year):
        return None
    field = "title" if item["kind"] == "movie" else "name"
    datefield = "release_date" if item["kind"] == "movie" else "first_air_date"
    names = {normalized(t) for t in aliases(item.get("title"), item.get("original_title"))} - {""}
    matches = {r["id"] for r in results if numeric_id(r.get("id")) and
               str(r.get(datefield) or "")[:4] == year and
               names.intersection({normalized(r.get(field)), normalized(r.get("original_" + field))})}
    return next(iter(matches)) if len(matches) == 1 else None


class Localizer:
    def __init__(self, api, cache, tmdb_items, *, max_lookups=MAX_LOOKUPS, max_seconds=MAX_SECONDS):
        self.api, self.cache = api, cache
        self.deadline = time.monotonic() + max_seconds
        self.remaining = max_lookups
        self.by_imdb, self.by_tmdb = {}, {}
        self.by_title = {}
        for item in tmdb_items:
            self.index(item)

    def index(self, item):
        kind = item["kind"]
        profile = item_profile(item)
        if profile["imdb"]:
            self.by_imdb[(kind, profile["imdb"])] = profile
        if profile["tmdb_id"]:
            self.by_tmdb[(kind, profile["tmdb_id"])] = profile
        if item.get("year") and profile["tmdb_id"]:
            for title in profile["title_aliases"]:
                key = (kind, str(item["year"]), normalized(title))
                self.by_title.setdefault(key, {})[profile["tmdb_id"]] = profile

    def lookup(self, key, fetcher):
        """Persistent metadata cache. Positive: 14 days; negative: 1 day."""
        saved = self.cache.get(key, {})
        now = time.time()
        if saved and now - saved.get("checked", 0) < (14 if saved.get("value") else 1) * 86400:
            return saved.get("value")
        if self.remaining <= 0 or time.monotonic() >= self.deadline:
            return saved.get("value")
        self.remaining -= 1
        try:
            value = fetcher()
        except Exception as e:
            # One bad lookup must not interrupt the scheduled publication.
            print(f"Localização de título: {type(e).__name__}; mantendo o dado existente.", file=sys.stderr)
            return saved.get("value")
        self.cache[key] = {"checked": now, "value": value}
        return value

    def known(self, item):
        kind, imdb, tid = item["kind"], imdb_id(item.get("imdb")), numeric_id(item.get("tmdb_id"))
        if imdb and (kind, imdb) in self.by_imdb:
            return self.by_imdb[(kind, imdb)]
        if tid and (kind, tid) in self.by_tmdb:
            p = self.by_tmdb[(kind, tid)]
            return p if not imdb or not p.get("imdb") or p["imdb"] == imdb else None
        if imdb or tid or not item.get("year"):
            return None
        matches = {}
        for name in aliases(item.get("title"), item.get("original_title")):
            matches.update(self.by_title.get((kind, str(item["year"]), normalized(name)), {}))
        return next(iter(matches.values())) if len(matches) == 1 else None

    def find_tmdb(self, item):
        kind = item["kind"]
        path = "movie" if kind == "movie" else "tv"
        imdb, tid = imdb_id(item.get("imdb")), numeric_id(item.get("tmdb_id"))
        if tid:
            key = f"tmdb:{path}:{tid}"
        elif imdb:
            key = f"imdb:{kind}:{imdb}"
        else:
            query = clean_title(item.get("original_title")) or clean_title(item.get("title"))
            if not query or not re.fullmatch(r"\d{4}", str(item.get("year") or "")):
                return None
            key = f"search:{kind}:{item['year']}:{normalized(query)}"
        def fetch_profile():
            candidate = tid
            if not candidate and imdb:
                d = self.api.tmdb("/find/" + imdb, external_source="imdb_id")
                found = {r["id"] for r in d.get(path + "_results", []) if numeric_id(r.get("id"))}
                candidate = next(iter(found)) if len(found) == 1 else None
            elif not candidate:
                params = {"query": query, "include_adult": "false",
                          ("year" if kind == "movie" else "first_air_date_year"): item["year"]}
                d = self.api.tmdb("/search/" + path, **params)
                candidate = exact_search_match(item, d.get("results", []))
            if not candidate:
                return None
            d = self.api.tmdb(f"/{path}/{candidate}", append_to_response="translations,alternative_titles,external_ids")
            profile = tmdb_title_profile(d, kind)
            if imdb and profile.get("imdb") and profile["imdb"] != imdb:
                return None
            profile["tmdb_id"] = candidate
            profile["imdb"] = profile.get("imdb") or imdb
            return profile
        return self.lookup(key, fetch_profile)

    def enrich(self, item):
        known = self.known(item)
        if known:
            apply_profile(item, known)
        if self.api.TOKEN and (not known or known["title_priority"] < ORIGINAL):
            apply_profile(item, self.find_tmdb(item))
        # No API key is required for Brazilian AKA titles from TVmaze.
        if str(item.get("id", "")).startswith("tvmaze:") and priority(item) < BR_ALTERNATIVE:
            sid = str(item["id"]).split(":")[1]
            if sid.isdigit():
                result = self.lookup("tvmaze:akas:"+sid,
                                     lambda: self.api.get_json(self.api.TVMAZE + f"/shows/{sid}/akas"))
                if isinstance(result, list):
                    apply_profile(item, tvmaze_profile(item, result))


def main():
    # Avoid double import when executed as a script and imported by update.py.
    sys.modules.setdefault("localize_titles", sys.modules[__name__])
    import update
    cachefile = update.ROOT / ".radar-cache" / "title-localization-v1.json"
    try:
        cache = update.read(cachefile, {})
    except (ValueError, OSError):
        cache = {}
    if not isinstance(cache, dict):
        cache = {}
    tmdb_items = update.read(update.DATA / "tmdb.json", {}).get("items", [])
    bot = Localizer(update, cache, tmdb_items)
    changed = 0
    for name in FEEDS:
        path = update.DATA / (name + ".json")
        feed = update.read(path, {})
        dirty = False
        for item in feed.get("items", []):
            if item.get("expires_at") and item["expires_at"] < update.TODAY.isoformat():
                continue
            before = dict(item)
            bot.enrich(item)
            if before != item:
                dirty = True
                changed += 1
        if dirty:
            update.write(path, feed)
        # Checkpoint after each source so interrupted runs retain progress.
        update.write(cachefile, cache)
    print(f"Localização de títulos: {changed} registros enriquecidos; {MAX_LOOKUPS-bot.remaining} consultas auxiliares.")


if __name__ == "__main__":
    main()
