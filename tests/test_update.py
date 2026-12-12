import sys
from pathlib import Path
import unittest
import datetime as dt
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import update

class RadarTests(unittest.TestCase):
    def test_brasilia_conversion(self):
        e=update.tv_episode({"number":1,"name":"TBA","airdate":"2027-01-01","airtime":"00:00","airstamp":"2027-01-01T00:00:00+00:00","runtime":47},"US","Example","streaming")
        self.assertEqual(e["date"],"2026-12-31")
        self.assertEqual(e["time_br"],"21:00")
        self.assertEqual(e["region"],"US")
        self.assertIsNone(e["title"])
    def test_no_inferred_time(self):
        e=update.tv_episode({"number":1,"name":"Episode 1","airdate":"2027-01-01","airtime":"","airstamp":"2027-01-01T00:00:00+00:00"},"GLOBAL","Example","streaming")
        self.assertIsNone(e["time_br"])
        self.assertIsNone(e["title"])
    def test_trailer(self):
        self.assertEqual(update.trailer({"results":[{"site":"YouTube","type":"Trailer","key":"abcdefghijk","iso_639_1":"pt"}]}),"https://www.youtube.com/watch?v=abcdefghijk")
    @staticmethod
    def movie_payload(regions, primary=None):
        return {"title":"Teste","original_title":"Test","release_date":primary or "1977-01-01","runtime":100,
                "release_dates":{"results":[{"iso_3166_1":r,"release_dates":[
                    {"type":kind,"release_date":when+"T00:00:00Z"} for kind,when in events]}
                    for r,events in regions.items()]},
                "watch/providers":{"results":{"BR":{"link":"https://example.com","flatrate":[{"provider_name":"Exemplo"}]}}}}
    @staticmethod
    def offset(days):
        return (update.TODAY+dt.timedelta(days=days)).isoformat()
    def test_movie_digital_not_streaming(self):
        upcoming, digital = self.offset(21), self.offset(50)
        payload=self.movie_payload({"BR":[(3,upcoming),(4,digital)]},primary=upcoming)
        with patch.object(update,"tmdb",return_value=payload):
            x=update.tmdb_movie(1)
        events={e["kind"]:e for e in x["releases"]}
        self.assertEqual(events["cinema"]["date"],upcoming)
        self.assertEqual(events["digital"]["date"],digital)
        self.assertIsNone(events["streaming"]["date"])
        self.assertEqual(x["availability"][0]["mode"],"Assinatura")
    def test_movie_classic_with_rerelease(self):
        recent, future = self.offset(-5), self.offset(15)
        payload=self.movie_payload({"BR":[(3,"1977-11-17"),(3,recent),(3,future),(3,self.offset(40))],
                                    "US":[(3,"1977-05-25"),(3,self.offset(2))]})
        with patch.object(update,"tmdb",return_value=payload):
            x=update.tmdb_movie(1)
        dated=[e for e in x["releases"] if e["date"]]
        self.assertEqual([e["date"] for e in dated],[recent,future])
        self.assertTrue(all(e["region"]=="BR" for e in dated))
        self.assertIn("possível relançamento",dated[1]["note"])
        self.assertEqual(len([k for k in update.event_dates(x) if k.startswith("cinema:BR") and k.endswith(("recent","upcoming"))]),2)
    def test_movie_old_br_does_not_hide_international_rerelease(self):
        future=self.offset(17)
        payload=self.movie_payload({"BR":[(3,"2001-06-22")],"US":[(3,"2001-05-18"),(3,future)]})
        with patch.object(update,"tmdb",return_value=payload):
            x=update.tmdb_movie(1)
        dated=[e for e in x["releases"] if e["date"]]
        self.assertEqual([(e["date"],e["region"]) for e in dated],[(future,"US")])
    def test_movie_old_only_not_discovered(self):
        payload=self.movie_payload({"BR":[(3,"1961-03-07"),(4,"2003-01-01")]})
        with patch.object(update,"tmdb",return_value=payload),patch.object(update,"tmdb_discover",side_effect=lambda kind,**kw:[1] if kind=="movie" else []),patch.object(update,"read",return_value={}),patch.dict(update.CONFIG_DATA,{"watchlist_movies":[],"watchlist_series":[]}):
            result=update.tmdb_collect()
        self.assertEqual(result,[])
    def test_movie_primary_date_fallback(self):
        future=self.offset(14)
        payload=self.movie_payload({},primary=future)
        with patch.object(update,"tmdb",return_value=payload):
            x=update.tmdb_movie(1)
        dated=[e for e in x["releases"] if e["date"]]
        self.assertEqual([(e["kind"],e["date"],e["region"]) for e in dated],[("release",future,None)])
    def test_unknown(self):
        self.assertIsNone(update.date("2027-02-30"))
        self.assertEqual(update.release("cinema",None,"BR","TMDB","https://example.com")["status"],"por_definir")
    def test_change_comparison(self):
        old={"releases":[update.release("cinema","2027-01-01","BR","TMDB","https://example.com")]}
        new={"releases":[update.release("cinema","2027-01-02","BR","TMDB","https://example.com")]}
        self.assertNotEqual(update.event_dates(old),update.event_dates(new))

if __name__=="__main__":
    unittest.main()
