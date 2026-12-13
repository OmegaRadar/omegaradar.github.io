"""Feeds públicos e extração de fatos pontuais em tabelas de licença aberta.
Não publica texto de notícias, não segue links de artigos, não contorna bloqueios.
"""
from __future__ import annotations
import calendar
import datetime as dt
import email.utils
import hashlib
import re
import sys
import unicodedata
import urllib.parse
import urllib.robotparser
import xml.etree.ElementTree as ET
from collections import defaultdict
from lxml import html as lh

from http_client import fetch, HTTPFailure, AGENT
from update import DATA, TODAY, START, END, NOW, CONFIG_DATA, read, release, record, date

RSS_SOURCES = {
    "rss_cinema": ("Cinema e Afins", "https://cinemaeafins.com.br/feed/", "pt"),
    "rss_jbox": ("JBox", "https://www.jbox.com.br/feed/", "pt"),
    "rss_ann": ("Anime News Network", "https://www.animenewsnetwork.com/news/rss.xml", "en"),
    "rss_animeuk": ("Anime UK News", "https://animeuknews.net/feed/", "en"),
}
PT_MONTHS = ["janeiro","fevereiro","março","abril","maio","junho","julho","agosto","setembro","outubro","novembro","dezembro"]
EN_MONTHS = [x.lower() for x in list(calendar.month_name)[1:]]
MONTHS = {x:i+1 for names in (PT_MONTHS,EN_MONTHS) for i,x in enumerate(names)}
PT = "|".join(PT_MONTHS)
EN = "|".join(EN_MONTHS)
PROVIDERS = {
    "netflix":"Netflix", "hbo max":"HBO Max", "prime video":"Prime Video", "amazon prime video":"Prime Video",
    "disney+":"Disney+", "disney plus":"Disney+", "apple tv+":"Apple TV", "apple tv":"Apple TV",
    "paramount+":"Paramount+", "crunchyroll":"Crunchyroll", "globoplay":"Globoplay", "+sbt":"+SBT",
    "youtube":"YouTube", "hulu":"Hulu", "peacock":"Peacock", "max":"HBO Max",
}
NUMBERS = {"primeira":1,"segunda":2,"terceira":3,"quarta":4,"quinta":5,"sexta":6,
           "um":1,"uma":1,"dois":2,"duas":2,"três":3,"quatro":4,"cinco":5,"seis":6,"sete":7,
           "oito":8,"nove":9,"dez":10,"onze":11,"doze":12}
ROBOTS = {}

def norm(s):
    return " ".join(re.sub(r"[^\w]+"," ","".join(c for c in unicodedata.normalize("NFKD",s).lower() if not unicodedata.combining(c))).split())


def item_id(src, kind, title):
    return src+":"+hashlib.sha256((kind+"|"+norm(title)).encode()).hexdigest()[:18]


def clean(s):
    return " ".join((s or "").split()).strip()


def safe_url(url):
    try:
        p=urllib.parse.urlsplit(url or "")
        return url if p.scheme in ("http","https") and p.hostname else None
    except ValueError:
        return None


def tree(text):
    try:
        return lh.fromstring(text or "<div/>")
    except (ValueError, TypeError, lh.etree.ParserError):
        return lh.fromstring("<div/>")


def paragraphs(text):
    h=tree(text)
    nodes=h.xpath("//p|//li|//h2|//h3|//h4")
    return [clean(x.text_content()) for x in nodes if clean(x.text_content())] or [clean(h.text_content())]


def is_allowed(url):
    """Sem acesso se robots negar ou não puder ser verificado; feed oficial é endpoint publicado."""
    p=urllib.parse.urlsplit(url)
    root=p.scheme+"://"+p.netloc
    if root not in ROBOTS:
        try:
            data=fetch(root+"/robots.txt",max_body=512*1024,retries=1)
            robot=urllib.robotparser.RobotFileParser()
            robot.parse(data.decode("utf-8","replace").splitlines())
            ROBOTS[root]=robot
        except HTTPFailure as e:
            # 404/410: robots não publicado, conforme comportamento padrão.
            if e.status in (404,410):
                robot=urllib.robotparser.RobotFileParser()
                robot.parse([])
                ROBOTS[root]=robot
            else:
                raise
    return ROBOTS[root].can_fetch(AGENT,url)


