#!/usr/bin/env python3
"""Translate only the private, verified edition manifest using existing offline models.
Never print source text, tokens or translations; never publish an artifact.
"""
import json, os, re, sys, time, urllib.request, urllib.parse, unicodedata
from collections import Counter
from translate_news import TARGETS, TARGETS_PRIORITY, ensure_translation, trans
from translate_priority_models import engine_for, validate, TranslationValidationError

ENDPOINT="https://jdmpmrhyjitmjyjuhtds.supabase.co/functions/v1/goodworld-edition-translations"
AUDIENCE="https://www.goodworld.news/edition-translations"

def call(payload):
    url=os.environ["ACTIONS_ID_TOKEN_REQUEST_URL"]
    url+=("&" if "?" in url else "?")+urllib.parse.urlencode({"audience":AUDIENCE})
    request=urllib.request.Request(url,headers={"Authorization":"Bearer "+os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]})
    with urllib.request.urlopen(request,timeout=30) as resp:
        token=json.load(resp)["value"]
    request=urllib.request.Request(ENDPOINT,data=json.dumps(payload).encode("utf-8"),headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"},method="POST")
    with urllib.request.urlopen(request,timeout=45) as resp:
        return json.load(resp)

def get_pending(language):
    data=call({"action":"list","language":language})
    if not isinstance(data.get("rows"),list) or not 0<=data.get("source_count",-1)<=10:
        raise RuntimeError("Invalid edition response")
    if data["source_count"]!=10:
        raise RuntimeError("Edition is incomplete")
    return data

# Additional prepublication checks. A successful machine draft is still unreviewed.
_URL = re.compile(r"https?://[^\s<>]+", re.I)
_WORD = re.compile(r"[^\W\d_]+", re.UNICODE)
_ENGLISH = frozenset("a an and are as at by for from had has have in into is it of on that the their this to was were which will with".split())
_YEAR = re.compile(r"(?<![\d.,])(?:19|20)[0-9]{2}(?!\d)")
_CUT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9])")
_ABBR = re.compile(r"(?:\b[A-Z]\.|\b(?:Mr|Mrs|Dr|Prof|St|No|Sept|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Oct|Nov|Dec)\.)$")


def english_passage(source, value):
    """Match copied prose, ignoring URLs, short quotations and isolated names."""
    words = _WORD.findall(_URL.sub(" ", source))
    if len(words) < 10:
        return False
    # Match contiguous words, not just the Latin characters of a mixed sentence.
    output = [w.casefold() for w in _WORD.findall(_URL.sub(" ", value))]
    windows = {tuple(output[i:i+10]) for i in range(len(output)-9)}
    for i in range(len(words)-9):
        phrase = words[i:i+10]
        if (sum(w.islower() for w in phrase) >= 6
                and sum(w.casefold() in _ENGLISH for w in phrase) >= 2
                and tuple(w.casefold() for w in phrase) in windows):
            return True
    return False


_NON_LATIN = frozenset("ar be bg bn el hi hy ja ka ko mk ru uk ur zh".split())
_LATIN_RUN = re.compile(r"[A-Za-z]+(?:[.,'’()\s:-]+[A-Za-z]+){8,}")
_PROSE_WORDS = _ENGLISH | frozenset("they them because can about after who where under".split())


def mixed_prose(language, source, value):
    """Catch long English runs even when a model alters a word or two."""
    if language not in _NON_LATIN:
        return False
    original = _URL.sub(" ", source).strip()
    stripped = _URL.sub(" ", value)
    # A translated suffix does not make a copied headline a translation.
    prefix = original.split()
    if len(prefix) >= 9 and stripped.casefold().startswith(" ".join(prefix[:9]).casefold()):
        if original.casefold() in stripped.casefold() or any(
                word.islower() and word in _PROSE_WORDS for word in prefix[:9]):
            return True
    for run in _LATIN_RUN.finditer(stripped):
        words = _WORD.findall(run.group())
        if (sum(w.islower() and len(w)>1 for w in words) >= 5
                and sum(w.casefold() in _PROSE_WORDS for w in words) >= 2):
            return True
    return False


