#!/usr/bin/env python3
"""Bounded synthetic comparison of sentence correction + audit against whole-article baseline."""
import json, os, resource, sys, time
from offline_model_benchmark import CASES, get_model
from segmented_review import review, selftest, EDIT_SCHEMA, AUDIT_SCHEMA

# Field-specific reference checks, used ONLY for these synthetic benchmark fixtures.
# Correct words must occur in the corresponding statement, not somewhere in the article.
RULES={
"de":{"title":[r"woch"],"summary":[r"nicht|keine|keiner"],"body":[r"52\s*woch",r"(?:heilt|heilung).{0,55}(?:nicht|kein)|(?:nicht|kein).{0,55}(?:heilt|heilung)",r"kinder.{0,70}(?:nicht|kein)|(?:nicht|kein).{0,70}kinder"],"forbid":[r"52\s*tage"]},
"es":{"title":[r"semana"],"summary":[r"\bno\b|sin cura"],"body":[r"52\s*semana",r"\bno\s+(?:cura|es una cura|puede curar)",r"\bno\s+(?:incluy|particip|contó)"],"forbid":[r"52\s*días"]},
"zh":{"title":[r"52\s*(?:周|星期)"],"summary":[r"并非|不代表|不能|不是|不意味着|非治愈"],"body":[r"52\s*(?:周|星期)",r"不能治愈|无法治愈|并非治愈|不能根治|并不能治愈|不治愈|无法根治",r"不包括儿童|未包括儿童|没有儿童|未纳入儿童|不包含儿童|未纳入任何儿童|不涉及儿童|儿童未|未涉及儿童|没有纳入儿童"],"forbid":[r"52\s*天"]},
"uk":{"title":[r"видр"],"summary":[r"видр",r"місяц"],"body":[r"видр",r"3\s*місяц",r"не довод|не свідч|не означ|не підтвердж",r"не оприлюд|не публіку|не було опублік|не опубліку"],"forbid":[r"бобр|3\s*тижн"]},
"fr":{"title":[r"loutre"],"summary":[r"loutre",r"3\s*mois"],"body":[r"loutre",r"3\s*mois",r"ne prouve pas|ne démontre pas|ne signifie pas|ne permet pas|n'indique pas",r"aucune estimation|pas d.estimation"],"forbid":[r"castor|\botters?\b|3\s*semaines"]},
"pl":{"title":[r"wydr"],"summary":[r"wydr",r"3\s*miesi"],"body":[r"wydr",r"3\s*miesi",r"nie dowodzi|nie oznacza|nie świadczy|nie potwierdza",r"nie opublikow|nie podano|nie przedstawiono"],"forbid":[r"bobr|bobrów|obórc|3\s*tygod"]},
}
import re
def reference_checks(language,draft):
    rules=RULES[language];checks={}
    for field in ("title","summary","body"):
        for i,pattern in enumerate(rules[field]):
            checks[field+":"+str(i)]=bool(re.search(pattern,draft[field],re.I))
    for i,pattern in enumerate(rules["forbid"]):
        checks["forbid:"+str(i)]=not bool(re.search(pattern," ".join(draft.values()),re.I))
    return checks

def main():
    if len(sys.argv)==2 and sys.argv[1]=="--selftest":
        selftest()
        for language,_,machine,_ in CASES:
            assert not all(reference_checks(language,machine).values()),language
        print("All deliberately corrupted fixtures fail the field-specific checks.")
        return
    selected=sys.argv[1].split(",")
    assert selected and len(selected)<=2 and all(x in RULES for x in selected)
    from llama_cpp import Llama,LlamaGrammar
    model=Llama(model_path=str(get_model("qwen3-4b")),n_ctx=8192,n_threads=min(4,os.cpu_count() or 2),n_batch=256,n_gpu_layers=0,verbose=False)
    edit_grammar=LlamaGrammar.from_json_schema(json.dumps(EDIT_SCHEMA),verbose=False)
    audit_grammar=LlamaGrammar.from_json_schema(json.dumps(AUDIT_SCHEMA),verbose=False)
    rows=[]
    for language,source,machine,_ in CASES:
        if language not in selected:continue
        start=time.monotonic()
        row={"language":language,"eligible":False}
        try:
            draft,reports=review(model,edit_grammar,audit_grammar,source,machine,language)
            checks=reference_checks(language,draft)
            row.update(draft=draft,segments=reports,eligible=all(r["state"]=="pass" for r in reports),
                       reference_checks=checks,reference_pass=all(checks.values()),
                       changed=sum(r["changed"] for r in reports))
        except Exception as exc:
            row["error"]=type(exc).__name__+":"+str(exc)[:80]
        row["seconds"]=round(time.monotonic()-start,2);rows.append(row)
        print("SEGMENT_CASE "+json.dumps(row,ensure_ascii=False),flush=True)
    summary={"cases":len(rows),"screen_pass":sum(r["eligible"] for r in rows),
             "reference_pass":sum(r.get("reference_pass",False) for r in rows),
             "both":sum(r["eligible"] and r.get("reference_pass",False) for r in rows),
             "seconds":round(sum(r["seconds"] for r in rows),2),
             "max_rss_mib":round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,1)}
    print("SEGMENT_SUMMARY "+json.dumps(summary),flush=True)
    print("Synthetic-only result; reference checks are imperfect and no output is approved or published.",flush=True)
if __name__=="__main__":main()
