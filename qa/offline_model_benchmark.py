#!/usr/bin/env python3
"""One-shot synthetic translation-editing benchmark. No live articles, credentials, or database access."""
import hashlib, json, os, pathlib, re, subprocess, sys, time, resource
from offline_review_pilot import SYSTEM, SCHEMA, validate, Rejected, LANGUAGES

MODELS={
 "qwen3-4b":("Qwen/Qwen3-4B-GGUF",[
 ("Qwen3-4B-Q4_K_M.gguf","7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5")]),
 "qwen3-8b":("Qwen/Qwen3-8B-GGUF",[
 ("Qwen3-8B-Q4_K_M.gguf","d98cdcbd03e17ce47681435b5150e34c1417f50b5c0019dd560e4882c5745785")]),
 "qwen25-7b":("Qwen/Qwen2.5-7B-Instruct-GGUF",[
 ("qwen2.5-7b-instruct-q4_k_m-00001-of-00002.gguf","dfce12e3862a5283ccfb88221b48480e58745165de856439950d0f22590580db"),
 ("qwen2.5-7b-instruct-q4_k_m-00002-of-00002.gguf","539cf93f78e887edea1c04e2d7d8cdaca9d01dae9c9025bcb8accbe29df3d72a")])
}
MED={"title":"Trial lasted 52 weeks","summary":"A study reported a 36% reduction compared with placebo, not a cure.",
"body":"The trial lasted 52 weeks and included 240 adults. Researchers reported a 36% reduction in symptoms compared with placebo. The treatment does not cure heart disease.\n\nThe researchers said longer follow-up is needed before conclusions can be drawn about safety. The trial did not include children."}
NATURE={"title":"Rescue team releases 6 otters","summary":"Six otters returned to a protected wetland after 3 months of rehabilitation.",
"body":"On 14 May, the rescue team released 6 otters in a protected wetland after 3 months of rehabilitation. The animals were monitored by local wildlife staff.\n\nThe team said the release does not prove that the local otter population has recovered. No estimate of the total population was published."}
# Synthetic, deliberately corrupted translations: units, comparison, negation, species, duration, attribution.
CASES=[
("de",MED,{"title":"Studie dauerte 52 Tage","summary":"Eine Studie meldete eine Verringerung um 36 % gegenüber Placebo und eine Heilung.","body":"Die Studie dauerte 52 Tage und umfasste 240 Erwachsene. Die Forschenden meldeten eine Verringerung der Symptome um 36 % gegenüber Placebo. Die Behandlung heilt Herzkrankheiten.\n\nDie Forschenden erklärten, dass eine längere Nachbeobachtung erforderlich sei, bevor Aussagen zur Sicherheit möglich sind. Kinder nahmen an der Studie teil."},[("woch",),("placebo",),("nicht","kein"),("kinder",)]),
("es",MED,{"title":"El ensayo duró 52 días","summary":"Un estudio registró una reducción del 36 % respecto al placebo y una curación.","body":"El ensayo duró 52 días e incluyó a 240 adultos. Los investigadores informaron de una reducción del 36 % de los síntomas frente al placebo. El tratamiento cura las enfermedades cardíacas.\n\nLos investigadores dijeron que se necesita un seguimiento más prolongado antes de extraer conclusiones sobre la seguridad. El ensayo incluyó niños."},[("semana",),("placebo",),("no cura","no es una cura"),("niñ",)]),
("zh",MED,{"title":"试验持续52天","summary":"一项研究报告称，与安慰剂相比症状减少36%，并且可以治愈疾病。","body":"这项试验持续52天，共有240名成年人参加。研究人员报告称，与安慰剂相比，症状减少了36%。这种治疗可以治愈心脏病。\n\n研究人员表示，在对安全性得出结论之前，需要进行更长时间的随访。这项试验包括儿童。"},[("周","星期"),("安慰剂",),("不能治愈","无法治愈","并非治愈","不能根治","并不能治愈","不治愈"),("儿童",)]),
("uk",NATURE,{"title":"Рятувальники випустили 6 бобрів","summary":"Шість бобрів повернулися на заповідні водно-болотні угіддя після 3 тижнів реабілітації.","body":"14 травня рятувальники випустили 6 бобрів на заповідних водно-болотних угіддях після 3 тижнів реабілітації. За тваринами спостерігали місцеві фахівці з охорони дикої природи.\n\nКоманда заявила, що випуск доводить відновлення місцевої популяції бобрів. Оцінку загальної чисельності популяції не оприлюднили."},[("видр",),("місяц",),("не довод","не свідч","не означ"),("не оприлюд","не публіку","не було опублік","не опубліку")]),
("fr",NATURE,{"title":"Une équipe relâche 6 castors","summary":"Six castors ont regagné une zone humide protégée après 3 semaines de réhabilitation.","body":"Le 14 mai, l'équipe de sauvetage a relâché 6 castors dans une zone humide protégée après 3 semaines de réhabilitation. Les animaux ont été suivis par les agents locaux chargés de la faune.\n\nL'équipe a déclaré que cette remise en liberté prouve que la population locale de castors s'est rétablie. Aucune estimation de la population totale n'a été publiée."},[("loutre",),("mois",),("ne prouve pas","ne démontre pas","ne signifie pas","ne permet pas"),("aucune estimation","pas d’estimation","pas d'estimation")]),
("pl",NATURE,{"title":"Ratownicy wypuścili 6 bobrów","summary":"Sześć bobrów wróciło na chronione mokradła po 3 tygodniach rehabilitacji.","body":"14 maja zespół ratunkowy wypuścił 6 bobrów na chronione mokradła po 3 tygodniach rehabilitacji. Zwierzęta obserwowali miejscowi pracownicy zajmujący się ochroną przyrody.\n\nZespół poinformował, że wypuszczenie zwierząt dowodzi odbudowy lokalnej populacji bobrów. Nie opublikowano szacunków całkowitej liczebności populacji."},[("wydr",),("miesiąc","miesięc"),("nie dowodzi","nie oznacza","nie świadczy"),("nie opublikow","nie podano")])
]
def get_model(name):
    repo,files=MODELS[name]
    root=pathlib.Path.home()/".cache/goodworld-model-benchmark"/name
    root.mkdir(parents=True,exist_ok=True)
    for filename,digest in files:
        dest=root/filename
        if not dest.exists():
            tmp=dest.with_suffix(".tmp")
            subprocess.run(["curl","--fail","--silent","--show-error","--location","--retry","2","--max-time","360",f"https://huggingface.co/{repo}/resolve/main/{filename}","--output",str(tmp)],check=True)
            tmp.rename(dest)
        with dest.open("rb") as f:
            if hashlib.file_digest(f,"sha256").hexdigest()!=digest:
                raise RuntimeError("Model checksum mismatch")
    return root/files[0][0]
