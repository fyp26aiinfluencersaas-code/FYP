"""Trains and evaluates the CPU comment models on a Label Studio export.

    uv run python -m ml.comments.train data/labels/comments.json --out data/models/comments
    # LLM labels to train on, human labels to test on:
    uv run python -m ml.comments.train data/labels/comments_llm.json --test data/labels/comments.json
    # Character n-grams plus MiniLM embeddings (downloads the encoder once):
    uv run --group nlp python -m ml.comments.train data/labels/comments.json --hybrid

Writes the main model (`char_ngram.joblib`) and `report.json` with both models' held-out
scores. The LLM zero-shot baseline is scored by apps/api/scripts/evaluate_zero_shot.py,
because it needs the budget-guarded LLM client. Never commit the export or the model.
"""

import argparse
import json
from pathlib import Path
from typing import Any

from ml.comments.dataset import LabelledComment, from_label_studio, split_by_group
from ml.comments.evaluate import EvaluationReport, evaluate
from ml.comments.hybrid_model import Encoder, HybridClassifier, SentenceEncoder, ensure_encoder
from ml.comments.models import CharNgramClassifier, EnglishOnlyBaseline

MAIN_MODEL_FILE = "char_ngram.joblib"
REPORT_FILE = "report.json"


def split(
    items: list[LabelledComment], test_items: list[LabelledComment] | None
) -> tuple[list[LabelledComment], list[LabelledComment]]:
    """Held out by reel. With a separate test set, every reel in it leaves the training data."""
    if test_items is None:
        return split_by_group(items)
    test_reels = {item.group for item in test_items}
    return [item for item in items if item.group not in test_reels], test_items


def train_and_report(
    tasks: list[dict[str, object]],
    out: Path,
    test_tasks: list[dict[str, object]] | None = None,
    encoder: Encoder | None = None,
) -> list[EvaluationReport]:
    """With an encoder, the hybrid model is trained too and saved as the main model (hybrid.joblib)."""
    train, test = split(
        from_label_studio(tasks), from_label_studio(test_tasks) if test_tasks is not None else None
    )
    if not train or not test:
        raise SystemExit("Too few labelled comments to split into train and test")
    truth = [item.label.value for item in test]
    texts = [item.text for item in test]
    reports = []
    models: list[Any] = [CharNgramClassifier(), EnglishOnlyBaseline()]
    if encoder is not None:
        models.append(HybridClassifier(encoder))
    for model in models:
        model.fit(train)
        reports.append(evaluate(model.name, truth, [label.value for label in model.predict(texts)]))
        if isinstance(model, CharNgramClassifier) and encoder is None:
            model.save(out / MAIN_MODEL_FILE)
        if isinstance(model, HybridClassifier):
            model.save(out)
    summary = {
        "train_size": len(train),
        "test_size": len(test),
        "split": (
            "by reel, sha256 bucket, seed v1, 20% test"
            if test_tasks is None
            else "separate test export; its reels removed from training"
        ),
        "reports": [report.model_dump() for report in reports],
    }
    (out / REPORT_FILE).write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return reports


def main() -> None:
    arguments = argparse.ArgumentParser(description=__doc__)
    arguments.add_argument("export", type=Path, help="Label Studio JSON export")
    arguments.add_argument("--out", type=Path, default=Path("data/models/comments"))
    arguments.add_argument("--test", type=Path, help="score on this export (human labels) instead")
    arguments.add_argument(
        "--hybrid", action="store_true", help="also train the n-gram + MiniLM model (nlp group)"
    )
    args = arguments.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    tasks = json.loads(args.export.read_text(encoding="utf-8"))
    test = json.loads(args.test.read_text(encoding="utf-8")) if args.test else None
    encoder = SentenceEncoder(ensure_encoder()) if args.hybrid else None
    for report in train_and_report(tasks, args.out, test, encoder):
        print(f"{report.model}: macro F1 {report.macro_f1} ({report.macro_f1_low} to {report.macro_f1_high})")


if __name__ == "__main__":
    main()
