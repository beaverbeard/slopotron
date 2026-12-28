"""Hand-labelled examples based on the original checklist at a4158fb."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / ".claude/skills/slopotron"


def check(text, *args, rhythm=False):
    hits = json.loads(subprocess.check_output(
        [sys.executable, "-B", str(SKILL / "scripts/markers.py"), *args],
        input=text, encoding="utf-8",
    ))
    # Rhythm describes the whole text; the examples here label single matches.
    return [h for h in hits if (h["kind"] == "rhythm") == rhythm]


class Markers(unittest.TestCase):
    def test_checklist_examples(self):
        examples = [
            ("В современном мире данный метод является передовой разработкой.",
             ["В современном мире", "данный", "является", "передовой"]),
            ("Ответ [cite: 3] и turn7search22.\nЕщё 【4†source】", ["[cite: 3]", "turn7search22", "【4†source】"]),
            ("См. [ссылка] &mdash; [дата]", ["[ссылка]", "&mdash;", "[дата]"]),
            ("А\u202fБ\ue200X\ue201\ue202", ["\u202f", "\ue200", "\ue201", "\ue202"]),
            ("https://site.ru/?utm_source=chatgpt.com", ["utm_source=chatgpt.com"]),
            ("<think>текст</think>\n:::writing{variant=email}", ["<think>", "</think>", ":::writing{variant="]),
            ("В 9:15 открыл окно. Холодно.", []),
            ("Вчера появился ключевойслог. Преданный друг.", []),
            ("Пример `oaicite`, «Важно отметить».\n```md\n<think>\n```\n> [дата]", []),
        ]
        for text, expected in examples:
            with self.subTest(text=text):
                self.assertEqual([h["match"] for h in check(text)], expected)

    def test_special_types_keep_technical_hits_and_positions(self):
        for kind in ("academic", "legal", "news"):
            self.assertEqual(check("Данный метод является новым.\n«Цитата» oaicite", "--text-type", kind),
                             [dict(kind="citation", line=2, column=10, match="oaicite")])

    def test_thresholds_and_channel(self):
        self.assertEqual(check("Однако. " * 4 + "Кроме того, также."), [])
        self.assertEqual(len(check("Однако. " * 5)), 5)
        self.assertEqual(len(check("Также. Кроме того. При этом.")), 3)
        self.assertEqual(check("- Чай"), [])
        self.assertEqual(check("- Чай", "--post")[0]["kind"], "post")

    def test_references_and_coverage(self):
        core = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        full = core
        for name in ("source", "technical", "language", "structure", "calibration", "voice"):
            path = f"references/{name}.md"
            self.assertIn(path, core)
            full += (SKILL / path).read_text(encoding="utf-8")
        self.assertGreaterEqual(full.count("- [ ]"), 118)


class ModelHabits(unittest.TestCase):
    def test_chat_heading_is_not_a_prose_subject(self):
        self.assertEqual(check("Вариант 2 выбрали после проверки."), [])
        self.assertEqual([h["match"] for h in check("Вариант 2:")], ["Вариант 2"])

    def test_rhythm_excludes_direct_speech(self):
        text = "«" + ("Я дошёл до пустого дома. " * 5).strip() + "»"
        self.assertEqual(check(text, rhythm=True), [])

    def test_modern_phrases_and_chat_remains(self):
        examples = [
            ("Это не просто цифры, а новый взгляд.", ["Это не просто цифры, а"]),
            ("Удалёнка — это не просто формат работы, это образ мышления.", ["это не просто формат работы, это"]),
            ("Качество играет ключевую роль и открывает новые горизонты.", ["играет ключевую роль", "новые горизонты"]),
            ("Это позволяет экономить.", ["Это позволяет"]),
            ("Конечно! Вот письмо.\nТекст.\nХотите, чтобы я сократил?", ["Конечно! Вот", "Хотите, чтобы я"]),
            ("Здравствуйте, [Имя клиента]!\n[Ваша должность]\n[часы работы]",
             ["[Имя клиента]", "[Ваша должность]", "[часы работы]"]),
            ("Я не просто устал. Он играет главную роль в пьесе. Мы вышли на новый рынок.", []),
            ("Если нужно, позвоните. Могу прийти в пять. [смеётся] [Имя](https://site.ru)", []),
        ]
        for text, expected in examples:
            with self.subTest(text=text):
                self.assertEqual([h["match"] for h in check(text) if h["kind"] != "word"], expected)

    def test_rhythm_needs_five_even_sentences(self):
        even = "Мы открыли новый большой магазин. " * 5
        self.assertEqual([h["match"] for h in check(even, rhythm=True)], ["<3: 0.0"])
        self.assertEqual(check("Мы открыли новый большой магазин. " * 4, rhythm=True), [])
        self.assertEqual(check(even, "--text-type", "interface", rhythm=True), [])
        uneven = "Нет. Он долго шёл по мокрой пустой улице мимо закрытых магазинов и думал о доме. "
        self.assertEqual(check(uneven * 3, rhythm=True), [])


class Inflections(unittest.TestCase):
    def test_paradigms_preserve_original_spelling(self):
        forms = (
            "Данная данные данного данную данными указанных вышеупомянутым "
            "ключевая существенного значительными беспрецедентной передовую "
            "инновационною уникальные революционным бесшовном фундаментальную "
            "являются являлась являться являлись являюсь являемся является "
            "осуществляют обеспечивали позволяют способствуете демонстрировал "
            "являющийся являвшихся позволяющих обеспечивающий осуществляемый "
            "демонстрируемого свидетельствующая способствовавшие "
            "свидетельствуют ландшафтов экосистем экосистемами синергией левереджа"
        )
        self.assertEqual([h["match"] for h in check(forms)], forms.split())

    def test_boundaries_and_register(self):
        self.assertEqual(check("Переданные показания проявляются. Данные2, сверхключевая."), [])
        for kind in ("academic", "news", "legal"):
            self.assertEqual(check("Данная методика позволяет работать.", "--text-type", kind), [])

    def test_interface_keeps_words_but_skips_post_layout(self):
        self.assertEqual([h["match"] for h in check("- Данная кнопка", "--post", "--text-type", "interface")],
                         ["Данная"])

    def test_overlapping_phrase_counts_once(self):
        self.assertEqual([h["match"] for h in check("Данные говорят о значительном росте.")],
                         ["Данные говорят", "значительном"])


class MultilineQuotes(unittest.TestCase):
    def test_pairs_preserve_coordinates(self):
        for left, right in [('«', '»'), ('“', '”'), ('„', '“'), ('‘', '’'), ('"', '"')]:
            with self.subTest(left=left):
                text = f"Текст {left}данный\r\n\r\n[дата] является{right} oaicite"
                self.assertEqual(check(text), [
                    dict(kind="citation", line=3, column=18, match="oaicite")
                ])

    def test_nested_escaped_and_unclosed(self):
        self.assertEqual(check('«Текст „данный“\n«важно отметить»\n[дата]»'), [])
        self.assertEqual(check('"Текст \\"цитата\\"\n[дата]"'), [])
        self.assertEqual([h["match"] for h in check("«Без конца\n[дата]")], ["[дата]"])

    def test_code_cannot_end_a_quote(self):
        text = "«начало\n```\n»\n```\nданной `»` [дата]»\nДанные"
        self.assertEqual(check(text), [dict(kind="word", line=6, column=1, match="Данные")])

    def test_quoted_occurrences_do_not_trigger_threshold(self):
        self.assertEqual(check("Однако. " * 4 + "«Он сказал:\nОднако»"), [])


class CandidateRegressions(unittest.TestCase):
    def test_links_keep_real_labels_and_find_unresolved_placeholders(self):
        text = (
            "Откройте [ссылка](https://site.ru), проверьте [дата].\n"
            "См. [скриншот].\n\n[скриншот]: https://site.ru/image.png"
        )
        self.assertEqual([h["match"] for h in check(text)], ["[дата]"])

    def test_tokens_are_not_substrings_of_identifiers_or_other_domains(self):
        text = "foo_oaicite_id https://example.com.ru/help oaicite https://example.com/path"
        self.assertEqual([h["match"] for h in check(text)], ["oaicite", "https://example.com"])

    def test_quoted_code_with_nested_backticks_preserves_the_next_column(self):
        ticks = chr(96)
        line = f"Путь {ticks * 2}use {ticks}oaicite{ticks} here{ticks * 2} [дата]"
        self.assertEqual(check(line), [
            dict(kind="placeholder", line=1, column=line.index("[дата]") + 1, match="[дата]")
        ])

    def test_overlapping_phrase_does_not_inflate_connector_count(self):
        text = "Таким образом можно сделать вывод. Кроме того. Также."
        self.assertEqual([h["match"] for h in check(text)], ["Таким образом можно сделать вывод"])

    def test_meaning_and_report_are_independent(self):
        text = "Сумма выросла в среднем на 8% относительно марта.\nДанные за апрель приложены."
        self.assertEqual(check(text), [dict(kind="word", line=2, column=1, match="Данные")])
        self.assertEqual(check(text, "--text-type", "academic"), [])

    def test_interface_labels_and_variables_are_not_technical_leaks(self):
        text = "Описание\nДалее\nОтменить\n{count} заказов\nОбновите страницу."
        self.assertEqual(check(text, "--text-type", "interface", "--post"), [])
