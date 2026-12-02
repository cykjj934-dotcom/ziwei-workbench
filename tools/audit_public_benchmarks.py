"""Compare upstream question/answer inventories without copying birth records."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def normalized(text):
    return re.sub(r"[\W_]+", "", str(text).casefold())


def signature(row):
    opt = row.get("options")
    if not row.get("question") or not isinstance(opt, list) or not opt:
        return None
    values = [normalized(o.get("text", "") if isinstance(o, dict) else o) for o in opt]
    return normalized(row["question"]), tuple(sorted(values))


def audit(fate, ming, bazi):
    inventories = {
        "fate-bench": [json.loads(line) for line in fate.read_text().splitlines() if line.strip()],
        "MingLi-Bench": json.loads((ming / "data/data.json").read_text())["questions"],
        "BaziQA": [q for p in sorted((bazi / "data").glob("*.json")) if p.name.startswith(("hkjfma_", "contest8_"))
                   for row in json.loads(p.read_text()) if isinstance(row, dict) for q in row.get("questions", [])],
    }
    keyed = {}
    for name, rows in inventories.items():
        labels = defaultdict(set)
        for row in rows:
            key = signature(row)
            if key:
                answer = row.get("answer")
                accepted = row.get("accepted_answers") or ([answer] if answer else [])
                options = row["options"]
                for letter in accepted:
                    letter = str(letter).strip().upper()
                    for i, option in enumerate(options):
                        label = str(option.get("letter", "")).upper() if isinstance(option, dict) else chr(65+i)
                        if letter == label:
                            labels[key].add(normalized(option.get("text", "") if isinstance(option, dict) else option))
                labels[key]  # Preserve represented rows without a directly comparable answer.
        keyed[name] = labels
    comparisons = []
    for name in ("MingLi-Bench", "BaziQA"):
        common = keyed[name].keys() & keyed["fate-bench"].keys()
        stats = Counter()
        for key in common:
            a, b = keyed[name][key], keyed["fate-bench"][key]
            if not a or not b:
                stats["unscored"] += 1
            elif a & b:
                stats["labels_share_answer_text"] += 1
            else:
                stats["answer_text_conflict"] += 1
        comparisons.append({"sources": ["fate-bench", name], "exact_signatures_in_common": len(common), **stats})
    return {"sources": {name: {"questions": len(rows), "normalized_questions_with_options": len(keyed[name])}
                        for name, rows in inventories.items()}, "comparisons": comparisons,
            "policy": "题面及选项文字去标点后匹配；未命中及简繁差异留待人工，不自动计为独立命例或公式。无出生字段或题目原文进入本审计结果。"}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--mingli", type=Path, required=True)
    p.add_argument("--baziqa", type=Path, required=True)
    p.add_argument("--fate", type=Path, default=ROOT / "ziwei_e/data/benchmark/cases.jsonl")
    args = p.parse_args()
    report = audit(args.fate, args.mingli, args.baziqa)
    report["revisions"] = {name: subprocess.check_output(["git", "-C", str(p), "rev-parse", "HEAD"], text=True).strip()
                           for name, p in (("MingLi-Bench", args.mingli), ("BaziQA", args.baziqa))}
    report["local_fate_sha256"] = sha256(args.fate.read_bytes()).hexdigest()
    destination = ROOT / "ziwei_e/data/benchmark/source-audit.json"
    destination.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
