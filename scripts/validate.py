"""Verifica arquivos antes de publicação; não permite datas inválidas ou status falsos."""
from update import DATA, read, date
from pathlib import Path

ids=set()
for name in ("tvmaze","tmdb","announcements","wikipedia","rss_cinema","rss_jbox","rss_ann","rss_animeuk"):
    if name not in ("tvmaze","tmdb","announcements") and not (DATA/f"{name}.json").exists():
        continue
    f=read(DATA/f"{name}.json",{})
    assert isinstance(f.get("items"),list),name
    for x in f["items"]:
        assert x["id"] not in ids, x["id"]
        ids.add(x["id"])
        assert x["title"] and x["kind"] in ("movie","series")
        for e in x.get("releases",[])+[e for s in x.get("seasons",[]) for e in s.get("episodes",[])]:
            assert e.get("date") is None or date(e["date"])==e["date"],e
            assert e.get("status") in ("confirmada","prevista","por_definir"),e
            assert e.get("status")!="confirmada" or e.get("date"),e
            assert not e.get("date") or e["status"]!="por_definir",e
            assert not e.get("date") or e.get("url"),e
            assert e.get("precision","day") in ("day","month","year"),e
            if e.get("precision") in ("month","year"):
                assert e["status"]=="prevista",e
print(f"{len(ids)} registros validados.")
