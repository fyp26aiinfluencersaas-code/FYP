"""Turns a filled comment labelling sheet into the Label Studio export ml.comments.train reads.

    uv run python apps/api/scripts/comments_from_sheet.py data/labels/comments_sheet.csv \\
        --out data/labels/comments.json

Accepts one sheet or several (one per labeller), as long as they keep the columns that
comments_labelsheet.py wrote. Rows without a label are left out and counted. Comments labelled
by two people give Cohen's kappa (rules.md 7.4). Training uses the first labeller's answer.
"""

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from ml.comments.agreement import LABEL_FIELD, cohen_kappa
from ml.comments.dataset import LANGUAGE_FIELD
from ml.comments.labels import CommentLabel

LABELS = {label.value for label in CommentLabel}
LANGUAGES = {"english", "urdu", "roman_urdu", "mixed", "none"}


def _clean(value: str | None) -> str:
    return (value or "").strip().lower().replace(" ", "_")


def read_rows(paths: list[Path]) -> tuple[dict[str, list[dict[str, str]]], Counter[str]]:
    by_comment: dict[str, list[dict[str, str]]] = defaultdict(list)
    problems: Counter[str] = Counter()
    for path in paths:
        with path.open(newline="", encoding="utf-8-sig") as file:
            for row in csv.DictReader(file):
                label = _clean(row.get("label"))
                if not label:
                    problems["not labelled yet"] += 1
                    continue
                if label not in LABELS:
                    problems[f"unknown label '{label}'"] += 1
                    continue
                language = _clean(row.get("language"))
                if language and language not in LANGUAGES:
                    problems[f"unknown language '{language}'"] += 1
                    language = ""
                by_comment[row["comment_id"]].append({**row, "label": label, "language": language})
    return by_comment, problems


def _result(field: str, value: str) -> dict[str, Any]:
    return {"from_name": field, "to_name": "comment", "type": "choices", "value": {"choices": [value]}}


def to_tasks(by_comment: dict[str, list[dict[str, str]]]) -> list[dict[str, Any]]:
    labellers = sorted({row["labeller"] for rows in by_comment.values() for row in rows})
    number = {name: index for index, name in enumerate(labellers, start=1)}
    tasks = []
    for comment_id, rows in sorted(by_comment.items()):
        annotations = []
        for row in rows:
            result = [_result(LABEL_FIELD, row["label"])]
            if row["language"]:
                result.append(_result(LANGUAGE_FIELD, row["language"]))
            if row.get("unsure", "").strip():
                result.append(_result("confidence", "unsure"))
            annotations.append({"completed_by": number[row["labeller"]], "result": result})
        first = rows[0]
        tasks.append(
            {
                "id": comment_id,
                "data": {"text": first["text"], "reel_id": first["reel_id"]},
                "annotations": annotations,
            }
        )
    return tasks


def agreement(by_comment: dict[str, list[dict[str, str]]]) -> tuple[int, float | None]:
    pairs = [(rows[0]["label"], rows[1]["label"]) for rows in by_comment.values() if len(rows) >= 2]
    if len(pairs) < 2:
        return len(pairs), None
    try:
        return len(pairs), cohen_kappa([a for a, _ in pairs], [b for _, b in pairs])
    except ValueError:
        return len(pairs), None


def main() -> None:
    arguments = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    arguments.add_argument("sheets", type=Path, nargs="+")
    arguments.add_argument("--out", type=Path, default=Path("data/labels/comments.json"))
    args = arguments.parse_args()

    by_comment, problems = read_rows(args.sheets)
    tasks = to_tasks(by_comment)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(tasks, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"{len(tasks)} labelled comments from {len({t['data']['reel_id'] for t in tasks})} reels")
    for label, count in Counter(rows[0]["label"] for rows in by_comment.values()).most_common():
        print(f"  {label}: {count}")
    pairs, kappa = agreement(by_comment)
    print(
        f"Labelled twice: {pairs}. Cohen's kappa: {'not enough pairs' if kappa is None else round(kappa, 3)}"
    )
    for problem, count in problems.most_common():
        print(f"Skipped, {problem}: {count}")
    print(f"Wrote {args.out}")


if __name__ == "__main__":
    main()
