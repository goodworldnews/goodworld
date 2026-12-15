"""Only hard-coded synthetic fixtures enter this comparison. No external inputs."""
import json,sys,time
from edition_copydesk_models import fetch
from edition_copydesk import Editor,Invalid,check
from offline_model_benchmark import CASES

CONTROL={
    "title":"A local first as more patients reach an eye clinic",
    "summary":"Immediate results and personal advice helped more people attend a specialist appointment. The study measured attendance, not recovery of eyesight.",
    "body":"Researchers at 14 hospitals in two regions tested a new way to help people with diabetes see a specialist. Within eight weeks, 157 of the 437 patients who received their results immediately and spoke to a nurse attended the clinic. Among those who followed the usual referral process, 85 of 467 attended.\n\nThe researchers said the results were encouraging. The study did not show whether patients recovered their eyesight and did not include children."
}
def main():
    name,lang=sys.argv[1:]
    assert name in ("qwen35-4b","qwen35-9b") and lang in ("it","uk")
    editor=Editor(fetch(name))
    for example in [CONTROL,CASES[-1][1]]:
        t=time.monotonic()
        try:
            result=editor.translate(lang,example)
            check(example,result)
            print("GW_STYLE",json.dumps([name,lang,round(time.monotonic()-t),result],ensure_ascii=False),flush=True)
        except Invalid as exc:
            print("GW_STYLE",name,lang,str(exc),flush=True)
if __name__=="__main__":
    main()
