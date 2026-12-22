"""Network-free tests of the translation pipeline, using temporary fixtures."""
import json
import pathlib
import tempfile
import unittest
from unittest.mock import patch
import translate_news as t
import merge_translation_artifacts as merge
import audit_news_translations as audit


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = pathlib.Path(self.temp.name)
        self.out = self.root / "translations"
        self.out.mkdir()
        self.source = {"id":"fixture", "slug":"fixture", "title":"A new scientific finding",
                       "summary":"Researchers report an early result.",
                       "body":"The experiment has not yet been replicated.",
                       "published_at":"2026-12-03T08:00:00+00:00"}
        self.valid = {"title":"Un nuevo hallazgo científico", "summary":"Los investigadores informan de un resultado preliminar.",
                      "body":"El experimento todavía no se ha replicado.",
                      **{"original_"+k:self.source[k] for k in ("title","summary","body")}}
        self.addCleanup(patch.stopall)
        patch.object(t,"OUT",self.out).start()

    def save(self, entries):
        (self.out/"es.json").write_text(json.dumps({"stories":entries}),encoding="utf-8")

    def test_held_translation_is_not_regenerated(self):
        held={**self.source,"_held":["es"]}
        self.assertEqual(t.pending_for_language("es",[held]),0)
        self.assertEqual(t.pending_for_language("de",[held]),1)
        self.save({"fixture":self.valid})
        self.assertEqual(t.pending_for_language("es",[held]),1)
        with patch.object(t,"ensure_translation",side_effect=AssertionError("unexpected generation")):
            t.translate_language("es",[held])
        self.assertEqual(json.loads((self.out/"es.json").read_text())["stories"],{})
        self.assertEqual(t.pending_for_language("es",[self.source]),1)

    def test_complete_archive_needs_no_model(self):
        self.save({"fixture":self.valid})
        with patch.object(t,"ensure_translation",side_effect=AssertionError("model loaded unnecessarily")):
            self.assertEqual(t.pending_for_language("es",[self.source]),0)
            self.assertEqual(t.translate_language("es",[self.source]),0)

    def test_changed_source_and_untranslated_body_are_pending(self):
        self.save({"fixture":{**self.valid,"body":self.source["body"]}})
        self.assertEqual(t.pending_for_language("es",[self.source]),1)
        self.assertFalse(merge.valid({**self.valid,"body":self.source["body"]},self.source))
        self.save({"fixture":self.valid})
        self.assertEqual(t.pending_for_language("es",[{**self.source,"body":"An amended source."}]),1)

    def test_missing_and_withdrawn_articles(self):
        self.save({"withdrawn":self.valid})
        self.assertEqual(t.pending_for_language("es",[self.source]),2)

    def test_publish_valid_fixture_without_network(self):
        class FakeModel:
            def translate(self,text):
                return {"A new scientific finding":"Un nuevo hallazgo científico",
                        "Researchers report an early result.":"Los investigadores informan de un resultado preliminar.",
                        "The experiment has not yet been replicated.":"El experimento todavía no se ha replicado."}[text]
        with patch.object(t,"ensure_translation",return_value=FakeModel()):
            self.assertEqual(t.translate_language("es",[self.source]),1)
        written=json.loads((self.out/"es.json").read_text())["stories"]["fixture"]
        self.assertTrue(t.valid_translation(written,self.source))
        self.assertEqual(t.pending_for_language("es",[self.source]),0)

    def test_empty_feed_cannot_create_audit(self):
        with patch.object(audit,"get_public_feed",return_value=[]), patch.object(audit,"ROOT",self.root):
            with self.assertRaises(RuntimeError):
                audit.audit()
        self.assertFalse((self.root/"translation-health.json").exists())

    def test_audit_marks_english_body_invalid(self):
        self.save({"fixture":{**self.valid,"body":self.source["body"]}})
        with patch.object(audit,"get_public_feed",return_value=[self.source]), patch.object(audit,"ROOT",self.root), patch.object(audit,"OUT",self.out), patch.object(audit,"TARGETS",("es",)):
            result=audit.audit()
        self.assertEqual(result["languages"]["es"]["invalid"],1)
        self.assertFalse(result["languages"]["es"]["complete"])

if __name__=="__main__":
    unittest.main()
