"""Find candidates offline. Never rewrite or classify a document."""
import argparse
import json
import re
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
        r"contentReference|oaicite|oai_citation|attributableIndex|(?:cite)?turn\d+search\d+"
        r"|\[(?:cite|citation):\s*\d+\]|\[span_\d+\]\(start_span\)|grok_(?:card|render_citation_card_json)"
        r"|【\d+†source】|[【】†]|attached_file|ppl-ai-file-upload|\]\(sandbox:/mnt/data/"
        r"|vertexaisearch\.cloud\.google\.com/grounding-api-redirect|(?<!\S)\+1(?!\S)"
    ),
    "tracking": r"utm_source=(?:openai|chatgpt\.com)(?![\w.-])",
    "wrapper": r"</?think>|:::writing\{variant=|<\|(?:im_)?end\|>|\[MASK\]",
    "placeholder": r"\[(?:конкретные примеры|скриншот|ссылка|ваше имя|дата|источник:[^]\n]+)\]|https://example\.com\b",
    "entity": r"&(?:mdash|ndash|nbsp|thinsp|laquo|raquo|ldquo|rdquo);",
    "word": WORD_FORMS,
    "phrase": phrases(
        "важно отметить|следует учитывать|стоит подчеркнуть|в современном мире|не секрет, что|"
        "всем известно|подводя итог|таким образом можно сделать вывод|в заключение|"
        "давайте разберёмся|давайте разберемся|представьте себе|данные говорят|практика показывает|"
        "рынок диктует|как я уже упоминал выше|как отмечалось ранее|на момент моего обучения"
    ),
    "however": phrases("однако"),
    "connector": phrases(
        "также|кроме того|помимо этого|при этом|в свою очередь|более того|вместе с тем|таким образом|тем не менее"
    ),
    "post": r"^\s*(?:[-*•]\s+|#{2,}\s+|---\s*$)|\*\*[^*\n]+:\*\*",
}
PATTERNS = {key: re.compile(rule, re.I) for key, rule in RULES.items()}
INLINE_CODE = re.compile(r'(?<!`)`+[^`\n]+`+')
QUOTE_END = {'«': '»', '‘': '’', '„': '“', '“': '”', '"': '"'}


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
        yield number, INLINE_CODE.sub(lambda m: "\0" * len(m[0]), line)


def scan(text, text_type="general", post=False):
    hits = []
    lines = list(prose_lines(text))
    masked = mask_quotes("\n".join(line for _, line in lines))
    for (number, _), visible in zip(lines, masked.split("\n")):
        for kind, pattern in PATTERNS.items():
            if (kind == "word" and text_type in ("news", "academic", "legal")) or (kind == "post" and (not post or text_type == "interface")):
                continue
            for m in pattern.finditer(visible):
                if "\0" not in m[0]:
                    hits.append(dict(kind=kind, line=number, column=m.start() + 1, match=m[0]))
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
