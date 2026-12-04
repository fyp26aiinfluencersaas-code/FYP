"""Turns an Apify Instagram scraper CSV into a comment labelling sheet.

    uv run python apps/api/scripts/comments_labelsheet.py data/raw/apify_*.csv \\
        --out data/labels/sheet.csv --labellers A,B,C,D --overlap 100

One row per comment to label, from every post: no commenter usernames or ids, exact duplicates within a reel
dropped, emoji-only comments capped (docs/label-guideline.md, the data brief). Comments are
assigned to labellers by reel, so a reel's comments stay together. The first `--overlap`
comments are also given to a second labeller, for Cohen's kappa (rules.md 7.4).

Open the sheet in Google Sheets or LibreOffice, fill `label` and `language`, and keep the
file in data/ only. Then run comments_from_sheet.py.
"""

import argparse
import csv
import hashlib
import json
import re
from collections.abc import Iterator
from pathlib import Path

LABELS = "question|request|praise|objection|complaint|spam"
LANGUAGES = "english|urdu|roman_urdu|mixed|none"
COMMENT_TEXT = re.compile(r"latestComments/(\d+)/text")
URDU_SCRIPT = re.compile(r"[؀-ۿ]")
WORD = re.compile(r"\w")
MENTION = re.compile(r"@[A-Za-z0-9_.]+")
PROFILE = re.compile(r"instagram\.com/([^/?#]+)")
EMOJI_ONLY_SHARE = 0.10
COLUMNS = ["comment_id", "reel_id", "labeller", "text", "label", "language", "unsure"]


def _stable(value: str) -> int:
    return int(hashlib.sha256(value.encode()).hexdigest()[:8], 16)


def _language_guess(text: str) -> str:
    """A head start for the labeller, who checks it. Only the obvious cases."""
    if not WORD.search(text):
        return "none"
    if URDU_SCRIPT.search(text):
        return "urdu"
    return ""


def _own(owner: str | None, input_url: str | None) -> bool:
    """Posted by the scraped (consenting) creator, not a collab owned by another account."""
    match = PROFILE.search(input_url or "")
    return not match or (owner or "").lower() == match.group(1).lower()


def _raw_comments(path: Path) -> Iterator[tuple[str, str]]:
    """(reel shortCode, comment text) from a CSV (flattened columns) or JSON (nested) export."""
    if path.suffix == ".json":
        for post in json.loads(path.read_text(encoding="utf-8-sig")):
            if "shortCode" not in post or not _own(post.get("ownerUsername"), post.get("inputUrl")):
                continue
            for comment in post.get("latestComments") or []:
                yield post["shortCode"], comment.get("text") or ""
        return
    with path.open(newline="", encoding="utf-8-sig") as file:
        for row in csv.DictReader(file):
            if not _own(row.get("ownerUsername"), row.get("inputUrl")):
                continue
            for column, value in row.items():
                if COMMENT_TEXT.fullmatch(column or ""):
                    yield row["shortCode"], value or ""


def read_comments(paths: list[Path]) -> list[dict[str, str]]:
    """Every post type: labels depend on the comment text only (label guideline)."""
    comments: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for path in paths:
        for reel, raw in _raw_comments(path):
            # Tags name a commenter's friend. The guideline labels them by the words around them.
            text = MENTION.sub("@user", " ".join(raw.split()))
            if not text or (reel, text.casefold()) in seen:
                continue
            seen.add((reel, text.casefold()))
            comments.append({"reel_id": reel, "text": text})
    return comments


def sample(comments: list[dict[str, str]], limit: int) -> list[dict[str, str]]:
    """Round-robin over reels, so a few busy reels can't fill the sheet."""
    by_reel: dict[str, list[dict[str, str]]] = {}
    for comment in sorted(comments, key=lambda c: _stable(c["reel_id"] + c["text"])):
        by_reel.setdefault(comment["reel_id"], []).append(comment)
    picked: list[dict[str, str]] = []
    queues = [by_reel[reel] for reel in sorted(by_reel, key=_stable)]
    while len(picked) < limit and any(queues):
        for queue in queues:
            if queue and len(picked) < limit:
                picked.append(queue.pop(0))
    return picked


def cap_emoji_only(comments: list[dict[str, str]]) -> list[dict[str, str]]:
    words = [c for c in comments if WORD.search(c["text"])]
    emoji = sorted((c for c in comments if not WORD.search(c["text"])), key=lambda c: _stable(c["text"]))
    keep = int(len(words) * EMOJI_ONLY_SHARE / (1 - EMOJI_ONLY_SHARE))
    return words + emoji[:keep]


def build_sheet(comments: list[dict[str, str]], labellers: list[str], overlap: int) -> list[dict[str, str]]:
    comments = sorted(comments, key=lambda c: (_stable(c["reel_id"]), c["text"]))
    reels = sorted({c["reel_id"] for c in comments}, key=_stable)
    owner = {reel: labellers[index % len(labellers)] for index, reel in enumerate(reels)}
    rows: list[dict[str, str]] = []
    for index, comment in enumerate(comments, start=1):
        base = {
            "comment_id": f"c{index:05d}",
            "reel_id": comment["reel_id"],
            "text": comment["text"],
            "label": "",
            "language": _language_guess(comment["text"]),
            "unsure": "",
        }
        first = owner[comment["reel_id"]]
        rows.append({**base, "labeller": first})
        if index <= overlap and len(labellers) > 1:
            second = labellers[(labellers.index(first) + 1) % len(labellers)]
            rows.append({**base, "labeller": second})
    return sorted(rows, key=lambda r: (r["labeller"], r["reel_id"], r["comment_id"]))


def main() -> None:
    arguments = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    arguments.add_argument("scrapes", type=Path, nargs="+", help="Apify exports, CSV or JSON")
    arguments.add_argument("--out", type=Path, default=Path("data/labels/sheet.csv"))
    arguments.add_argument("--labellers", default="A,B,C,D", help="comma-separated names or initials")
    arguments.add_argument("--overlap", type=int, default=100, help="comments labelled twice, for kappa")
    arguments.add_argument("--limit", type=int, default=0, help="at most this many comments (0: all)")
    args = arguments.parse_args()

    labellers = [name.strip() for name in args.labellers.split(",") if name.strip()]
    comments = cap_emoji_only(read_comments(args.scrapes))
    if args.limit:
        comments = sample(comments, args.limit)
    rows = build_sheet(comments, labellers, args.overlap)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    print(f"{len(comments)} comments from {len({c['reel_id'] for c in comments})} reels, {len(rows)} rows")
    for name in labellers:
        print(f"  {name}: {sum(r['labeller'] == name for r in rows)} to label")
    print(f"label: {LABELS}\nlanguage: {LANGUAGES}\nunsure: x when unsure\nWrote {args.out}")


if __name__ == "__main__":
    main()