def decimal_digits(text):
    """Keep punctuation and normalize decimal scripts, including Bengali dates."""
    return "".join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in text)


def checked_output(language, source, value):
    result = validate(language, source, value)
    if english_passage(source, result) or mixed_prose(language, source, result):
        raise TranslationValidationError("Copied English passage")
    # Years in a machine draft must have a basis in the same source field.
    years = set(_YEAR.findall(decimal_digits(_URL.sub(" ", result))))
    if years:
        original = decimal_digits(_URL.sub(" ", source))
        normalized = re.sub(r"(?<=\d)[,\u00a0\u202f ](?=\d{3}\b)", "", original)
        if years - set(_YEAR.findall(normalized)) - set(_YEAR.findall(original)):
            raise TranslationValidationError("Unexpected year in translation")
    return result


def retry_segments(line):
    """Keep normal sentence boundaries and never slice a word or a decimal."""
    pos = 0
    for match in _CUT.finditer(line):
        if _ABBR.search(line[:match.start()]):
            continue
        yield line[pos:match.start()].strip()
        pos = match.end()
    yield line[pos:].strip()


_NUMERIC = re.compile(r"[0-9]+(?:[.,][0-9]+|[ '\u2019][0-9]{3}(?![0-9]))*")
_SENTENCE = re.compile(r"(?:[.!?。！？।؟]+(?:\s+|$)|\n+)")


def numeric_values(s, english=False):
    """Compare digit scripts and localized grouping. Preserve repeated quantities."""
    s = unicodedata.normalize("NFKC", _URL.sub(" ", s))
    s = decimal_digits(s)
    s = s.replace("٫", ".").replace("٬", ",")
    result = Counter()
    for v in _NUMERIC.findall(s):
        v = re.sub("[ '\u2019]", "", v)
        if re.fullmatch(r"[1-9][0-9]{0,2}(?:,[0-9]{3})+", v):
            v = v.replace(",", "")
        elif not english and re.fullmatch(r"[1-9][0-9]{0,2}(?:\.[0-9]{3})+", v):
            v = v.replace(".", "")
        result[v.replace(",", ".")] += 1
    return result


def duplicate_sentence(s):
    parts = (" ".join(t.casefold().split()) for t in _SENTENCE.split(s))
    counts = Counter(t for t in parts if len(t) >= 48)
    return any(n > 1 for n in counts.values())


_BOUNDARY = re.compile(r"(?:[.!?]+[»”’\"')]*\s+|[。！？։؟۔।]+[」』»”’\"')]*\s*)")


def possible_omission(source, value):
    """Prompt a bounded retry for shortened paragraphs, never approve on counts."""
    original = [line.strip() for line in source.splitlines() if line.strip()]
    output = [line.strip() for line in value.splitlines() if line.strip()]
    if len(output) < len(original):
        return True
    if len(output) != len(original):
        return False
    for src, dst in zip(original, output):
        if len(src) < 70 or len(dst) >= .92 * len(src) or _URL.search(src):
            continue
        sentences = list(retry_segments(src))
        if len(sentences) >= 2 and len([t for t in _BOUNDARY.split(dst) if t.strip()]) < len(sentences):
            return True
    return False


def suspect(source, value):
    """Heuristic to attempt a narrower draft, never an editorial decision."""
    if numeric_values(source, english=True) - numeric_values(value):
        return True
    return possible_omission(source, value) or (duplicate_sentence(value) and not duplicate_sentence(source))


def translate_field(language, model, source):
    initial = None
    try:
        initial = checked_output(language, source, trans(model, source))
    except RuntimeError as error:
        # trans wraps inference errors. Do not retry model/setup errors here.
        if not (isinstance(error, TranslationValidationError)
                or isinstance(error.__cause__, TranslationValidationError)
                or str(error) == "Invalid machine translation result"):
            raise
    if initial is None:
        return translate_segments(language, model, source)
    if not suspect(source, initial):
        return initial
    # A local number written in words can also raise a warning. Keep the existing
    # structurally valid draft unless a split retry resolves all detected problems.
    lines = [line for line in source.splitlines() if line.strip()]
    if not any(len(list(retry_segments(line))) > 1 or re.search(r"[,;:]\s+", line) for line in lines):
        return initial
    try:
        candidate = translate_segments(language, model, source, check_parts=True)
    except TranslationValidationError:
        return initial
    if (not suspect(source, candidate)
            and numeric_values(candidate) == numeric_values(source, english=True)
            and len(candidate) >= max(1, len(initial)*0.45)):
        return candidate
    return initial


