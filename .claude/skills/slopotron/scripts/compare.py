"""Compare a source with its edit offline: which facts, conditions and hedges went missing or appeared.

    python3 -B compare.py source.txt edited.txt

Hints for review, not a verdict: meaning can change with an empty report.
"""
import argparse
import json
import re
from pathlib import Path

NUMBER = re.compile(
    r"(?<![\w.,])[-−]?\d+(?:[ \u00a0\u202f]\d{3})*(?:[.,:/–-]\d+)*"
    r"(?:[ \u00a0\u202f]*(%|₽|процентн\w+ пункт\w*|процент\w*|руб\w*|тыс\w*|млн|миллион\w*|млрд|миллиард\w*"
    r"|минут\w*|мин\b|час\w*|дн\w+|день|недел\w*|месяц\w*|лет\b|год\w*|мс\b|сек\w*))?", re.I)
UNITS = (("процентн", "п.п."), ("процент", "%"), ("₽", "руб"), ("миллион", "млн"), ("миллиард", "млрд"),
         ("день", "дн"), ("лет", "год"))
MONTH = re.compile(r"\b(январ|феврал|март|апрел|ма[йяюе]\b|июн|июл|август|сентябр|октябр|ноябр|декабр)", re.I)
# Common destinations, including a balanced parenthesized segment in a Markdown URL.
URL_TAIL = r"(?:[^\s()<>\]»]|\([^\s()<>\]»]*\))*"
LINK = re.compile(
    rf"https?://{URL_TAIL}|[\w.+-]+@[\w-]+(?:\.[\w-]+)+"
    rf"|\b[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:ru|com|org|net|io|ai)\b(?:[/?#]{URL_TAIL})?", re.I
)
QUOTE = re.compile(r"«([^«»\n]+)»|“([^“”\n]+)”|\"([^\"\n]+)\"")
WORD = re.compile(r"[A-Za-zА-Яа-яЁё][\w-]*")
SENTENCE_START = re.compile(r"(?:^|[.!?…:]\s+|\n)[^\w\n]*")
# One label per meaning, so that a paraphrase inside the class is not reported.
SIGNALS = {
    "отрицание": r"не|нет|ни|без|нельзя|невозможно",
    "условие": r"если|при условии|в случае|иначе",
    "возможность": r"может|могут|мог(?:ла|ло|ли)?|возможно|вероятно|похоже|видимо|кажется|вроде(?: бы)?|скорее всего|наверное|предположительно",
    "неполнота": r"пока|ещё|еще|предварительн\w+|частично|часть|отчасти",
    "план": r"план\w*|собира(?:емся|ются|юсь)|намерен\w*|рассчитыва\w+|ожида\w+",
    "точность": r"примерно|приблизительно|около|почти|в среднем|порядка|до|от|более|менее|свыше|не менее|не более",
    "частота": r"обычно|часто|зачастую|иногда|как правило|в основном|редко",
    "ограничение": r"только|лишь|исключительно|кроме",
    "источник": r"по (?:словам|данным|оценк\w+|мнению)|считают|считает|сообщил\w*",
    "обобщение": r"все|всех|всем|всегда|никогда|никто|кажд\w+|люб(?:ой|ая|ое|ые|ого|ую|ых)|гарантир\w+|единственн\w+|впервые|точно",
    "причина": r"поэтому|потому что|так как|из-за|благодаря|вызван\w*|объясня\w+|привел\w* к|привёл к|следовательно",
    "граница срока": r"включительно",
    "состав суммы: входит": r"включен[аоы]? в (?:стоимость|цену|сумму)|включён[аоы]? в (?:стоимость|цену|сумму)|вход(?:ит|ят) в (?:стоимость|цену|сумму)",
    "состав суммы: отдельно": r"оплачива(?:ется|ются|йте) отдельно|(?:оплата|сч[её]т) отдельно|не вход(?:ит|ят) в (?:стоимость|цену|сумму)",
}
SIGNALS = {label: re.compile(rf"(?<!\w)(?:{rule})(?!\w)", re.I) for label, rule in SIGNALS.items()}
COUNT_CHANGES = {
    "отрицание", "возможность", "условие", "ограничение", "причина", "план",
    "граница срока", "состав суммы: входит", "состав суммы: отдельно",
}


def number(match):
    value = re.sub(r"[ \u00a0\u202f]", "", match[0][:match.start(1) - match.start()] if match[1] else match[0])
    unit = (match[1] or "").lower()
    unit = next((short for long, short in UNITS if unit.startswith(long)), unit[:3])
    return f"{value.replace('−', '-').replace('–', '-').replace(',', '.')} {unit}".strip()


def link_key(value):
    """Fold host casing only. Address paths, queries and fragments can be case-sensitive."""
    value = value.rstrip(".,;")
    if "@" in value and "://" not in value and "/" not in value:
        mailbox, _, host = value.rpartition("@")
        return f"{mailbox}@{host.lower()}"
    value = re.sub(r"^https?://", "", value, flags=re.I)
    host = re.match(r"[^/?#]*", value)[0]
    suffix = value[len(host):]
    return re.sub(r"^www\.", "", host.lower()) + ("" if suffix == "/" else suffix)


