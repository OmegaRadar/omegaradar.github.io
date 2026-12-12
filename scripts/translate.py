#!/usr/bin/env python3
"""Traduções locais opcionais pelo Argos; original preservado e tradução identificada."""
import os
import sys
from update import DATA, read, write, synopsis

def main():
    if os.getenv("RADAR_TRANSLATE", "true").lower() in ("0","false","no"):
        return
    try:
        import argostranslate.package as packages
        import argostranslate.translate as translate
        from langdetect import detect, DetectorFactory
        DetectorFactory.seed = 0
    except ImportError:
        print("Tradutor local indisponível. Dados originais preservados.")
        return
    lang_codes = {"zh-cn":"zh","zh-tw":"zh","pt-br":"pt"}
    languages = [x.strip() for x in os.getenv("RADAR_LANGUAGES", "en,es,fr,de,it").split(",") if x.strip()]
    if "en" not in languages:
        languages.append("en")
    try:
        installed = {(p.from_code,p.to_code) for p in packages.get_installed_packages()}
        missing = [("en","pt")] + [(lang,"en") for lang in languages if lang not in ("en","pt")]
        missing = [pair for pair in missing if pair not in installed]
        if missing:
            packages.update_package_index()
            available = packages.get_available_packages()
            for src,dst in missing:
                model = next((p for p in available if p.from_code==src and p.to_code==dst),None)
                if model:
                    try:
                        packages.install_from_path(model.download())
                    except Exception as e:
                        print(f"Modelo {src}→{dst} indisponível: {type(e).__name__}", file=sys.stderr)
    except Exception as e:
        print("Falha ao preparar modelos:",type(e).__name__,file=sys.stderr)
    limit = int(os.getenv("RADAR_TRANSLATION_LIMIT","500"))
    used = 0
    cache = {}
    def pt(text, hint=None):
        nonlocal used
        if not text or used >= limit:
            return None
        if text in cache:
            return cache[text]
        try:
            code = hint or lang_codes.get(detect(text),None) or detect(text)
            if code=="pt":
                return text
            if code not in languages:
                return None
            used += 1
            result = translate.translate(text,code,"pt").strip()
            if result:
                cache[text]=result
                return result
        except Exception:
            return None
    for name in ("tvmaze","tmdb"):
        path=DATA/f"{name}.json"
        feed=read(path,{})
        changed=False
        for item in feed.get("items",[]):
            if not item.get("synopsis") and item.get("summary_original"):
                result=pt(item["summary_original"])
                if result:
                    item["synopsis"]=synopsis(result)
                    item["summary_language"]="automatic"
                    changed=True
            for season in item.get("seasons",[]):
                for ep in season.get("episodes",[]):
                    original=ep.get("title")
                    if not original or ep.get("title_language")!="original" or len(original.split())<3:
                        continue
                    result=pt(original)
                    if result and result!=original:
                        ep.update(title_original=original,title=result,title_language="automatic")
                        changed=True
        if changed:
            write(path,feed)
    print(f"Traduções tentadas: {used}. Textos sem modelo ou idioma detectável permanecem por definir/originais.")

if __name__=="__main__":
    main()