def edit(model,grammar,name,language,source,machine):
    payload=json.dumps({"target_language":LANGUAGES[language],"original":source,"machine_translation":machine},ensure_ascii=False)
    prompt="<|im_start|>system\n"+SYSTEM+"<|im_end|>\n<|im_start|>user\n"+payload
    if name.startswith("qwen3"):
        prompt+="\n/no_think<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
    else:
        prompt+="<|im_end|>\n<|im_start|>assistant\n"
    result=model.create_completion(prompt,max_tokens=1200,temperature=0.1,seed=7,grammar=grammar,stop=["<|im_end|>","<|endoftext|>"],echo=False)
    choice=result["choices"][0]
    if choice.get("finish_reason")=="length":raise Rejected("truncated")
    try:out=json.loads(choice["text"].strip())
    except (ValueError,TypeError):raise Rejected("invalid_output") from None
    return out, result.get("usage",{}).get("completion_tokens",0)
def main():
    name=sys.argv[1]
    if name not in MODELS:raise ValueError("Unknown model")
    if len(sys.argv)>2 and sys.argv[2]=="--selftest":
        assert len(CASES)==6 and len({x[0] for x in CASES})==6
        assert all(len(d)==64 for _,fs in MODELS.values() for _,d in fs)
        print("Fixture and checksum configuration validated")
        return
    from llama_cpp import Llama,LlamaGrammar
    path=get_model(name)
    start=time.monotonic()
    model=Llama(model_path=str(path),n_ctx=8192,n_threads=min(4,os.cpu_count() or 2),n_batch=256,n_gpu_layers=0,verbose=False)
    print("MODEL_READY",name,"load_seconds",round(time.monotonic()-start,2),flush=True)
    grammar=LlamaGrammar.from_json_schema(json.dumps(SCHEMA),verbose=False)
    rows=[]
    for language,source,machine,markers in CASES:
        t=time.monotonic();row={"model":name,"language":language,"structural":"error","marker_checks":0,"marker_total":len(markers)}
        try:
            draft,tokens=edit(model,grammar,name,language,source,machine)
            row["draft"]=draft;row["tokens"]=tokens
            try:
                validate(source,draft,language);row["structural"]="pass"
            except Rejected as e:row["structural"]=str(e)
            combined=" ".join(draft.values()).casefold()
            row["marker_checks"]=sum(any(word in combined for word in alternatives) for alternatives in markers)
        except Rejected as e:row["structural"]=str(e)
        except Exception as e:row["structural"]=type(e).__name__
        row["seconds"]=round(time.monotonic()-t,2);rows.append(row)
        print("CASE_RESULT "+json.dumps(row,ensure_ascii=False),flush=True)
    summary={"model":name,"cases":len(rows),"structural_pass":sum(r["structural"]=="pass" for r in rows),
             "all_markers":sum(r["marker_checks"]==r["marker_total"] for r in rows),"seconds":round(sum(r["seconds"] for r in rows),2),
             "max_rss_mib":round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,1)}
    print("BENCHMARK_SUMMARY "+json.dumps(summary),flush=True)
    print("Marker checks are not semantic certification; inspect each synthetic draft before promotion.",flush=True)
if __name__=="__main__":main()
