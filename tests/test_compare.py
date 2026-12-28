"""What the before/after comparison must notice and what it must leave alone."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / ".claude/skills/slopotron/scripts/compare.py"


def compare(before, after):
    with tempfile.TemporaryDirectory() as folder:
        paths = [Path(folder, name) for name in ("source.txt", "edited.txt")]
        for path, text in zip(paths, (before, after)):
            path.write_text(text, encoding="utf-8")
        rows = json.loads(subprocess.check_output([sys.executable, "-B", str(SCRIPT), *map(str, paths)], encoding="utf-8"))
    return {(row["change"], row["kind"]) for row in rows}


class Compare(unittest.TestCase):
    def test_reports_changed_meaning(self):
        examples = [
            ("Срок 5 дней.", "Срок 7 дней.", ("пропало", "число")),
            ("Скидка 5%.", "Скидка 5 рублей.", ("появилось", "число")),
            ("Встреча 3 мая.", "Встреча 3 июня.", ("пропало", "месяц")),
            ("Вопросы собирает Марина Левченко.", "Вопросы собирает менеджер.", ("пропало", "имя")),
            ("Пишите на a@site.ru.", "Пишите нам.", ("пропало", "ссылка")),
            ("Он сказал: «мы закроем этот проект».", "Он сказал: «мы закроем проект».", ("пропало", "цитата")),
            ("Возврат не делаем.", "Возврат делаем.", ("пропало", "отрицание")),
            ("Работы могут завершиться в срок.", "Работы завершатся в срок.", ("пропало", "возможность")),
            ("Доставка может занять день. Возврат может занять день.", "Доставка может занять день. Возврат займёт день.",
             ("пропало", "возможность")),
            ("Если отчёт готов, пришлите.", "Пришлите отчёт.", ("пропало", "условие")),
            ("Планируем запуск.", "Запускаем.", ("пропало", "план")),
            ("Продажи выросли. Открыли магазин.", "Продажи выросли, поэтому открыли магазин.", ("появилось", "причина")),
            ("Клиенты довольны.", "Все клиенты довольны.", ("появилось", "обобщение")),
            ("Анна получила 30 рублей, Борис 50 рублей.", "Анна получила 50 рублей, Борис 30 рублей.",
             ("поменялись местами", "число")),
        ]
        for before, after, expected in examples:
            with self.subTest(after=after):
                self.assertIn(expected, compare(before, after))

    def test_preserves_destination_and_scope(self):
        examples = [
            ("[Документ](https://site.ru/Offer?key=AbC).", "[Документ](https://site.ru/offer?key=abc).", "ссылка"),
            ("[Документ](https://site.ru/v(1)).", "[Документ](https://site.ru/v(2)).", "ссылка"),
            ("[Документ](https://site.ru/v/).", "[Документ](https://site.ru/v).", "ссылка"),
            ("Доступ открыт, если есть код. Возврат возможен, если есть чек.",
             "Доступ открыт. Возврат возможен, если есть чек.", "условие"),
            ("Он ответил: «Нет!»", "Он ответил: «Да!»", "цитата"),
        ]
        for before, after, kind in examples:
            with self.subTest(after=after):
                self.assertIn(("пропало", kind), compare(before, after))

    def test_split_instruction_must_keep_condition(self):
        before = "Если договор продлён, сохраняйте карточку, а номер отправьте в офис."
        after = "Если договор продлён, сохраняйте карточку. Номер отправьте в офис."
        self.assertIn(("действие отделено", "условие"), compare(before, after))
        safe = "Если договор продлён, номер отправьте в офис и сохраняйте карточку."
        self.assertEqual(compare(before, safe), set())

    def test_deadline_and_itemized_amount_hints(self):
        examples = [
            ("Заявки принимаем до среды включительно.", "Заявки принимаем до среды.", "граница срока"),
            ("Ремонт стоит 48 000 ₽. Выезд оплачивается отдельно.",
             "Ремонт стоит 48 000 ₽. Выезд входит в цену.", "состав суммы: отдельно"),
            ("Обучение оплачивается отдельно. Доставка оплачивается отдельно.",
             "Обучение и доставка входят в стоимость.", "состав суммы: входит"),
        ]
        for before, after, signal in examples:
            with self.subTest(signal=signal):
                self.assertIn(signal, {kind for _, kind in compare(before, after)})

    def test_leaves_faithful_edits_alone(self):
        examples = [
            ("Анна получила 30 рублей, Борис 50 рублей.", "Борис получил 50 рублей, Анна 30 рублей."),
            ("В рамках работ осуществляется ремонт.", "Идёт ремонт."),
            ("Стоимость 7 900 рублей.", "Стоит 7900 руб."),
            ("Это может помочь. Вероятно, да.", "Возможно, поможет. Похоже, да."),
            ("Встреча с Мариной Левченко.", "Марина Левченко будет на встрече."),
            ("Подробнее: https://www.site.ru/a.", "Подробнее: site.ru/a"),
        ]
        for before, after in examples:
            with self.subTest(after=after):
                self.assertEqual(compare(before, after), set())


if __name__ == "__main__":
    unittest.main()
