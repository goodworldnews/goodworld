"""Compare offline models with two known public articles and synthetic corruptions."""
import json,sys,time
from pathlib import Path
from edition_copydesk import Editor,Invalid,check,FIELDS,LANGUAGES,numeric
from offline_model_benchmark import CASES,get_model
from segmented_review_benchmark import reference_checks

def main():
    if sys.argv[1:]==["--test"]:
        assert len(LANGUAGES)==48
        assert numeric("1,368 in 2026 at 6.23") == numeric("1 368 en 2026 à 6,23")
        assert numeric("52 weeks and 52 patients")!=numeric("52 patients")
        for _,s,_,_ in CASES:
            try:check(s,dict(s))
            except Invalid:continue
            raise AssertionError("untranslated")
        print("Guard checks OK")
        return
    name,lang=sys.argv[1:]
    sample=next(c for c in CASES if c[0]==lang)
    source,flawed=sample[1:3]
    article_id=("42629bef-f596-4f88-8e2a-49a277c7c70e" if lang in ("de","zh","es") else
                "c6d9be0d-12ca-419e-8683-12e5e243d3a0")
    doc=json.loads((Path(__file__).parents[1]/"goodworld-preview"/"translations"/(lang+".json")).read_text())
    row=doc["stories"][article_id]
    editor=Editor(get_model(name))
    def emit(**kw):
        print("GW_CHECK",json.dumps(dict(model=name,language=lang,**kw)),flush=True)
    t=time.monotonic()
    emit(kind="corrupted",verdict=editor.audit(lang,source,flawed),sec=round(time.monotonic()-t,1))
    for label,original in [("control",source),("article",{f:row["original_"+f] for f in FIELDS})]:
        t=time.monotonic()
        try:
            result=editor.translate(lang,original)
            generation=time.monotonic()-t
            try:
                check(original,result)
                structural="ok"
            except Invalid as exc:
                structural=str(exc)
            audit=editor.audit(lang,original,result)
            measures=reference_checks(lang,result) if label=="control" else {}
            emit(kind=label,structural=structural,verdict=audit,markers=sum(measures.values()),
                 total=len(measures),generate=round(generation,1),sec=round(time.monotonic()-t,1))
        except Invalid as exc:
            emit(kind=label,error=str(exc))
if __name__=="__main__":
    main()
