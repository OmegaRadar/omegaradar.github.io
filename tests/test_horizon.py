import datetime as dt
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import update


class HorizonTests(unittest.TestCase):
    def setUp(self):
        self.today = dt.date(2026, 12, 13)
        self.config = {"future_days": 730, "past_days": 30, "tvmaze_max_shows": 220,
                       "tvmaze_near_min_shows": 140, "tvmaze_recheck_max_shows": 35,
                       "tmdb_pages_per_query": 5, "tmdb_far_pages_per_query": 2,
                       "tmdb_recheck_max_titles": 180, "tmdb_max_season_details": 4,
                       "watchlist_movies": [], "watchlist_series": []}
        self.patch = patch.multiple(update, TODAY=self.today, START=self.offset(-30),
                                    END=self.offset(730), CONFIG_DATA=self.config)
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def offset(self, days):
        return (self.today + dt.timedelta(days=days)).isoformat()

    def test_windows_no_gaps_or_overlap(self):
        self.assertEqual(update.discovery_windows(), [
            (self.offset(-30), self.offset(180), 5),
            (self.offset(181), self.offset(365), 2),
            (self.offset(366), self.offset(730), 2)])
        with patch.object(update, "END", self.offset(90)):
            self.assertEqual(update.discovery_windows(), [(self.offset(-30), self.offset(90), 5)])

    def test_tmdb_discovery_budget_independent_windows(self):
        with patch.object(update, "tmdb_discover", return_value=[]) as discover, patch.object(update, "read", return_value={}):
            self.assertEqual(update.tmdb_collect(), [])
        self.assertEqual(discover.call_count, 15)
        for i, (start, end, pages) in enumerate(update.discovery_windows()):
            for call in discover.call_args_list[i*5:(i+1)*5]:
                kw = call.kwargs
                self.assertEqual(kw["max_pages"], pages)
                self.assertIn(end, kw.values())
                self.assertIn(max(start, self.offset(0)) if "primary_release_date.gte" in kw or "first_air_date.gte" in kw else start, kw.values())

    def test_far_movie_events_included_with_correct_date(self):
        payload = {"title": "Filme distante", "original_title": "Distant Movie", "release_date":self.offset(700),
                   "release_dates":{"results":[{"iso_3166_1":"BR","release_dates":[
                       {"type":3,"release_date":"2001-06-22T00:00:00Z"},
                       {"type":3,"release_date":self.offset(700)+"T00:00:00Z"},
                       {"type":4,"release_date":self.offset(731)+"T00:00:00Z"}]}]}}
        with patch.object(update, "tmdb", return_value=payload):
            item = update.tmdb_movie(1)
        self.assertEqual([r["date"] for r in item["releases"] if r["date"]], [self.offset(700)])

    def test_reserve_near_tvmaze_capacity(self):
        near = range(1, 201)
        far = range(201, 301)
        groups = {i: [{"airdate": self.offset(60 if i < 201 else 500)}] for i in range(1,301)}
        # Distant shows have higher popularity, but must not crowd out near shows.
        shows = {i: {"weight": 10 if i < 201 else 1000} for i in groups}
        selected = update.tvmaze_ranked(groups, shows)
        self.assertEqual(len(selected), 220)
        self.assertEqual(len(set(selected).intersection(near)), 140)
        self.assertEqual(len(set(selected).intersection(far)), 80)
        groups = {i: [{"airdate": self.offset(60)}] for i in range(1,251)}
        shows = {i: {"weight": i} for i in groups}
        self.assertEqual(len(update.tvmaze_ranked(groups, shows)), 220)

    def test_recheck_prioritizes_upcoming_dates_not_id(self):
        self.config["tmdb_recheck_max_titles"] = 1
        old = {"items": [
            {"kind":"movie","tmdb_id":1,"releases":[{"date":self.offset(700)}]},
            {"kind":"movie","tmdb_id":2,"releases":[{"date":self.offset(7)}]}]}
        with patch.object(update, "read", return_value=old), patch.object(update, "tmdb_discover", return_value=[]), patch.object(update,"tmdb_movie",side_effect=lambda tid:{"kind":"movie","tmdb_id":tid,"releases":[{"date":self.offset(7)}]}) as detail:
            result=update.tmdb_collect()
        detail.assert_called_once_with(2)
        self.assertEqual(result[0]["tmdb_id"], 2)

    def test_far_season_dates_retained_with_detail_budget(self):
        self.config["tmdb_max_season_details"] = 2
        seasons = [{"season_number":i,"air_date":self.offset(20+(i-1)*130),"episode_count":6} for i in range(1,6)]
        payload = {"name":"Série","original_name":"Series","first_air_date":"2026-12-13",
                   "next_episode_to_air":{"season_number":1,"air_date":self.offset(20)}, "seasons":seasons}
        def respond(path, **kw):
            if path == "/tv/1":
                return payload
            n=int(path.rsplit("/",1)[-1])
            return {"air_date":seasons[n-1]["air_date"],"episodes":[]}
        with patch.object(update,"tmdb",side_effect=respond) as detail:
            item=update.tmdb_series(1)
        self.assertEqual(detail.call_count,3)
        self.assertEqual([s["number"] for s in item["seasons"]],[1,2,3,4,5])
        self.assertEqual(item["seasons"][-1]["premiere"],self.offset(540))
        self.assertFalse(item["seasons"][-1]["schedule_complete"])
        self.assertTrue(any(r.get("season")==5 and r["date"]==self.offset(540) for r in item["releases"]))

if __name__ == "__main__":
    unittest.main()