def translate_segments(language, model, source, check_parts=False):
    # A single bounded retry with finer context. A rejected fragment invalidates
    # the whole field. No partial checkpoint or English substitution is allowed.
    lines = []
    for line in source.strip().split("\n"):
        if not line.strip():
            lines.append("")
            continue
        parts = list(retry_segments(line))
        if len(parts) == 1 and not _URL.search(line):
            # For a single sentence retry only at a natural clause boundary.
            cuts = [m for m in re.finditer(r"(?<=[,;:])\s+", line)
                    if 24 <= m.start() <= len(line) - 24]
            if cuts:
                cut = min(cuts, key=lambda m: abs(m.start()-len(line)/2))
                parts = [line[:cut.start()].strip(), line[cut.end():].strip()]
        translated = []
        for part in parts:
            if _URL.fullmatch(part):
                translated.append(part)
                continue
            value = model.translate(part)
            value = checked_output(language, part, value)
            if check_parts and (value.casefold() == part.strip().casefold() or suspect(part, value)
                                or len(value) < max(1, len(part)*.18)):
                raise TranslationValidationError("Unreliable segment in optional retry")
            translated.append(value)
        lines.append(" ".join(translated))
    return checked_output(language, source, "\n".join(lines))


def run(language):
    data=get_pending(language)
    if not data["rows"]:
        print(language+": no missing translations",flush=True)
        return
    model=ensure_translation(language)
    saved=failed=0
    start=time.monotonic()
    for row in data["rows"]:
        if time.monotonic()-start>=2700:
            failed+=1
            break
        try:
            values={k:translate_field(language,model,row[k]) for k in ("title","summary","body")}
            # Structural guards do not certify meaning or fluency.
            if len(values["body"])<max(80,int(len(row["body"])*0.18)):
                raise ValueError("Body too short")
            if any(values[k].strip().casefold()==row[k].strip().casefold() for k in values):
                raise ValueError("Untranslated field")
            result=call({"action":"save","language":language,"date":data["date"],"id":row["candidate_id"],"fingerprint":row["source_fingerprint"],"engine":engine_for(language),**values})
            if result.get("saved") is not True:
                raise RuntimeError("Save not confirmed")
            saved+=1
            print(language+": saved "+str(saved),flush=True)
        except Exception as exc:
            failed+=1
            print(language+": rejected or failed ("+type(exc).__name__+")",flush=True)
    remaining=len(get_pending(language)["rows"])
    print(language+": remaining "+str(remaining),flush=True)
    if failed or remaining:
        raise RuntimeError("Partial edition translation")

def main():
    if sys.argv[1:]==["--plan"]:
        try:
            data=call({"action":"plan"})
            languages=data.get("languages")
            if not isinstance(languages,list) or len(set(languages))!=len(languages) or any(x not in TARGETS for x in languages):
                raise RuntimeError("Invalid language plan")
            if data.get("ready") is not True or data.get("source_count")!=10:
                raise RuntimeError("Edition is incomplete")
            print(json.dumps(languages,separators=(",",":")))
            return 0
        except Exception as exc:
            print("Edition plan failed: "+type(exc).__name__,file=sys.stderr)
            return 1
    if len(sys.argv)!=3 or sys.argv[1] not in ("--needs-work","--translate") or sys.argv[2] not in TARGETS:
        return 2
    try:
        if sys.argv[1]=="--needs-work":
            print("true" if get_pending(sys.argv[2])["rows"] else "false")
        else:
            run(sys.argv[2])
        return 0
    except Exception as exc:
        print("Edition translation failed: "+type(exc).__name__,file=sys.stderr)
        return 1
if __name__=="__main__":
    sys.exit(main())
