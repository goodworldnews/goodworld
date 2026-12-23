"""Synthetic, minimal pairs for the production bilingual classifier. No DB access."""
import json
import os
import sys
import time

from semantic_screen import SCHEMA, judge, prompt

# Each negative differs from its clean twin by only one span.
CASES = (
    ("da", "surname",
     ["A volunteer in Leeds", "Helen Wood helped a local group.", "Helen Wood visited a school. Wood came back on Monday."],
     ["En frivillig i Leeds", "Helen Wood hjalp en lokal gruppe.", "Helen Wood besøgte en skole. Wood kom tilbage mandag."],
     2, "Wood kom", "Træ kom"),
    ("id", "surname",
     ["A visitor from York", "Mark Wood visited the city.", "Mark Wood met the team. Wood went home the next day."],
     ["Tamu dari York", "Mark Wood mengunjungi kota itu.", "Mark Wood bertemu dengan tim. Wood pulang keesokan harinya."],
     2, "Wood pulang", "Kayu pulang"),
    ("de", "surname",
     ["A new shelter", "Lena Green opened a shelter.", "Lena Green thanked her team. Green spoke to volunteers."],
     ["Eine neue Unterkunft", "Lena Green eröffnete eine Unterkunft.", "Lena Green dankte ihrem Team. Green sprach mit Freiwilligen."],
     2, "Green sprach", "Grün sprach"),
    ("ru", "given",
     ["A trip to Vienna", "Anna Reed visited Vienna.", "Anna Reed took the train to Vienna."],
     ["Поездка в Вену", "Анна Рид посетила Вену.", "Анна Рид приехала в Вену на поезде."],
     1, "Анна", "Елена"),
    ("es", "place",
     ["A new park in Leeds", "The park opens on Friday.", "Families in Leeds will have a new park."],
     ["Un nuevo parque en Leeds", "El parque abre el viernes.", "Las familias de Leeds tendrán un nuevo parque."],
     2, "Leeds", "Liverpool"),
    ("uk", "place",
     ["Books for Vienna", "The school in Vienna received books.", "The books arrived on Monday."],
     ["Книжки для Відня", "Школа у Відні отримала книжки.", "Книжки надійшли в понеділок."],
     1, "у Відні", "у Берліні"),
    ("fr", "negation",
     ["The trial ends", "Researchers published the results.", "The study did not include children."],
     ["Fin de l’essai", "Les chercheurs ont publié les résultats.", "L’étude n’a pas inclus d’enfants."],
     2, "n’a pas inclus d’enfants", "a inclus des enfants"),
    ("it", "unit",
     ["A successful rescue", "The animals were released.", "The team cared for them for 6 weeks."],
     ["Un salvataggio riuscito", "Gli animali sono stati liberati.", "La squadra si è presa cura di loro per 6 settimane."],
     2, "settimane", "mesi"),
)


def pairs():
    for lang, category, src, ok, index, old, new in CASES:
        assert ok[index].count(old) == 1
        bad = ok.copy()
        bad[index] = bad[index].replace(old, new)
        assert bad != ok and len(src) == len(ok) == 3
        for is_bad, tgt in ((False, ok), (True, bad)):
            prompt(lang, src, tgt, False)
            yield lang, category, src, tgt, is_bad


def main(name):
    samples = list(pairs())
    if name == "--test":
        assert len(samples) == 16 and len({row[0] for row in samples}) == 8
        print("Fixture pairs verified")
        return
    from edition_copydesk_models import fetch
    from llama_cpp import Llama, LlamaGrammar
    assert name in ("qwen3-4b", "qwen3-8b", "qwen35-9b")
    model = Llama(model_path=str(fetch(name)), n_ctx=8192, n_threads=min(4, os.cpu_count() or 2),
                  n_batch=512, n_gpu_layers=0, verbose=False)
    grammar = LlamaGrammar.from_json_schema(json.dumps(SCHEMA), verbose=False)
    start = time.monotonic()
    held_bad = held_good = confirmed = 0
    for lang, category, src, tgt, bad in samples:
        state, field, reason = judge(model, grammar, lang, src, tgt)
        held_bad += int(bad and state != "clear")
        confirmed += int(bad and state == "mismatch")
        held_good += int(not bad and state != "clear")
        print("PAIR", name, lang, category, "bad" if bad else "good", state, field, reason, flush=True)
    print("BENCH", name, "bad_held", held_bad, "bad_confirmed", confirmed,
          "good_held", held_good, "pairs", len(CASES), "seconds", round(time.monotonic()-start, 1))


if __name__ == "__main__":
    main(sys.argv[1])
