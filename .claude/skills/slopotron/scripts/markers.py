"""Find candidates offline. Never rewrite or classify a document."""
import argparse
import json
import re
import statistics
import sys
from collections import Counter


def phrases(items):
    choices = "|".join(re.escape(s).replace(r"\ ", r"\s+") for s in items.split("|"))
    return rf"(?<!\w)(?:{choices})(?!\w)"


# Common inflections of the checklist vocabulary, not arbitrary stem prefixes.
# "Данные говорят" is already one phrase candidate.
HARD_END = r"(?:ый|ой|ая|ое|ые|ого|ому|ым|ом|ую|ою|ых|ыми)"
ACTIVE_END = r"(?:ий|ая|ее|ие|его|ему|им|ем|ую|ей|ею|их|ими)"
WORD_FORMS = (
    r"(?<!\w)(?!данные\s+говорят\b)(?:"
    r"(?:данн|указанн|вышеупомянут|значительн|существенн|фундаментальн|беспрецедентн|"
    r"уникальн|инновационн|революционн|бесшовн|ключев|передов)"
    rf"{HARD_END}"
    r"|явля(?:ться|юсь|ешься|ется|емся|етесь|ются|лся|лась|лось|лись|ясь|йтесь|йся)"
    r"|(?:осуществля|обеспечива|позволя)(?:ть|ю|ешь|ет|ем|ете|ют|л[аои]?|й(?:те)?|я)"
    r"|(?:способств|демонстрир|свидетельств)(?:овать|овал[аои]?|ую|уешь|ует|уем|уете|уют|уй(?:те)?|уя)"
    rf"|явля(?:ющ|вш){ACTIVE_END}ся"
    rf"|(?:осуществля|обеспечива|позволя)(?:ющ|вш){ACTIVE_END}"
    rf"|(?:способств|демонстрир|свидетельств)(?:ующ|овавш){ACTIVE_END}"
    rf"|(?:осуществляем|обеспечиваем|позволяем|демонстрируем){HARD_END}"
    r"|ландшафт(?:а|у|ом|е|ы|ов|ам|ами|ах)?"
    r"|левередж(?:а|у|ем|е|и|ей|ам|ами|ах)?"
    r"|экосистем(?:а|ы|е|у|ой|ою|ам|ами|ах)?"
    r"|синерги(?:я|и|ю|ей|ею|й|ям|ями|ях)"
    r")(?!\w)"
)


