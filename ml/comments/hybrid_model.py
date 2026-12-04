"""Comment classifier on character n-grams plus multilingual sentence embeddings.

Character n-grams catch Roman Urdu spelling; the embeddings (paraphrase-multilingual-MiniLM-L12,
ONNX, quantized, CPU) catch meaning across Urdu, Roman Urdu and English. One logistic regression
reads both. On 4,000 LLM-labelled comments it beat character n-grams alone on held-out reels
(progress.md, 2026-12-04).

The saved file holds only numbers: the n-grams are hashed and the encoder is not stored. The
encoder (about 120 MB, above GitHub's file limit) is downloaded once, from a pinned revision,
into the model cache. Needs the optional `nlp` group (onnxruntime, tokenizers), never torch.
"""

import os
import urllib.request
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Protocol

import joblib
import numpy
import scipy.sparse
from sklearn.feature_extraction.text import HashingVectorizer, TfidfTransformer
from sklearn.linear_model import LogisticRegression

from ml.comments.dataset import LabelledComment
from ml.comments.labels import CommentLabel
from ml.comments.models import CHAR_FEATURES, MAX_ITERATIONS, SEED
from ml.comments.normalise import normalise

MODEL_FILE = "hybrid.joblib"
ENCODER_REPO = "Xenova/paraphrase-multilingual-MiniLM-L12-v2"
ENCODER_REVISION = "2c4055b12046f11709e9df2c122e59ffbdc2f900"
ENCODER_FILES = {"tokenizer.json": "tokenizer.json", "model_quantized.onnx": "onnx/model_quantized.onnx"}
MAX_TOKENS = 128
BATCH_SIZE = 64
EMBEDDING_WEIGHT = 2.0  # puts the 384 embedding values on a par with the sparse n-gram block
C = 16.0  # chosen by grouped 5-fold cross-validation on the training reels only


class Encoder(Protocol):
    def encode(self, texts: Sequence[str]) -> numpy.ndarray: ...


def default_cache() -> Path:
    """Next to Whisper's models: HF_HOME is /srv/models in the image, a kept volume."""
    return Path(os.environ.get("HF_HOME", Path.home() / ".cache" / "huggingface")) / "minilm-comments"


def ensure_encoder(folder: Path | None = None) -> Path:
    """Downloads the pinned encoder files once. Later calls only check they are there."""
    folder = folder or default_cache()
    folder.mkdir(parents=True, exist_ok=True)
    for name, remote in ENCODER_FILES.items():
        target = folder / name
        if target.exists() and target.stat().st_size > 0:
            continue
        url = f"https://huggingface.co/{ENCODER_REPO}/resolve/{ENCODER_REVISION}/{remote}"
        partial = target.with_suffix(target.suffix + ".part")
        urllib.request.urlretrieve(url, partial)  # noqa: S310 (fixed https URL)
        partial.rename(target)
    return folder


class SentenceEncoder:
    """Mean-pooled, unit-length MiniLM embeddings."""

    def __init__(self, folder: Path) -> None:
        # Imported here so the rest of ml/comments works without the nlp group.
        import onnxruntime
        from tokenizers import Tokenizer

        self._tokenizer: Any = Tokenizer.from_file(str(folder / "tokenizer.json"))
        self._tokenizer.enable_truncation(max_length=MAX_TOKENS)
        self._tokenizer.enable_padding()
        self._session: Any = onnxruntime.InferenceSession(str(folder / "model_quantized.onnx"))
        self._inputs = {item.name for item in self._session.get_inputs()}

    def encode(self, texts: Sequence[str]) -> numpy.ndarray:
        parts = []
        for start in range(0, len(texts), BATCH_SIZE):
            encoded = self._tokenizer.encode_batch(list(texts[start : start + BATCH_SIZE]))
            ids = numpy.array([item.ids for item in encoded], dtype=numpy.int64)
            mask = numpy.array([item.attention_mask for item in encoded], dtype=numpy.int64)
            feed = {"input_ids": ids, "attention_mask": mask}
            if "token_type_ids" in self._inputs:
                feed["token_type_ids"] = numpy.zeros_like(ids)
            hidden = self._session.run(None, feed)[0]
            pooled = (hidden * mask[..., None]).sum(axis=1) / mask.sum(axis=1, keepdims=True)
            parts.append(pooled / numpy.linalg.norm(pooled, axis=1, keepdims=True))
        return numpy.vstack(parts)


_HASHER = HashingVectorizer(
    analyzer="char_wb", ngram_range=(2, 5), n_features=CHAR_FEATURES, alternate_sign=False, norm=None
)


class HybridClassifier:
    name = "char-ngram-minilm-logreg-v1"

    def __init__(self, encoder: Encoder) -> None:
        self._encoder = encoder
        self._weights = TfidfTransformer(sublinear_tf=True)
        self._model = LogisticRegression(
            C=C, max_iter=MAX_ITERATIONS, class_weight="balanced", random_state=SEED
        )

    def _features(self, texts: Sequence[str], fit: bool = False) -> Any:
        counts = _HASHER.transform([normalise(text) for text in texts])
        chars = self._weights.fit_transform(counts) if fit else self._weights.transform(counts)
        meaning = scipy.sparse.csr_matrix(self._encoder.encode(texts) * EMBEDDING_WEIGHT)
        return scipy.sparse.hstack([chars, meaning]).tocsr()

    def fit(self, items: Sequence[LabelledComment]) -> "HybridClassifier":
        if len({item.label for item in items}) < 2:
            raise ValueError("Training needs at least two different labels")
        texts = [item.text for item in items]
        self._model.fit(self._features(texts, fit=True), [item.label.value for item in items])
        return self

    def predict(self, texts: Sequence[str]) -> list[CommentLabel]:
        if not texts:
            return []
        return [CommentLabel(label) for label in self._model.predict(self._features(texts))]

    def save(self, folder: Path) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        saved = {"name": self.name, "weights": self._weights, "model": self._model}
        joblib.dump(saved, folder / MODEL_FILE)

    @classmethod
    def load(cls, folder: Path, encoder: Encoder) -> "HybridClassifier":
        saved = joblib.load(folder / MODEL_FILE)
        classifier = cls(encoder)
        classifier.name = str(saved["name"])
        classifier._weights, classifier._model = saved["weights"], saved["model"]
        return classifier
