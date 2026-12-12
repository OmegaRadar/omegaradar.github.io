import sys
from pathlib import Path
import unittest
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
    def test_movie_digital_not_streaming(self):
        payload={"title":"Teste","original_title":"Test","release_date":"2027-01-01","runtime":100,"release_dates":{"results":[{"iso_3166_1":"BR","release_dates":[{"type":3,"release_date":"2027-01-02T00:00:00Z"},{"type":4,"release_date":"2027-02-01T00:00:00Z"}]}]},"watch/providers":{"results":{"BR":{"link":"https://example.com","flatrate":[{"provider_name":"Exemplo"}]}}}}
        with patch.object(update,"tmdb",return_value=payload):
            x=update.tmdb_movie(1)
        events={e["kind"]:e for e in x["releases"]}
        self.assertEqual(events["cinema"]["date"],"2027-01-02")
        self.assertEqual(events["digital"]["date"],"2027-02-01")
        self.assertIsNone(events["streaming"]["date"])
        self.assertEqual(x["availability"][0]["mode"],"Assinatura")
    def test_unknown(self):
        self.assertIsNone(update.date("2027-02-30"))
        self.assertEqual(update.release("cinema",None,"BR","TMDB","https://example.com")["status"],"por_definir")
    def test_change_comparison(self):
        old={"releases":[update.release("cinema","2027-01-01","BR","TMDB","https://example.com")]}
        new={"releases":[update.release("cinema","2027-01-02","BR","TMDB","https://example.com")]}
        self.assertNotEqual(update.event_dates(old),update.event_dates(new))

if __name__=="__main__":
    unittest.main()
