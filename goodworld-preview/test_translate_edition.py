"""Offline prepublication checks. No token, network or model download."""
import unittest
from unittest.mock import Mock, patch
import translate_edition as ed


class TestEdition(unittest.TestCase):
    def setUp(self):
        self.one = "The research team carefully followed the young birds in a protected forest."
        self.two = "In September the independent observers confirmed that all of them had survived."
        self.source = self.one + " " + self.two
        self.left = "El equipo siguió de cerca a las aves jóvenes en un bosque protegido."
        self.right = "En septiembre, observadores independientes confirmaron que todas habían sobrevivido."

    def test_wrong_localized_year_rejected(self):
        with self.assertRaises(ed.TranslationValidationError):
            ed.checked_output("bn", "November 1, 2026", "১ নভেম্বর, ২০১২")
        for language, value in [("bn","১ নভেম্বর, ২০২৬"),("ar","١ نوفمبر ٢٠٢٦")]:
            self.assertEqual(ed.checked_output(language, "November 1, 2026", value), value)

    def test_missing_sentence_recovered_within_paragraph(self):
        model = Mock()
        model.translate.side_effect = {self.source:self.right,self.one:self.left,self.two:self.right}.__getitem__
        text = self.one+"\n\n"+self.source
        self.assertEqual(ed.translate_field("es",model,text),self.left+"\n\n"+self.left+" "+self.right)

    def test_omission_retry_keeps_clean_candidate(self):
        self.assertFalse(ed.possible_omission(self.source,"森で鳥を観察した。全羽の生存を確認した。"))
        self.assertFalse(ed.possible_omission(self.source,"পাখি দেখা হয়েছে। সব বেঁচে ছিল।"))
        self.assertTrue(ed.possible_omission(self.source,self.right))
        self.assertFalse(ed.possible_omission("The U.S. team measured a 6.23 percent increase in the number of birds this year.",self.right))

    def test_partial_copy_detected(self):
        self.assertTrue(ed.english_passage(self.source, self.left+" "+self.two))
        self.assertTrue(ed.english_passage(self.source, "Переклад. "+self.one.upper()+" Зміна."))
        self.assertFalse(ed.english_passage(self.source, self.left+" "+self.right))

    def test_references_and_names(self):
        link = "https://example.org/this/is/the/source/for/the/right/to/reuse/the/photographs"
        name = "National Environment and Planning Agency, Hope Zoo, Caribbean Coastal Area Management Foundation"
        self.assertFalse(ed.english_passage(link, link))
        self.assertFalse(ed.english_passage(name, name))
        self.assertFalse(ed.english_passage(self.source, "The research team слідкувала за птахами."))

    def test_non_latin_reworded_leak_and_proper_name(self):
        value = "النتيجة. Some pupils report that they settle differencess more quickly because they understand one another better."
        with self.assertRaises(ed.TranslationValidationError):
            ed.checked_output("ar", self.source, value)
        name = "فاز المشروع بجائزة Friends of the Faculty of Engineering Innovation Award في ألمانيا."
        self.assertEqual(ed.checked_output("ar", self.source, name),name)

    def test_latin_languages_not_selected_by_foreign_script_heuristic(self):
        translated = "Het team presenteerde de resultaten van het onderzoek in de stad."
        self.assertEqual(ed.checked_output("nl",self.source,translated),translated)

    def test_most_of_a_headline_left_in_english(self):
        title = "NOAA Funds Six New Projects to Restore Habitat in Collaboration with Recreational Anglers"
        with self.assertRaises(ed.TranslationValidationError):
            ed.checked_output("uk",title,"NOAA Funds Six New Projects to Restore Habitat in Collaboration with База відпочинку")

    def test_split_recovery(self):
        model = Mock()
        model.translate.side_effect = {self.source:self.left+" "+self.two,
                                       self.one:self.left, self.two:self.right}.__getitem__
        self.assertEqual(ed.translate_field("es", model, self.source), self.left+" "+self.right)
        self.assertEqual(model.translate.call_count, 3)

    def test_failed_sentence_rejects_complete_result(self):
        model = Mock()
        model.translate.side_effect = lambda text: self.left if text==self.one else text
        with self.assertRaises(ed.TranslationValidationError):
            ed.translate_field("es", model, self.source)
        self.assertEqual(model.translate.call_count, 3)

    def test_short_title_no_fake_year(self):
        with self.assertRaises(ed.TranslationValidationError):
            ed.checked_output("uk", "The telescope unveils seven new images", "У 2017 році оприлюднили сім знімків")
        for text in ("Nearly 2,000 fish", "Nearly 2 000 fish", "The year 2000"):
            self.assertTrue(ed.checked_output("uk", text, "Виявлено 2000 риб"))

    def test_no_split_on_decimal_or_us_abbreviation(self):
        text = "The U.S. Fish and Wildlife Service reported a 6.23 percent increase on Jan. 5. More work is needed."
        self.assertEqual(list(ed.retry_segments(text)), text.rsplit(" More",1)[:1]+["More work is needed."])

    def test_no_retry_of_model_outage(self):
        model = Mock()
        model.translate.side_effect = OSError("no model")
        with self.assertRaises(RuntimeError):
            ed.translate_field("uk", model, self.source)
        self.assertEqual(model.translate.call_count, 1)

    def test_paragraph_and_url_survive_retry(self):
        url = "https://example.org/articles/public-reference-1234567890123456789"
        model = Mock()
        model.translate.side_effect = lambda s: {self.one:self.left,self.two:self.right}.get(s,s)
        self.assertEqual(ed.translate_field("es",model,self.source+"\n\n"+url),
                         self.left+" "+self.right+"\n\n"+url)

    def test_failed_draft_never_saved_or_logged(self):
        pending = {"source_count":10,"date":"2026-01-15","rows":[
            {"title":"First test","summary":"A short note","body":self.source,
             "candidate_id":"example","source_fingerprint":"fixture"}]}
        model = Mock()
        model.translate.side_effect = lambda t: t if len(t)>20 else "Título en español"
        with patch.object(ed, "get_pending",return_value=pending), \
             patch.object(ed, "ensure_translation",return_value=model), \
             patch.object(ed, "call") as call, patch("builtins.print") as log:
            with self.assertRaises(RuntimeError):
                ed.run("es")
        call.assert_not_called()
        self.assertNotIn(self.one, str(log.call_args_list))

    def test_numeric_localization_and_counts(self):
        self.assertFalse(ed.suspect("1,368 coins at 6.23 percent", "১ ৩৬৮ মুদ্রা ৬,২৩ শতাংশ"))
        self.assertFalse(ed.suspect("More than 1,600", "Más de 1.600"))
        self.assertTrue(ed.suspect("157 of 437, 85 of 467", "157 de 437"))
        self.assertTrue(ed.suspect("78 rescued, all 78 survived", "78 rescapés"))
        self.assertTrue(ed.suspect("6.23 percent", "6,2 Prozent"))
        self.assertTrue(ed.suspect("6,893 metres", "6993 meetrit"))

    def test_missing_number_recovered_locally(self):
        a,b = "They rescued 78 fish in total.", "All 78 survived at the hatchery."
        left,right = "En total rescataron 78 peces.", "Los 78 sobrevivieron en el criadero."
        source = a+" "+b
        model=Mock()
        model.translate.side_effect={source:left+" Sobrevivieron en el criadero.",a:left,b:right}.__getitem__
        self.assertEqual(ed.translate_field("es",model,source),left+" "+right)
        self.assertEqual(model.translate.call_count,3)

    def test_duplicate_sentence_recovered(self):
        model=Mock()
        model.translate.side_effect={self.source:self.left+" "+self.left+" "+self.right,
                                     self.one:self.left,self.two:self.right}.__getitem__
        self.assertEqual(ed.translate_field("es",model,self.source),self.left+" "+self.right)

    def test_bad_optional_retry_never_replaces_original(self):
        a,b = "There were 5 patients.", "The study is ongoing."
        left,right = "Había cinco pacientes.", "El estudio continúa."
        source = a+" "+b
        model=Mock()
        model.translate.side_effect={source:left+" "+right,a:a,b:right}.__getitem__
        self.assertEqual(ed.translate_field("es",model,source),left+" "+right)

if __name__ == "__main__":
    unittest.main()
