"""Labels a comment sheet with the configured LLM, for training data ("silver" labels).

    uv run python apps/api/scripts/comments_labelsheet.py <scrapes> --labellers llm --overlap 0 \\
        --limit 4000 --out data/labels/comments_llm_todo.csv
    PYTHONPATH=apps/api:. uv run python apps/api/scripts/comments_llm_label.py \\
        data/labels/comments_llm_todo.csv --out data/labels/comments_llm.csv
    uv run python apps/api/scripts/comments_from_sheet.py data/labels/comments_llm.csv \\
        --out data/labels/comments_llm.json

Uses the label guideline prompt of the zero-shot baseline (ml/comments/zero_shot.py), through the
budget guard. Answers are cached in data/labels/llm_labels.json, so a run stopped by a rate limit
continues where it stopped. These labels train the model only: the held-out score must come from
human labels (rules.md 7.6), never from the LLM's own labels. The comments go to the provider, so
use only comments the consent forms cover.
"""

import argparse
import asyncio
import csv
import hashlib
import json
from pathlib import Path

import httpx
from app.core.settings import get_settings
from app.services.llm import InMemoryLedger, LlmError, LlmPrompt, build_llm_client

from ml.comments.zero_shot import BATCH_SIZE, MAX_OUTPUT_TOKENS, PROMPT_VERSION, classify

CACHE = Path("data/labels/llm_labels.json")


def _key(row: dict[str, str]) -> str:
    return hashlib.sha256(f"{row['reel_id']}\n{row['text']}".encode()).hexdigest()[:16]


async def label_rows(rows: list[dict[str, str]], cache: dict[str, str | None]) -> str | None:
    """Fills the cache batch by batch. Returns why it stopped early, if it did."""
    todo = [row for row in rows if _key(row) not in cache]
    ledger = InMemoryLedger()
    async with httpx.AsyncClient(timeout=120) as http:
        client = build_llm_client(get_settings(), http, ledger)

        async def call(system: str, user: str) -> str:
            prompt = LlmPrompt(system=system, user=user, max_output_tokens=MAX_OUTPUT_TOKENS)
            return await client.complete(
                prompt, purpose="comments.silver_labels", prompt_version=PROMPT_VERSION, user_id=None
            )

        for start in range(0, len(todo), BATCH_SIZE):
            batch = todo[start : start + BATCH_SIZE]
            try:
                labels = await classify([row["text"] for row in batch], call)
            except LlmError as error:
                return f"{type(error).__name__}: {error}"
            for row, label in zip(batch, labels, strict=True):
                cache[_key(row)] = label.value if label else None
            CACHE.write_text(json.dumps(cache), encoding="utf-8")
            print(f"labelled {min(start + BATCH_SIZE, len(todo))} of {len(todo)}", flush=True)
    return None


def main() -> None:
    arguments = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    arguments.add_argument("sheet", type=Path, help="a sheet from comments_labelsheet.py")
    arguments.add_argument("--out", type=Path, default=Path("data/labels/comments_llm.csv"))
    args = arguments.parse_args()

    with args.sheet.open(newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        columns = list(reader.fieldnames or [])
        rows = list(reader)
    cache: dict[str, str | None] = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    stopped = asyncio.run(label_rows(rows, cache))

    done = [row for row in rows if cache.get(_key(row))]
    for row in done:
        row["label"], row["labeller"] = str(cache[_key(row)]), "llm"
    with args.out.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(done)
    skipped = sum(1 for row in rows if _key(row) in cache and not cache[_key(row)])
    print(f"{len(done)} of {len(rows)} labelled, {skipped} left out by the LLM. Wrote {args.out}")
    if stopped:
        print(f"Stopped early ({stopped}). Run the same command again to continue.")


if __name__ == "__main__":
    main()
