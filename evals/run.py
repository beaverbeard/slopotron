"""Правит тексты набора через Claude Code: обычная просьба против слопотрона.

    python3 evals/run.py --out <папка> --live <папка живых постов> --arms plain,skill [--skill <папка навыка>]

Каждый ответ — отдельный запуск в пустой папке без инструкций, плагинов и навыков пользователя.
Готовые ответы не перезаписываются, поэтому прерванный прогон продолжается той же командой.
"""
import argparse
import json
import re
import shutil
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ASK = {
    "plain": "Почисти русский текст в файле input.txt от признаков машинного письма, чтобы он читался естественно. "
             "Смысл сохрани.",
    "skill": "Прогони текст из файла input.txt через слопотрон (навык slopotron, режим Fix).",
}
TAIL = (" Это {kind}. Вопросов не задавай: ответить некому. Готовый текст целиком запиши в файл output.txt, "
        "только сам текст, без отчёта и пояснений.")


def load_cases(live):
    cases = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))
    if not live:
        return [case for case in cases if "live" not in case]
    for case in cases:
        if "live" in case:
            raw = (Path(live) / case["live"]).read_text(encoding="utf-8")
            case["text"] = re.sub(r"\A---.*?---\n", "", raw, flags=re.S).strip()
    return cases


def ask(arm):
    return ASK["plain" if arm == "plain" else "skill"]


def edit(job):
    case, arm, rep, args = job
    target = Path(args.out) / f"{case['id']}.{arm}.{rep}.json"
    if target.exists():
        return "cached"
    with tempfile.TemporaryDirectory(prefix="slop-") as tmp:
        tmp = Path(tmp)
        (tmp / "input.txt").write_text(case["text"] + "\n", encoding="utf-8")
        if arm != "plain":
            shutil.copytree(args.skill, tmp / ".claude/skills/slopotron")
        started = time.time()
        proc = subprocess.run(
            ["claude", "-p", ask(arm) + TAIL.format(kind=case["kind"]), "--model", args.model,
             "--setting-sources", "project", "--strict-mcp-config", "--no-session-persistence",
             "--tools", "Read,Write,Edit,Bash,Skill", "--allowedTools", "Read,Write,Edit,Bash,Skill",
             "--output-format", "stream-json", "--verbose"],
            cwd=tmp, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=900)
        events = [json.loads(line) for line in proc.stdout.splitlines() if line.startswith("{")]
        result = next((e for e in events if e.get("type") == "result"), {})
        used = [b["input"] for e in events if e.get("type") == "assistant"
                for b in e["message"]["content"] if b.get("type") == "tool_use"]
        output = tmp / "output.txt"
        if proc.returncode or result.get("is_error") or not output.is_file():
            raise RuntimeError(f"{target.name}: {proc.stderr[-300:]} {str(result.get('result'))[:300]}")
        record = dict(id=case["id"], group=case["group"], split=case["split"], arm=arm, rep=rep, model=args.model,
                      source=case["text"], output=output.read_text(encoding="utf-8").strip(),
                      report=result.get("result", ""), tools=used, cost=result.get("total_cost_usd"),
                      seconds=round(time.time() - started))
    target.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
    return "done"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--live", default="")
    parser.add_argument("--arms", default="plain,skill")
    parser.add_argument("--skill", default=str(ROOT / ".claude/skills/slopotron"))
    parser.add_argument("--model", default="claude-opus-5-6")
    parser.add_argument("--reps", type=int, default=2)
    parser.add_argument("--only", default="")
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args()
    Path(args.out).mkdir(parents=True, exist_ok=True)
    only = set(filter(None, args.only.split(",")))
    jobs = [(case, arm, rep, args) for rep in range(1, args.reps + 1) for case in load_cases(args.live)
            for arm in args.arms.split(",") if not only or case["id"] in only]
    failed = 0
    with ThreadPoolExecutor(args.workers) as pool:
        for future in [pool.submit(edit, job) for job in jobs]:
            try:
                future.result()
            except Exception as error:  # сбой одного запуска не теряет остальные; повтор той же командой
                failed += 1
                print("FAIL", str(error)[:400], flush=True)
    print(f"{len(jobs) - failed}/{len(jobs)} ok")
    return bool(failed)


if __name__ == "__main__":
    raise SystemExit(main())
