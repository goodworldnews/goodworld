"""Offline regression tests for bounded recovery of rejected translations."""
import unittest
from translate_priority_models import (
    TranslationValidationError, resilient_translate, split_for_recovery,
)

class RecoveryTests(unittest.TestCase):
    def test_lossless_split(self):
        source = "The research team carefully examined the evidence. The results were confirmed in a second independent study."
        parts = split_for_recovery(source)
        self.assertIsNotNone(parts)
        self.assertEqual(" ".join(parts), source)

    def test_split_recovery_preserves_both_halves(self):
        source = "The research team carefully examined the evidence. The results were confirmed in a second independent study."
        left, right = split_for_recovery(source)
        translated = {left: "Istraživački tim je pažljivo ispitao dokaze.",
                      right: "Rezultati su potvrđeni u drugoj nezavisnoj studiji."}
        def infer(text, retry):
            return translated.get(text, text)
        self.assertEqual(resilient_translate("bs", source, infer),
                         translated[left] + " " + translated[right])

    def test_short_alternate_decoding(self):
        source = "The trial included more than fifty participants."
        calls = []
        def infer(text, retry):
            calls.append(retry)
            return "U ispitivanju je učestvovalo više od pedeset osoba." if retry else text
        self.assertNotEqual(resilient_translate("bs", source, infer), source)
        self.assertEqual(calls, [False, True])

    def test_failure_remains_failure(self):
        with self.assertRaises(TranslationValidationError):
            resilient_translate("ka", "The researchers independently confirmed the results of the study.",
                                lambda text, retry: "")
    
    def test_missing_target_script_is_rejected(self):
        with self.assertRaises(TranslationValidationError):
            resilient_translate("hy", "The researchers independently confirmed the results of the study.",
                                lambda text, retry: "This is still a different English sentence.")

if __name__ == "__main__":
    unittest.main()