def facts(text):
    """{(kind, value): [offsets]}"""
    found = {}

    def add(kind, value, start):
        found.setdefault((kind, value), []).append(start)

    for m in LINK.finditer(text):
        add("ссылка", link_key(m[0]), m.start())
    body = LINK.sub(lambda m: " " * len(m[0]), text)
    for m in NUMBER.finditer(body):
        add("число", number(m), m.start())
    for m in MONTH.finditer(body):
        add("месяц", m[1].lower()[:3].replace("мая", "май").replace("мае", "май").replace("маю", "май"), m.start())
    for m in QUOTE.finditer(text):
        quote = " ".join(next(filter(None, m.groups())).split())
        if quote:
            add("цитата", quote, m.start())
    starts = {m.end() for m in SENTENCE_START.finditer(body)}
    for m in WORD.finditer(body):
        if m[0][0].isupper() and (m[0].isascii() or m.start() not in starts):
            # A stem instead of a dictionary: Левченко, Ремизова and Ремизов compare equal.
            word = m[0].lower().replace("ё", "е")
            add("имя", word if m[0].isascii() else word[:max(3, len(word) - 2)], m.start())
    for label, rule in SIGNALS.items():
        for m in rule.finditer(body):
            add(label, "", m.start())
    return found


def sentence(text, offset):
    start = max((m.end() for m in re.finditer(r"[.!?…]\s+|\n+", text[:offset])), default=0)
    end = re.search(r"[.!?…](?=\s|$)|\n", text[offset:])
    return text[start:offset + end.end() if end else len(text)].strip()


def number_context(text):
    """{number: stems of its clause} for numbers that occur once in the text."""
    found = {}
    for clause in re.split(r",(?!\d)|;|\n|[.!?…](?=\s|$)|\s(?:и|а|но)\s", text):
        stems = {w.lower().replace("ё", "е")[:5] for w in WORD.findall(NUMBER.sub(" ", clause)) if len(w) > 3}
        for m in NUMBER.finditer(clause):
            found.setdefault(number(m), []).append(stems)
    return {value: stems[0] for value, stems in found.items() if len(stems) == 1}


def swapped(before, after):
    """Pairs of numbers that traded places: each now stands among the other's words."""
    old, new = number_context(before), number_context(after)
    both = [v for v in old if v in new]

    def moved(x, y):
        own, foreign = old[x] - old[y], old[y] - old[x]
        return own and not own & new[x] and foreign & new[x]

    return [(x, y) for i, x in enumerate(both) for y in both[i + 1:] if moved(x, y) and moved(y, x)]


def detached_condition(before, after):
    """Report a literal instruction split off from its condition. This is a narrow hint."""
    def sentences(text):
        return [s.strip() for s in re.split(r"(?<=[.!?…])\s+|\n+", text) if s.strip()]

    def words(text):
        return tuple(w.casefold().replace("ё", "е") for w in WORD.findall(text))

    old = sentences(before)
    old_standalone = {words(s) for s in old}
    tails = {}
    for value in old:
        if not SIGNALS["условие"].search(value):
            continue
        parts = re.split(r",\s*(?:а|и)\s+|;\s*", value, flags=re.I)
        if len(parts) < 2 or not SIGNALS["условие"].search(parts[0]):
            continue
        tail = words(parts[-1])
        if len(tail) >= 3 and tail not in old_standalone:
            tails[tail] = value

    for value in sentences(after):
        tail = words(value)
        if tail in tails:
            yield {"change": "действие отделено", "kind": "условие", "value": value,
                   "count": 1, "where": [tails[tail], value]}


def compare(before, after):
    old, new = facts(before), facts(after)
    words = {side: {w.lower().replace("ё", "е") for w in WORD.findall(text)}
             for side, text in (("old", before), ("new", after))}
    rows = []
    for change, one, other, text, rest in (("пропало", old, new, before, words["new"]),
                                           ("появилось", new, old, after, words["old"])):
        for (kind, value), offsets in one.items():
            extra = len(offsets) - len(other.get((kind, value), []))
            if kind in SIGNALS:
                # Count high-risk signals, even if a different occurrence survives.
                if extra <= 0 or (kind not in COUNT_CHANGES and other.get((kind, value))):
                    continue
            elif other.get((kind, value)):
                continue
            elif kind == "имя" and any(w.startswith(value) for w in rest):
                continue
            quotes = list(dict.fromkeys(sentence(text, offset) for offset in offsets))
            rows.append({"change": change, "kind": kind, "value": value, "count": max(extra, 1), "where": quotes[:3]})
    for x, y in swapped(before, after):
        rows.append({"change": "поменялись местами", "kind": "число", "value": f"{x} · {y}", "count": 1, "where": []})
    rows.extend(detached_condition(before, after))
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", type=Path)
    parser.add_argument("edited", type=Path)
    args = parser.parse_args()
    rows = compare(args.source.read_text(encoding="utf-8"), args.edited.read_text(encoding="utf-8"))
    print(json.dumps(rows, ensure_ascii=False, indent=1))