def date_match(text, lang, pub=None):
    """Data explícita. Ano ausente: nunca precisa de ano fictício: só próximo dia/mês,
    ancorado na publicação e sinalizado como ano estimado. Estação sem mês = por definir."""
    months=PT if lang=="pt" else EN
    if lang=="pt":
        pattern=rf"\b(?:(\d{{1,2}})\s+de\s+)?({months})(?:\s+de\s+(20\d{{2}}))?\b"
        m=re.search(pattern,text,re.I)
        if not m:return None,"day",None
        day,month,year=m.groups()
    else:
        m=re.search(rf"\b({months})\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:,?\s+(20\d{{2}}))?\b",text,re.I)
        if m:
            month,day,year=m.groups()
        else:
            m=re.search(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+({months})(?:\s+(20\d{{2}}))?\b",text,re.I)
            if m:day,month,year=m.groups()
            else:
                m=re.search(rf"\b({months})\s+(20\d{{2}})\b",text,re.I)
                if not m:return None,"day",None
                month,year=m.groups();day=None
    n=MONTHS[month.lower()]
    note=None
    if not year:
        if not pub or not day:
            return None,"day",None
        y=pub.year
        try:
            d=dt.date(y,n,int(day))
            if d<pub-dt.timedelta(days=3): d=dt.date(y+1,n,int(day))
            if d>pub+dt.timedelta(days=210):return None,"day",None
            year=str(d.year)
            note="Ano estimado pela data de publicação; confira a fonte."
        except ValueError:
            return None,"day",None
    try:
        d=dt.date(int(year),n,int(day or 1)).isoformat()
    except ValueError:
        return None,"day",None
    return d,("day" if day else "month"),note


def in_window(d,precision="day"):
    if not d:return False
    end=d
    if precision=="month":
        y,m=map(int,d[:7].split("-"));end=f"{y:04}-{m:02}-{calendar.monthrange(y,m)[1]:02}"
    elif precision=="year":end=d[:4]+"-12-31"
    return START<=end and d<=END


def provider(text):
    for value,label in sorted(PROVIDERS.items(),key=lambda x:-len(x[0])):
        if value=="max": continue
        if re.search(r"(?<!\w)"+re.escape(value)+r"(?!\w)",text,re.I):
            return label
    return None


def region(text):
    if re.search(r"\b(?:no|para o|do|em todo o) Brasil\b|cinemas brasileiros|\bBrazil\b",text,re.I):return "BR"
    if re.search(r"\b(?:no Japão|in Japan|Japanese cinemas)\b",text,re.I):return "JP"
    if re.search(r"\b(?:nos EUA|United States|U\.S\. cinemas|U\.S\. premiere)\b",text,re.I):return "US"
    if re.search(r"\b(?:UK|United Kingdom|Reino Unido)\b",text,re.I):return "GB"
    if re.search(r"\b(?:mundialmente|globalmente|worldwide|globally)\b",text,re.I):return "GLOBAL"
    return None


def duration(text):
    m=re.search(r"\bDuração:\s*(?:(\d{1,2})\s*h\s*)?(?:(\d{1,3})\s*min)",text,re.I)
    return (int(m[1] or 0)*60+int(m[2])) if m else None


def strip_quotes(s):
    return clean(s).strip("“”‘’\"'–—: ")


def headline_name(headline):
    m=re.search(r"[“‘\"](.+?)[”’\"]",headline)
    if m:return strip_quotes(m[1])
    m=re.match(r"(?:Trailer|Teaser)(?: oficial)? (?:de|do|da) (.+?)(?:\s+(?:é divulgado|revela|ganha|tem|mostra)|[,;]|$)",headline,re.I)
    if m:return strip_quotes(m[1])
    if ":" in headline:
        before=headline.split(":",1)[0].strip()
        if len(before)>2 and len(before)<95:return before
    return None


def new_item(src, label, kind, name, original, url, when, precision, reg, mode, platform=None, season=None, total=None, note=None, runtime=None, pub=None, binge=False):
    if not name or len(name)>180 or not safe_url(url) or (when and not in_window(when,precision)):
        return None
    if not when:return None  # Notícias sem data/precisão não são calendário; não confundir publicação.
    year=when[:4] if kind=="movie" else None
    x=record(item_id(src,kind,original or name),kind,name,original or name,year,None,None,None,url,
             source=label, duration=runtime,trailer=None, checked_at=NOW, announced_at=pub.isoformat() if pub else None,
             title_localized=(src in ("rss_cinema","rss_jbox")))
    e=release(mode,when,reg,label,url,platform,precision=precision,note=note,season=season)
    x["releases"]=[e]
    if kind=="series" and season:
        eps=[]
        # Só preenche todos os números quando o anúncio diz explicitamente que saem juntos.
        if binge and total and precision=="day" and total<=60:
            for i in range(1,total+1):
                eps.append({**e,"number":i,"title":None,"duration":None,"time_br":None,"title_language":"original"})
        x["seasons"]=[{"number":season,"total":total,"schedule_complete":bool(eps),"episodes":eps}]
    return x


def parse_cinema(src,label,head,content,url,pub):
    ps=paragraphs(content)
    text=clean(" ".join(ps))
    names=r"primeira|segunda|terceira|quarta|quinta|sexta|\d+\s*[ªa]"
    for p in ps:
        m=re.search(rf"\b(?:a\s+)?({names})\s+temporada\s+(?:de|do|da)\s+(.+?)\s+estreia\s+(?:em|no dia)\s+(.+)",p,re.I)
        if not m:continue
        sn=NUMBERS.get(m[1].lower())
        if sn is None:
            n=re.search(r"\d+",m[1]);sn=int(n[0]) if n else None
        name=strip_quotes(m[2])
        when,precision,note=date_match(m[3],"pt",pub)
        plat=provider(m[3]);reg=region(m[3])
        total=None
        nearby=p+" "+" ".join(ps[max(0,ps.index(p)-1):ps.index(p)+3])
        t=re.search(r"\b(\d{1,2}|dois|três|quatro|cinco|seis|sete|oito|nove|dez|onze|doze)\s+episódios\b",nearby,re.I)
        if t: total=int(t[1]) if t[1].isdigit() else NUMBERS.get(t[1].lower())
        binge=bool(re.search(r"episódios\s+serão\s+disponibilizados\s+simultaneamente|todos os episódios.+(?:de uma vez|simultaneamente)",nearby,re.I))
        item=new_item(src,label,"series",name,None,url,when,precision,reg,"streaming" if plat else "series",plat,sn,total,note,pub=pub,binge=binge)
        if item:return [item]
    # Ficha de filme publicada no feed, não data da postagem.
    m=re.search(r"Título original:\s*(.+?)\s+Nacionalidade",text,re.I)
    if not m:return []
    original=strip_quotes(m[1]);name=headline_name(head)
    if not name:return []
    d=re.search(r"Data de estreia:\s*(.+?)(?:\s+Direção:|\s+Roteiro:|\s+Duração:|$)",text,re.I)
    if not d:return []
    when,precision,note=date_match(d[1],"pt",pub)
    # Região somente com vínculo explícito à mesma estreia. Nacionalidade não é região de lançamento.
    relevant=[p for p in ps if re.search(r"\b(?:estreia|lançamento|chega|será lançado)\b",p,re.I) and when and date_match(p,"pt",pub)[0]==when]
    context=" ".join(relevant)
    plat=provider(context)
    # Netflix/serviço anuncia o trailer e a estreia do mesmo filme, mas país não é inferido.
    if not plat:
        # Referência inequívoca ao filme da própria plataforma.
        mplat=re.search(r"\b(?:filme|longa|produção|drama) d[ao] (Netflix|Prime Video|Disney\+|HBO Max)\b",text,re.I)
        if mplat:plat=provider(mplat[1])
    if not plat:
        plat=provider(head) if re.search(r"\b(?:Netflix|Prime Video|Disney\+|HBO Max)\b",head,re.I) else None
    reg=region(context)
    mode="streaming" if plat else "cinema" if re.search(r"\b(?:nos cinemas|cinemas brasileiros)\b",context,re.I) else "release"
    item=new_item(src,label,"movie",name,original,url,when,precision,reg,mode,plat,note=note,runtime=duration(text),pub=pub)
    return [item] if item else []


def parse_jbox(src,label,head,content,url,pub):
    ps=paragraphs(content);name=headline_name(head)
    if not name:return []
    # Não reaproveitar artigos de games, reviews ou materiais de merchandising.
    if re.search(r"\b(?:mangá|jogo|game|livro|aniversário|colecionável)\b",head,re.I) and not re.search(r"\b(?:filme|série|anime|animê)\b",head,re.I):return []
    out=[]
    # Calendário explícito em lista: cada linha associa data aos países, sem usar país
    # mencionado em outra oração. Prioriza Brasil e inclui mercados quando explicitados.
    if "filme" in head.lower() and any("calendário de estreias internacionais" in p.lower() for p in ps):
        matches=[]
        countries={"Brasil":"BR","França":"FR","Argentina":"AR","Chile":"CL","Colômbia":"CO","Costa Rica":"CR","Itália":"IT","México":"MX","Peru":"PE","Canadá":"CA","Irlanda":"IE","Polônia":"PL","Espanha":"ES","Reino Unido":"GB","Estados Unidos":"US","Alemanha":"DE"}
        for p in ps:
            if not re.match(r"^\d{1,2} de ",p) or ":" not in p:continue
            datepart,places=p.split(":",1);d,precision,note=date_match(datepart,"pt",pub)
            if not d:continue
            for c,reg in countries.items():
                if re.search(r"(?<!\w)"+re.escape(c)+r"(?!\w)",places,re.I):matches.append((d,reg,precision,note))
        if matches:
            d,reg,precision,note=next((m for m in matches if m[1]=="BR"),matches[0])
            original=None
            mo=re.search(r"lançamento internacional de (.+?), filme do anim[êe]",ps[0],re.I) if ps else None
            if mo:original=strip_quotes(mo[1]);name=name+": "+original
            x=new_item(src,label,"movie",name,original,url,d,precision,reg,"cinema",note=note,pub=pub)
            if x:
                x["releases"]=[release("cinema",d,reg,label,url,precision=precision,note=note) for d,reg,precision,note in matches if in_window(d,precision)]
                return [x]
    for p in ps[:12]:
        if not re.search(r"(?:estreia|lançamento|chegará|será disponibilizad|lançamento previsto|exibição)",p,re.I):continue
        # Data e lugar precisam estar no mesmo trecho de anúncio; sem datas de histórico.
        if re.search(r"\b(?:último dia|já foi lançado|foi lançado|na época|começaram em|estreou em|foi iniciada|último sábado)\b",p,re.I):continue
        when,precision,note=date_match(p,"pt",pub)
        if not when:continue
        if re.search(r"estreia no Japão.+(?:outros países|diversos países|incluindo o Brasil)",p,re.I):continue
        reg=region(p);plat=provider(p) if re.search(r"(?:YouTube|Netflix|Prime Video|HBO Max|Disney\+|\+SBT|Crunchyroll)",p,re.I) else None
        cinema=bool(re.search(r"\bcinemas\b",p,re.I))
        # A Crunchyroll pode ser distribuidora cinematográfica, não streaming.
        if cinema:plat=None
        if not reg and not plat and not cinema:continue
        series=bool(re.search(r"\b(?:série|anime|animê|temporada|episódios)\b",head,re.I) and not re.search(r"\bfilme\b",head,re.I))
        if not series and not (cinema or re.search(r"\bfilme\b",head,re.I)):continue
        # O primeiro parágrafo do anúncio pode informar o nome completo de uma série.
        m=re.search(r"que\s+(.+?)\s+(?:\([^)]{1,100}\)\s+)?estreia\s+no Brasil",p,re.I)
        if series and m and len(m[1])<150:name=strip_quotes(re.sub(r"\s*\([^)]*\)$","",m[1]))
        item=new_item(src,label,"series" if series else "movie",name,None,url,when,precision,reg,
                      "streaming" if plat else "cinema" if cinema else "release",plat,note=note,pub=pub)
        if item:out.append(item);break
    return out


def parse_ann(src,label,head,content,url,pub):
    if not re.search(r"\b(?:TV Anime|Anime Film|Film|Manga Gets TV Anime)\b",head,re.I):return []
    if not re.search(r"\b(?:Debut|Debuts|Debuting|Premiere|Premieres|Opens|Gets TV Anime in|Opening)\b",head+" "+content,re.I):return []
    m=re.match(r"(.+?)(?:\s+Manga Gets TV Anime|\s+TV Anime|\s+Anime Film|\s+Film)",head,re.I)
    if not m:return []
    name=strip_quotes(m[1]);kind="movie" if re.search(r"\bFilm\b",head,re.I) and not re.search(r"\bTV Anime\b",head,re.I) else "series"
    # Reject multi-article release roundups and casting news with no date.
    if re.search(r"\b(?:releases|review|game|manga releases|202\d\s+crayon)\b",name,re.I):return []
    season=None
    sm=re.search(r"(?:\bSeason\s+(\d+)|\b(\d+)(?:st|nd|rd|th) Season)",head,re.I)
    if sm:season=int(sm[1] or sm[2]);name=re.sub(r"\s+Season\s+\d+$","",name,flags=re.I)
    when,precision,note=date_match(head,"en",pub)
    if not when:when,precision,note=date_match(content,"en",pub)
    # English source is not proof of the Brazilian date.
    reg=region(head+" "+content)
    mode="tv" if "tv anime" in head.lower() else "cinema" if "film" in head.lower() and re.search(r"\bopens|theatrical|cinemas?\b",head+" "+content,re.I) else "release"
    item=new_item(src,label,kind,name,None,url,when,precision,reg,mode,season=season,note=note,pub=pub)
    return [item] if item else []


def parse_animeuk(src,label,head,content,url,pub):
    m=re.search(r"(?:UK|Irish|Ireland|UK and Ireland)\s+Theatrical Release\s+for\s+(.+)",head,re.I)
    if not m:return []
    when,precision,note=date_match(content,"en",pub)
    item=new_item(src,label,"movie",strip_quotes(m[1]),None,url,when,precision,"GB","cinema",note=note,pub=pub)
    return [item] if item else []


PARSERS={"rss_cinema":parse_cinema,"rss_jbox":parse_jbox,"rss_ann":parse_ann,"rss_animeuk":parse_animeuk}


def parse_rss(src,raw):
    label,url,lang=RSS_SOURCES[src]
    if b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
        raise ValueError("XML não seguro")
    root=ET.fromstring(raw)
    nodes=root.findall(".//item")
    if not nodes:raise RuntimeError("Feed não contém itens RSS; formato pode ter mudado.")
    results={}
    for n in nodes[:50]:
        head=n.findtext("title") or ""
        link=n.findtext("link")
        if not safe_url(link):continue
        raw_content=n.findtext("{http://purl.org/rss/1.0/modules/content/}encoded") or n.findtext("description") or ""
        desc=clean(tree(n.findtext("description") or "<p/>").text_content())
        try:pub=email.utils.parsedate_to_datetime(n.findtext("pubDate")).date()
        except (ValueError,TypeError,AttributeError):pub=None
        if pub and pub<TODAY-dt.timedelta(days=120):continue
        content=raw_content if src in ("rss_cinema","rss_jbox") else desc
        for x in PARSERS[src](src,label,head,content,link,pub):
            results[x["id"]]=x
    return list(results.values())


def rss_collect(src):
    _,url,_=RSS_SOURCES[src]
    # Endpoint RSS explicitamente fornecido pelo editor; também respeitar robots.
    if not is_allowed(url):raise RuntimeError("robots.txt não autoriza esta origem.")
    incoming=parse_rss(src,fetch(url,max_body=3*1024*1024))
    # Feeds rotativos não contêm todos os anúncios anteriores. Preservar registros dentro da janela,
    # com sua data de observação original; anúncio novo para a mesma obra substitui o anterior.
    byid={x["id"]:x for x in read(DATA/f"{src}.json",{}).get("items",[])
          if any(in_window(r.get("date"),r.get("precision","day")) for r in x.get("releases",[]))}
    byid.update({x["id"]:x for x in incoming})
    return list(byid.values())


def celltext(cell):
    cp=lh.fromstring(lh.tostring(cell))
    for n in cp.xpath(".//sup|.//style|.//span[contains(@class,'sortkey')]"):
        n.drop_tree()
    return clean(cp.text_content())


def table_grid(table):
    """Expande rowspan/colspan para não atribuir datas de um filme ao seguinte."""
    spans={}
    for row in table.xpath("./tbody/tr|./tr"):
        columns={};updated={}
        for col,(node,left) in spans.items():
            columns[col]=node
            if left>1:updated[col]=(node,left-1)
        pos=0
        for node in row.xpath("./th|./td"):
            while pos in columns:pos+=1
            colspan=int(node.get("colspan","1"));rowspan=int(node.get("rowspan","1"))
            if not 1<=colspan<=15 or not 1<=rowspan<=300:raise ValueError("Tabela inválida")
            for i in range(colspan):
                columns[pos+i]=node
                if rowspan>1:updated[pos+i]=(node,rowspan-1)
            pos+=colspan
        spans=updated
        yield [columns.get(i) for i in range(max(columns,default=-1)+1)]


def wiki_parse(raw,year,url):
    h=tree(raw);out={}
    for table in h.xpath("//table[contains(concat(' ',normalize-space(@class),' '),' wikitable ')]"):
        rows=table.xpath("./tbody/tr|./tr")
        if not rows:continue
        headers=[celltext(x) for x in rows[0].xpath("./th|./td")]
        if len(headers)<3 or headers[0].lower()!="opening" or headers[1].lower()!="title":continue
        for grid in table_grid(table):
            if len(grid)<4 or any(x is None for x in grid[:3]):continue
            mon=celltext(grid[0]).lower().replace(" ","")
            day=celltext(grid[1])
            name=celltext(grid[2])
            if mon not in EN_MONTHS or not name or len(name)>180 or name=="Title":continue
            if day.isdigit():
                try:d=dt.date(year,MONTHS[mon],int(day)).isoformat()
                except ValueError:continue
                precision="day"
            elif re.fullmatch(r"(?:TBA|TBD|—|–|\?)",day,re.I):
                d=dt.date(year,MONTHS[mon],1).isoformat();precision="month"
            else:continue
            if not in_window(d,precision):continue
            al=grid[2].xpath(".//a[starts-with(@href,'/wiki/') or starts-with(@href,'./') or starts-with(@href,'https://en.wikipedia.org/wiki/')]")
            wiki_title=None
            if al:
                href=al[0].get("href","")
                if "redlink=" not in href and ":" not in href.split("/wiki/")[-1].removeprefix("./"):
                    wiki_title=urllib.parse.unquote(href.split("/wiki/")[-1].removeprefix("./")).split("#")[0].replace("_"," ")
            item=record(item_id("wikipedia","movie",name),"movie",name,name,str(year),None,None,None,url,source="Wikipédia",duration=None,trailer=None,wiki_title=wiki_title,checked_at=NOW,title_localized=False)
            item["releases"]=[release("release",d,None,"Wikipédia",url,precision=precision,note="Lista de filmes americanos; a tabela não garante país ou modalidade de estreia.")]
            # Região/modalidade não inferidas pelo estúdio produtor.
            out[item["id"]]=item
    return list(out.values())


def wikidata_enrich(items):
    """Consulta em lotes, sem token: Wikipédia → Wikidata P345 (IMDb), P577 (lançamento).
    Mantém datas regionais separadas e precisão original; não confunde data e plataforma."""
    titles={x["wiki_title"]:x for x in items if x.get("wiki_title")}
    pages={}
    def api(endpoint,params):
        import json
        u=endpoint+"?"+urllib.parse.urlencode(params)
        return json.loads(fetch(u,headers={"Accept":"application/json"},max_body=10*1024*1024,retries=1))
    for offset in range(0,len(titles),40):
        group=list(titles)[offset:offset+40]
        try:
            d=api("https://en.wikipedia.org/w/api.php",{"action":"query","format":"json","prop":"pageprops|langlinks","ppprop":"wikibase_item","lllang":"pt","lllimit":50,"titles":"|".join(group),"redirects":1})
            aliases={x["to"]:x["from"] for k in ("normalized","redirects") for x in d.get("query",{}).get(k,[])}
            for page in d.get("query",{}).get("pages",{}).values():
                name=page.get("title");original=aliases.get(name,name)
                item=titles.get(original) or titles.get(name) or titles.get(aliases.get(original, original))
                q=(page.get("pageprops") or {}).get("wikibase_item")
                if item and q:pages[q]=item;item["wikidata_id"]=q
        except Exception as e:
            print(f"Enriquecimento Wikipédia: {e}",file=sys.stderr)
            break
    countries={"Q155":"BR","Q30":"US","Q17":"JP","Q145":"GB","Q16":"CA","Q183":"DE","Q142":"FR","Q38":"IT","Q29":"ES","Q45":"PT","Q884":"KR","Q148":"CN","Q408":"AU","Q668":"IN","Q96":"MX"}
    for offset in range(0,len(pages),35):
        try:
            d=api("https://www.wikidata.org/w/api.php",{"action":"wbgetentities","format":"json","ids":"|".join(list(pages)[offset:offset+35]),"props":"labels|claims","languages":"pt-br|pt|en"})
            for q,entity in d.get("entities",{}).items():
                x=pages.get(q)
                if not x:continue
                x["wikidata_refreshed"]=True
                claims=entity.get("claims",{})
                labels=entity.get("labels",{})
                localized=(labels.get("pt-br") or labels.get("pt") or {}).get("value")
                if localized and len(localized)<180:
                    x["title"]=localized;x["title_localized"]=True
                    x["title_priority"]=75 if (labels.get("pt-br") or {}).get("value") else 70
                    x["title_source"]="Wikidata"
                    x["title_source_url"]=f"https://www.wikidata.org/wiki/{q}"
                def value(stmt):
                    return stmt.get("mainsnak",{}).get("datavalue",{}).get("value")
                idval=next((value(s) for s in claims.get("P345",[]) if isinstance(value(s),str) and re.fullmatch(r"tt\d+",value(s))),None)
                x["imdb"]=idval
                for stmt in claims.get("P577",[]):
                    if stmt.get("rank")=="deprecated":continue
                    val=value(stmt)
                    if not isinstance(val,dict):continue
                    p=val.get("precision",0);t=val.get("time","")
                    match=re.match(r"\+(\d{4})-(\d{2})-(\d{2})T",t)
                    if not match or p<9:continue
                    y,m,day=match.groups();precision="day" if p>=11 else "month" if p==10 else "year"
                    when=f"{y}-{m if p>=10 else '01'}-{day if p>=11 else '01'}"
                    if not date(when) or not in_window(when,precision):continue
                    places=[s.get("datavalue",{}).get("value",{}).get("id") for s in stmt.get("qualifiers",{}).get("P291",[]) if isinstance(s.get("datavalue",{}).get("value"),dict)]
                    regions={countries.get(p) for p in places} or {None}
                    # Só tratar como Brasil quando o qualificador corresponde explicitamente ao país.
                    for reg in regions:
                        x["releases"].append(release("release",when,reg,"Wikidata",f"https://www.wikidata.org/wiki/{q}",precision=precision,note="Data de publicação/lançamento; cinema e streaming não discriminados."))
                x["releases"]=list({(e["kind"],e["date"],e["region"],e["source"]):e for e in x["releases"]}.values())
        except Exception as e:
            print(f"Enriquecimento Wikidata: {e}",file=sys.stderr)
            break
    return items


def wikipedia_collect():
    years=range(int(START[:4]),int(END[:4])+1);all_items=[]
    for year in years:
        url=f"https://en.wikipedia.org/wiki/List_of_American_films_of_{year}"
        if not is_allowed(url):raise RuntimeError("robots.txt não autoriza a página.")
        try:
            raw=fetch(url,max_body=8*1024*1024)
        except HTTPFailure as e:
            if e.status==404 and year>TODAY.year:continue
            raise
        chunk=wiki_parse(raw,year,url)
        if not chunk:
            # Ano anterior/futuro pode não ter lançamentos na janela por motivos legítimos.
            if year==TODAY.year or year==int(END[:4]):
                print(f"Wikipédia {year}: nenhum item na janela.",file=sys.stderr)
        all_items.extend(chunk)
    result=list({x["id"]:x for x in all_items}.values())
    if CONFIG_DATA.get("wikidata_enrichment",True) and result:
        result=wikidata_enrich(result)
    # Preservar identidade/nomes localizados se enriquecimento auxiliar falhar temporariamente.
    prev={x["id"]:x for x in read(DATA/"wikipedia.json",{}).get("items",[])}
    for x in result:
        old=prev.get(x["id"],{})
        if not x.get("imdb") and old.get("imdb"):x["imdb"]=old["imdb"]
        if not x.get("title_localized") and old.get("title_localized"):
            x["title"]=old["title"];x["title_localized"]=True
            for key in ("title_priority","title_source","title_source_url","title_aliases","original_title_verified"):
                if key in old:x[key]=old[key]
            if old.get("original_title_verified"):x["original_title"]=old.get("original_title") or x["original_title"]
        if not x.get("wikidata_id") and old.get("wikidata_id"):x["wikidata_id"]=old["wikidata_id"]
        if not x.get("wikidata_refreshed"):
            for r in old.get("releases",[]):
                if r.get("source")=="Wikidata" and in_window(r.get("date"),r.get("precision","day")):
                    x["releases"].append(r)
    return result