RULES = {
    "unicode": r"[\u202f\ue200-\ue202]",
    "nbsp": r"\u00a0",
    "citation": (
        r"(?<!\w)(?:contentReference|oaicite|oai_citation|attributableIndex|"
        r"(?:cite)?turn\d+search\d+|grok_(?:card|render_citation_card_json)|attached_file|ppl-ai-file-upload)(?!\w)"
        r"|\[(?:cite|citation):\s*\d+\]|\[span_\d+\]\(start_span\)"
        r"|【\d+†source】|[【】†]|\]\(sandbox:/mnt/data/"
        r"|vertexaisearch\.cloud\.google\.com/grounding-api-redirect|(?<!\S)\+1(?!\S)"
    ),
    "tracking": r"utm_source=(?:openai|chatgpt\.com)(?![\w.-])",
    "wrapper": r"</?think>|:::writing\{variant=|<\|(?:im_)?end\|>|\[MASK\]",
    "placeholder": (
        r"\[(?:конкретные примеры|скриншот|ссылка|источник:[^]\n]+"
        r"|(?:ваш[аеи]?\s+|нов(?:ая|ый|ое)\s+)?(?:имя|фамилия|должность|компания|название|дата|время|адрес|телефон|город"
        r"|сумма|часы\s+работы|контакт\w*)(?:[\s/][^]\n]{0,40})?)\]"
        r"|https://example\.com(?=$|[\s/?#),;!>]|[.:](?![\w.-]))"
    ),
    "entity": r"&(?:mdash|ndash|nbsp|thinsp|laquo|raquo|ldquo|rdquo);",
    "word": WORD_FORMS,
    "phrase": phrases(
        "важно отметить|следует учитывать|стоит подчеркнуть|в современном мире|не секрет, что|"
        "всем известно|подводя итог|таким образом можно сделать вывод|в заключение|"
        "давайте разберёмся|давайте разберемся|представьте себе|данные говорят|практика показывает|"
        "рынок диктует|как я уже упоминал выше|как отмечалось ранее|на момент моего обучения"
    ),
    # Checklist sections "Почерк модели" and "Это не просто X, это Y".
    "modern": (
        r"(?<!\w)(?:"
        r"дела(?:ет|ют)\s+(?:его|её|ее|их)(?=\s+\w)|(?:заставляет|стоит)\s+задуматься"
        r"|стал[аои]?\s+(?:символом|настоящ\w+\s+(?:открыти|прорыв)\w+)"
        r"|(?:важн|смел|решающ)\w+\s+шаг(?:ом|и|а)?|для\s+тех,\s+кто"
        r"|вдохновля(?:ет|ют|ющ\w+)|незабываем\w+|гармони(?:я|и|ю|ей)|оставля(?:ет|ют)\s+(?:впечатление|след)"
        r"|напомина(?:ет|ют)\s+о|мо(?:жет|гут)\s+привести\s+к|невероятно"
        r"|игра(?:ет|ют)\s+(?:важн|ключев|значим|огромн)\w+\s+роль|нов(?:ые|ых)\s+горизонт\w+"
        r"|(?:на|выйти\s+на)\s+новый\s+уровень|стоит\s+отметить"
        r"|(?:это\s+)?не\s+просто\s+[^.!?,;—\n]{2,60}(?:,\s*(?:а|но(?:\s+и)?|это)|\s+[—–-]\s+это)"
        r")(?!\w)|(?:^|(?<=[.!?…]\s))Это\s+(?:позволяет|помогает|даёт|дает)(?!\w)"
    ),
    # Remains of a chat reply around the text.
    "chat": (
        r"(?:^|(?<=[.!?…]\s))(?:"
        r"(?:конечно|разумеется|отлично)!\s+(?:вот|давай)|вот\s+(?:вариант|пример|текст|готов\w+)[^.\n]{0,60}:"
        r"|вариант[ \t]+\d+(?=[ \t]*[:.\-—]?[ \t]*$|[ \t]*:)|возможные\s+дополнения"
        r"|хотите,\s+(?:чтобы\s+)?я|если\s+(?:нужно|хотите|хочешь),?\s+(?:я\s+)?(?:могу|сделаю|подготовлю)"
        r"|могу\s+(?:сделать|подготовить|предложить|написать|адаптировать)|(?:скажи|скажите|дайте\s+знать),\s+(?:как|если)"
        r"|надеюсь,\s+это\s+(?:поможет|полезно)|этот\s+(?:ответ|текст|вариант)\s+(?:показывает|подойд[её]т)"
        r")(?!\w)"
    ),
    "however": phrases("однако"),
    "connector": phrases(
        "также|кроме того|помимо этого|при этом|в свою очередь|более того|вместе с тем|таким образом|тем не менее"
    ),
    "post": r"^\s*(?:[-*•]\s+|#{2,}\s+|---\s*$)|\*\*[^*\n]+:\*\*",
}
PATTERNS = {key: re.compile(rule, re.I) for key, rule in RULES.items()}
BACKTICKS = re.compile(r'`+')
INLINE_LINK_LABEL = re.compile(r"\[([^]\n]+)\](?=\([^\n)]*\))")
LINK_DEFINITION = re.compile(r"^[ ]{0,3}\[([^]\n]+)\]:[ \t]*\S", re.M)
RHYTHM_SENTENCES = 5  # the checklist minimum; below it the deviation means nothing
QUOTE_END = {'«': '»', '‘': '’', '„': '“', '“': '”', '"': '"'}


def mask_inline_code(line):
    """Pair complete backtick runs of the same length."""
    runs = list(BACKTICKS.finditer(line))
    closing_runs = {}
    next_run = {}
    for index in reversed(range(len(runs))):
        length = len(runs[index][0])
        closing_runs[index] = next_run.get(length)
        next_run[length] = index
    output = []
    start = index = 0
    while index < len(runs):
        closing = closing_runs[index]
        if closing is None:
            index += 1
            continue
        left, right = runs[index].start(), runs[closing].end()
        output.extend((line[start:left], "\0" * (right - left)))
        start, index = right, closing + 1
    return "".join(output) + line[start:]


