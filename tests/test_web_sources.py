import sys,unittest,datetime as dt
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from unittest.mock import patch
import web_sources as w
from http_client import retry_seconds, RATE

class WebTests(unittest.TestCase):
    def setUp(self):
        self.pub=dt.date(2026,12,12)
        self.patch=patch.multiple(w,TODAY=self.pub,START="2026-11-12",END="2027-06-10")
        self.patch.start()
    def tearDown(self):self.patch.stop()
    def test_date_precision_and_missing_year(self):
        self.assertEqual(w.date_match("estreia em março de 2027","pt",self.pub)[:2],("2027-03-01","month"))
        self.assertEqual(w.date_match("January 9 TV debut","en",self.pub)[0],"2027-01-09")
        self.assertIn("estimado",w.date_match("January 9 TV debut","en",self.pub)[2])
        self.assertIsNone(w.date_match("em março","pt",self.pub)[0])
    def test_news_does_not_use_publication(self):
        self.assertEqual(w.parse_cinema("rss_cinema","Fonte","Trailer de Teste é divulgado","<p>O trailer está disponível.</p>","https://example.org/a",self.pub),[])
    def test_series_total_and_platform(self):
        body="<p>A segunda temporada de Série de Teste estreia em 20 de janeiro de 2027, exclusivamente na Netflix. Os seis episódios serão disponibilizados simultaneamente.</p>"
        arr=w.parse_cinema("rss_cinema","Fonte","Teaser de Série",body,"https://example.org/a",self.pub)
        x=arr[0];self.assertEqual(x["releases"][0]["provider"],"Netflix")
        self.assertIsNone(x["releases"][0]["region"])
        self.assertEqual(x["seasons"][0]["total"],6)
        self.assertEqual(len(x["seasons"][0]["episodes"]),6)
        self.assertIsNone(x["seasons"][0]["episodes"][0]["title"])
    def test_brazil_only_if_explicit(self):
        arr=w.parse_jbox("rss_jbox","Fonte","‘Filme de Teste’ ganha trailer dublado","<p>O filme estreia nos cinemas brasileiros no dia 28 de janeiro de 2027.</p>","https://example.org/a",self.pub)
        self.assertEqual(arr[0]["releases"][0]["region"],"BR")
        self.assertEqual(arr[0]["releases"][0]["kind"],"cinema")
    def test_scheduled_table_rowspans(self):
        raw=b'<table class="wikitable"><tr><th colspan="2">Opening</th><th>Title</th><th>Production company</th><th>Cast</th></tr><tr><th rowspan="3">JANUARY</th><td rowspan="2">8</td><td><a href="https://en.wikipedia.org/wiki/Test_A">Test A</a></td><td>Studio</td><td>Cast</td></tr><tr><td>Test B</td><td>Studio</td><td>Cast</td></tr><tr><td>15</td><td>Test C</td><td>Studio</td><td>Cast</td></tr></table>'
        arr=w.wiki_parse(raw,2027,"https://en.wikipedia.org/wiki/List_of_American_films_of_2027")
        self.assertEqual([i["releases"][0]["date"] for i in arr],["2027-01-08","2027-01-08","2027-01-15"])
        self.assertEqual(arr[0]["wiki_title"],"Test A")
        self.assertTrue(all(i["releases"][0]["region"] is None for i in arr))
    def test_rate_limits(self):
        self.assertEqual(RATE["api.tvmaze.com"],1)
        self.assertEqual(RATE["api.themoviedb.org"],5)
        self.assertEqual(retry_seconds("25",0),25)
    def test_xml_safety(self):
        with self.assertRaises(ValueError):
            w.parse_rss("rss_cinema",b'<!DOCTYPE bad [<!ENTITY x "bad">]><rss/>')
if __name__=="__main__":unittest.main()
