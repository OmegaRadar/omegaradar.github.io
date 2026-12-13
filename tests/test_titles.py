import copy
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from localize_titles import (Localizer, apply_profile, tmdb_title_profile, tvmaze_profile, exact_search_match,
                             item_profile, PT_BR_TRANSLATION, BR_ORIGINAL, ORIGINAL, TVMAZE_BR_ALIAS)

EN = "City of God: The Fight Rages On"
PT = "Cidade de Deus: A Luta Não Para"

def title_item():
    return {"id": "tvmaze:77414", "kind": "series", "title": EN, "original_title": EN,
            "imdb": "tt27535062", "year": "2024", "source": "TVmaze",
            "url": "https://www.tvmaze.com/shows/77414/city-of-god-the-fight-rages-on",
            "releases": [], "seasons": [{"number": 2, "episodes": [{"number": 6, "date": "2026-12-13"}]}],
            "availability": [], "original_language": "pt"}

def verified_payload():
    return {"id": 100, "name": PT, "original_name": PT, "original_language": "pt", "origin_country": ["BR"],
            "external_ids": {"imdb_id": "tt27535062"},
            "translations": {"translations": [{"iso_639_1": "pt", "iso_3166_1": "BR", "data": {"name": PT}},
                                               {"iso_639_1": "en", "iso_3166_1": "US", "data": {"name": EN}}]}}

class TitleTests(unittest.TestCase):
    def test_ptbr_and_aliases(self):
        x = title_item()
        original = copy.deepcopy(x)
        apply_profile(x, tmdb_title_profile(verified_payload(), "series"))
        self.assertEqual(x["title"], PT)
        self.assertEqual(x["original_title"], PT)
        self.assertEqual(x["title_priority"], PT_BR_TRANSLATION)
        self.assertIn(EN, x["title_aliases"])
        self.assertEqual(x["seasons"], original["seasons"])
        self.assertEqual(x["releases"], original["releases"])
        self.assertEqual(x["source"], "TVmaze")
        self.assertEqual(x["title_source"], "TMDB")
        self.assertEqual(x["tmdb_id"], 100)
    def test_original_brazil_without_translation(self):
        d = verified_payload()
        d.pop("translations")
        d["name"] = EN
        p = tmdb_title_profile(d, "series")
        self.assertEqual(p["title"], PT)
        self.assertEqual(p["title_priority"], BR_ORIGINAL)
    def test_not_invent_translation(self):
        p = tmdb_title_profile({"id": 20, "name": "English Title", "original_name": "日本語",
                                "translations": {"translations": [
                                  {"iso_639_1": "pt", "iso_3166_1": "BR", "data": {"name": ""}}]}}, "series")
        self.assertEqual(p["title"], "日本語")
        self.assertEqual(p["title_priority"], ORIGINAL)
        self.assertIn("English Title", p["title_aliases"])
    def test_tvmaze_aka_without_token(self):
        x = title_item()
        api = SimpleNamespace(TOKEN="", TVMAZE="https://api.tvmaze.com",
            get_json=Mock(return_value=[{"name": PT, "country": {"code": "BR"}}, {"name": EN, "country": {"code": "US"}}]))
        Localizer(api, {}, []).enrich(x)
        self.assertEqual(x["title"], PT)
        self.assertEqual(x["title_priority"], TVMAZE_BR_ALIAS)
        self.assertIn(EN, x["title_aliases"])
    def test_imdb_find_missing_from_tmdb_discovery(self):
        x = title_item()
        api = SimpleNamespace(TOKEN="mock", TVMAZE="https://api.tvmaze.com", get_json=Mock(),
            tmdb=Mock(side_effect=[{"tv_results": [{"id": 100}]}, verified_payload()]))
        cache = {}
        Localizer(api, cache, []).enrich(x)
        self.assertEqual(x["title"], PT)
        self.assertEqual(api.tmdb.call_args_list[0].args, ("/find/tt27535062",))
        self.assertEqual(api.tmdb.call_args_list[0].kwargs["external_source"], "imdb_id")
        api.get_json.assert_not_called()
        y = title_item()
        Localizer(api, cache, []).enrich(y)
        self.assertEqual(y["title"], PT)
        self.assertEqual(api.tmdb.call_count, 2)
    def test_ambiguous_search_not_accepted(self):
        x = {"kind": "movie", "title": "Dune", "year": "2026"}
        a = {"id": 1, "title": "Duna", "original_title": "Dune", "release_date": "2026-12-01"}
        self.assertEqual(exact_search_match(x, [a, {**a, "id": 2, "release_date": "1984-01-01"}]), 1)
        self.assertIsNone(exact_search_match(x, [a, {**a, "id": 2}]))
        self.assertIsNone(exact_search_match({**x, "year": None}, [a]))
    def test_mismatching_imdb_not_accepted(self):
        x = title_item()
        p = tmdb_title_profile(verified_payload(), "series")
        p["imdb"] = "tt11111111"
        before = copy.deepcopy(x)
        apply_profile(x, p)
        self.assertEqual(before, x)
    def test_existing_name_survives_failed_refresh(self):
        old = title_item()
        apply_profile(old, tmdb_title_profile(verified_payload(), "series"))
        new = title_item()
        apply_profile(new, item_profile(old), prefer_equal=False)
        self.assertEqual(new["title"], PT)
        self.assertEqual(new["tmdb_id"], 100)
        self.assertIn(EN, new["title_aliases"])
    def test_reuse_tmdb_feed_by_imdb_no_network(self):
        x = title_item()
        tmdb = title_item()
        tmdb.update(id="tmdb:tv:100", source="TMDB")
        apply_profile(tmdb, tmdb_title_profile(verified_payload(), "series"))
        api = SimpleNamespace(TOKEN="mock", tmdb=Mock(), get_json=Mock())
        Localizer(api, {}, [tmdb]).enrich(x)
        self.assertEqual(x["title"], PT)
        api.tmdb.assert_not_called()
        api.get_json.assert_not_called()

if __name__ == "__main__":
    unittest.main()