def mask_quotes(text):
    # Record only completed spans. A stray opening quote must not hide the
    # rest of the document. Skip inner spans when masking the outer one.
    stack = []
    spans = {}
    escaped = False
    for i, char in enumerate(text):
        if escaped:
            escaped = False
        elif char == '\\':
            escaped = True
        elif stack and char == stack[-1][1]:
            start, _ = stack.pop()
            spans[start] = i
        elif char in QUOTE_END:
            stack.append((i, QUOTE_END[char]))
    end = -1
    output = []
    for i, char in enumerate(text):
        if i > end:
            end = spans.get(i, -1)
        output.append('\0' if i <= end and char != '\n' else char)
    return ''.join(output)


def prose_lines(text):
    fence = None
    for number, line in enumerate(text.splitlines(), 1):
        if fence:
            if not line.strip().rstrip(fence[0]) and len(line.strip()) >= len(fence):
                fence = None
            continue
        match = re.match(r"^\s*(`{3,}|~{3,})", line)
        if match:
            fence = match[1]
            continue
        if line.lstrip().startswith(">"):
            continue
        yield number, mask_inline_code(line)


def rhythm(lines):
    """Standard deviation of sentence length, in words, when the checklist calls it a signal."""
    lengths = []
    first = None
    for number, line in lines:
        # Headings, list items and labels have their own length.
        if re.match(r"\s*(?:#|[-*•]\s|\d+[.)]|\*\*|\[|\|)", line):
            continue
        sizes = [len(re.findall(r"[\w-]+", s)) for s in re.split(r"(?<=[.!?…])\s+", line)]
        lengths.extend(size for size in sizes if size)
        first = first or (number if lengths else None)
    if len(lengths) < RHYTHM_SENTENCES or statistics.pstdev(lengths) >= 5:
        return []
    spread = statistics.pstdev(lengths)
    return [dict(kind="rhythm", line=first, column=1, match=f"{'<3' if spread < 3 else '<5'}: {spread:.1f}")]


def scan(text, text_type="general", post=False):
    hits = []
    lines = list(prose_lines(text))
    masked = mask_quotes("\n".join(line for _, line in lines))
    reference_labels = {m[1].casefold() for m in LINK_DEFINITION.finditer(masked)}
    visible_lines = [(number, visible) for (number, _), visible in zip(lines, masked.split("\n"))]
    for number, visible in visible_lines:
        link_starts = {m.start() for m in INLINE_LINK_LABEL.finditer(visible)}
        phrase_spans = [m.span() for m in PATTERNS["phrase"].finditer(visible)]
        for kind, pattern in PATTERNS.items():
            if (kind == "word" and text_type in ("news", "academic", "legal")) or (kind == "post" and (not post or text_type == "interface")):
                continue
            for m in pattern.finditer(visible):
                if "\0" in m[0]:
                    continue
                if kind == "placeholder" and m[0].startswith("[") and (
                    m.start() in link_starts or m[0][1:-1].casefold() in reference_labels
                ):
                    continue
                if kind in ("word", "connector", "however") and any(
                    m.start() < end and start < m.end() for start, end in phrase_spans
                ):
                    continue
                hits.append(dict(kind=kind, line=number, column=m.start() + 1, match=m[0]))
    if text_type != "interface":
        hits.extend(rhythm(visible_lines))
    counts = Counter(h["kind"] for h in hits)
    minimum = {"however": 5, "connector": 3}
    return sorted(
        (h for h in hits if counts[h["kind"]] >= minimum.get(h["kind"], 1)),
        key=lambda h: (h["line"], h["column"]),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--post", action="store_true")
    parser.add_argument("--text-type", choices=["general", "news", "academic", "legal", "interface"], default="general")
    args = parser.parse_args()
    print(json.dumps(scan(sys.stdin.read(), args.text_type, args.post), ensure_ascii=False))
