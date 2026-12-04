# /// script
# requires-python = "==3.12.*"
# ///
"""Builds the hook scorer dataset from Apify reels exports (consenting creators only).

    # 1. Save the first seconds of each reel's audio. Instagram's links expire within days.
    uv run python apps/api/scripts/hooks_from_scrape.py fetch data/daniwork/apify_reels.json
    # 2. Whisper the hook, then write one line per reel for ml.scoring.train.
    PYTHONPATH=. uv run --group video python apps/api/scripts/hooks_from_scrape.py build \\
        data/daniwork/apify_reels.json --out data/hooks.jsonl --as-of 2026-12-03 \\
        --speech-only --refine-model medium

The hook is the speech in the first 3 seconds (the data brief). Urdu-script speech is turned
into Roman Urdu with the caption code, because generated scripts are in Roman Urdu. Reels with
no speech there use the caption's first line, and `text_source` says which. The target is
views over that creator's median, from reels at least 7 days old only, so views have settled.
Creator names are hashed: the output names no account. It still holds hook text, so it stays in
data/ (never git).
"""

import argparse
import hashlib
import json
import re
import subprocess
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

HOOK_SECONDS = 3.0
FETCH_SECONDS = 4  # a little past the hook, so Whisper doesn't cut the last word
MIN_AGE = timedelta(days=7)
MIN_REELS_PER_CREATOR = 5  # ml/dna/outlier.py MIN_REELS_FOR_BASELINE
MIN_SPOKEN_WORDS = 2
AUDIO_DIR = Path("data/hooks/audio")
TRANSCRIPTS = "data/hooks/transcripts_{model}.json"  # one cache per Whisper size
REFINE_LANGUAGES = {"ur", "hi"}
CREATOR_HASH_LENGTH = 12


def _profile(url: str | None) -> str:
    """The account a reel was scraped from: instagram.com/<name>."""
    match = re.search(r"instagram\.com/([^/?#]+)", url or "")
    return match.group(1).lower() if match else ""


def _own(item: dict[str, Any]) -> bool:
    """Posted by the scraped creator. A collab shows on their profile but belongs to another
    account, which has no consent and no baseline. Paid partnerships carry bought views."""
    scraped = _profile(item.get("inputUrl"))
    return (not scraped or item["ownerUsername"].lower() == scraped) and not item.get("paidPartnership")


def _settled(items: list[dict[str, Any]], now: datetime) -> list[dict[str, Any]]:
    return [
        item
        for item in items
        if "error" not in item
        and item.get("productType") == "clips"
        and item.get("videoPlayCount") is not None
        and _own(item)
        and datetime.fromisoformat(item["timestamp"].replace("Z", "+00:00")) <= now - MIN_AGE
    ]


def _fetch_one(item: dict[str, Any]) -> str:
    target = AUDIO_DIR / f"{item['shortCode']}.wav"
    if target.exists() and target.stat().st_size > 0:
        return "kept"
    url = item.get("audioUrl")
    if not url:
        return "no audio link"
    command = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-rw_timeout", "20000000"]
    command += ["-t", str(FETCH_SECONDS), "-i", url, "-vn", "-ac", "1", "-ar", "16000", str(target)]
    try:
        # Fixed arguments; the URL is passed as one argument, never through a shell.
        result = subprocess.run(command, capture_output=True, timeout=60, check=False)  # noqa: S603
    except subprocess.TimeoutExpired:
        target.unlink(missing_ok=True)
        return "failed: timed out"
    if result.returncode != 0:
        target.unlink(missing_ok=True)
        return "failed: link refused or expired"
    return "saved"


def fetch(items: list[dict[str, Any]], workers: int) -> None:
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(workers) as pool:
        outcomes = list(pool.map(_fetch_one, items))
    for outcome in sorted(set(outcomes)):
        print(f"{outcome}: {outcomes.count(outcome)}")


def _first_line(caption: str | None) -> str:
    for line in (caption or "").splitlines():
        if line.strip():
            return line.strip()
    return ""


# Whisper often hears Urdu as Hindi and writes Devanagari. Unlike Urdu script, Devanagari writes
# every vowel, so it maps to Roman Urdu with fewer losses (P0-11 clips: WER 64% against 69%).
_VOWELS = {
    "अ": "a",
    "आ": "aa",
    "इ": "i",
    "ई": "ee",
    "उ": "u",
    "ऊ": "oo",
    "ए": "e",
    "ऐ": "ai",
    "ओ": "o",
    "औ": "au",
}
_SIGNS = {
    "ा": "a",
    "ि": "i",
    "ी": "i",
    "ु": "u",
    "ू": "oo",
    "े": "e",
    "ै": "ai",
    "ो": "o",
    "ौ": "au",
    "ॉ": "o",
    "ृ": "ri",
}
_CONSONANTS = dict(
    zip(
        "क ख ग घ ङ च छ ज झ ञ ट ठ ड ढ ण त थ द ध न प फ ब भ म य र ल व श ष स ह".split(),
        "k kh g gh n ch chh j jh n t th d dh n t th d dh n p ph b bh m y r l w sh sh s h".split(),
        strict=True,
    )
)
_NUKTA = {"क": "q", "ख": "kh", "ग": "gh", "ज": "z", "ड": "r", "ढ": "rh", "फ": "f"}
_DEVANAGARI = re.compile(r"[\u0900-\u097F]+")


def _devanagari_word(word: str) -> str:
    out: list[str] = []
    chars = list(word)
    index = 0
    while index < len(chars):
        char, after = chars[index], chars[index + 1] if index + 1 < len(chars) else ""
        if char in _CONSONANTS:
            out.append(_NUKTA[char] if after == "\u093c" and char in _NUKTA else _CONSONANTS[char])
            if after == "\u093c":
                index += 1
                after = chars[index + 1] if index + 1 < len(chars) else ""
            if after in _SIGNS:
                out.append(_SIGNS[after])
                index += 1
            elif after == "\u094d":  # virama: no vowel
                index += 1
            elif index + 1 < len(chars):
                out.append("a")  # the inherent vowel, dropped at the end of a word
        elif char in _VOWELS:
            out.append(_VOWELS[char])
        elif char in "\u0902\u0901":  # nasal marks
            out.append("n")
        elif char in _SIGNS:
            out.append(_SIGNS[char])
        index += 1
    return "".join(out)


def devanagari_to_roman(text: str) -> str:
    return _DEVANAGARI.sub(lambda match: _devanagari_word(match.group(0)), text)


def transcribe_all(
    items: list[dict[str, Any]], model_size: str, workers: int, only: set[str] | None = None
) -> dict[str, dict[str, str]]:
    """Hook speech per reel (or only the reels in `only`), cached so a rebuild needs no Whisper."""
    from faster_whisper import WhisperModel  # video group only

    path = Path(TRANSCRIPTS.format(model=model_size))
    cache: dict[str, dict[str, str]] = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    todo = [
        i["shortCode"]
        for i in items
        if i["shortCode"] not in cache
        and (only is None or i["shortCode"] in only)
        and (AUDIO_DIR / f"{i['shortCode']}.wav").exists()
    ]
    model = WhisperModel(model_size, device="cpu", compute_type="int8", num_workers=workers, cpu_threads=4)

    def one(code: str) -> tuple[str, dict[str, str]]:
        segments, info = model.transcribe(
            str(AUDIO_DIR / f"{code}.wav"), word_timestamps=True, vad_filter=True, beam_size=1
        )
        words = [w.word for s in segments for w in (s.words or []) if w.start < HOOK_SECONDS]
        return code, {"text": "".join(words).strip(), "language": info.language}

    with ThreadPoolExecutor(workers) as pool:
        for done, (code, result) in enumerate(pool.map(one, todo), start=1):
            cache[code] = result
            if done % 50 == 0:
                path.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
                print(f"transcribed {done} of {len(todo)}", flush=True)
    path.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    return cache


def _spoken(transcript: dict[str, str] | None) -> tuple[str, str | None]:
    """Roman text of the hook speech, or "" when it is missing or in an unexpected language."""
    from ml.edit.transliterate import to_roman_urdu

    if not transcript:
        return "", None
    text, language = transcript["text"], transcript["language"]
    if language == "ur":
        text = to_roman_urdu(text)
    elif language == "hi":
        text = devanagari_to_roman(text)
    elif language != "en":
        return "", language  # music or noise heard as another language
    return text, language


def build(
    items: list[dict[str, Any]],
    out: Path,
    model_size: str,
    workers: int,
    refine_model: str | None = None,
    speech_only: bool = False,
) -> None:
    from ml.dna.outlier import outlier_score

    transcripts = transcribe_all(items, model_size, workers)
    if refine_model:
        # Urdu speech is where the small model goes wrong most (P0-11 WER), so only it is redone.
        redo = {code for code, t in transcripts.items() if t["language"] in REFINE_LANGUAGES}
        refined = transcribe_all(items, refine_model, workers, only=redo)
        transcripts = {**transcripts, **{code: refined[code] for code in redo if code in refined}}
    by_creator: dict[str, list[int]] = defaultdict(list)
    for item in items:
        by_creator[item["ownerUsername"]].append(int(item["videoPlayCount"]))
    lines: list[str] = []
    sources: defaultdict[str, int] = defaultdict(int)
    for item in items:
        score = outlier_score(int(item["videoPlayCount"]), by_creator[item["ownerUsername"]])
        if score is None or score <= 0:
            sources["skipped: creator has too few reels or zero views"] += 1
            continue
        spoken, language = _spoken(transcripts.get(item["shortCode"]))
        if len(spoken.split()) >= MIN_SPOKEN_WORDS:
            text, source = spoken, "speech"
        elif speech_only:
            sources["skipped: no usable speech (speech only)"] += 1
            continue
        else:
            text, source = _first_line(item.get("caption")), "caption"
        if not text:
            sources["skipped: no speech and no caption"] += 1
            continue
        sources[source] += 1
        creator = hashlib.sha256(item["ownerUsername"].encode()).hexdigest()[:CREATOR_HASH_LENGTH]
        row = {"text": text, "hook_type": None, "creator": creator, "outlier_score": score}
        extra = {"reel": item["shortCode"], "text_source": source, "language": language}
        lines.append(json.dumps({**row, **extra}, ensure_ascii=False))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    for source, count in sorted(sources.items()):
        print(f"{source}: {count}")
    print(f"Wrote {len(lines)} hooks from {len({json.loads(x)['creator'] for x in lines})} creators to {out}")


def main() -> None:
    arguments = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    arguments.add_argument("step", choices=["fetch", "build"])
    arguments.add_argument("reels", type=Path, nargs="+", help="Apify reels JSON exports")
    arguments.add_argument("--out", type=Path, default=Path("data/hooks.jsonl"))
    arguments.add_argument("--model", default="small", help="Whisper size")
    arguments.add_argument(
        "--workers", type=int, default=6, help="downloads for fetch, Whisper workers for build"
    )
    arguments.add_argument("--refine-model", help="Whisper size to redo Urdu and Hindi hooks with")
    arguments.add_argument("--speech-only", action="store_true", help="leave out reels without speech")
    arguments.add_argument(
        "--as-of", default=datetime.now(UTC).date().isoformat(), help="date for the 7-day rule (YYYY-MM-DD)"
    )
    args = arguments.parse_args()

    as_of = datetime.fromisoformat(args.as_of).replace(tzinfo=UTC)
    by_code: dict[str, dict[str, Any]] = {}
    for path in args.reels:  # a reel in two scrapes counts once, with its newer numbers
        for item in json.loads(path.read_text(encoding="utf-8")):
            by_code[item.get("shortCode") or f"error-{len(by_code)}"] = item
    items = _settled(list(by_code.values()), as_of)
    print(f"Reels posted at least 7 days before {args.as_of}")
    counts: dict[str, int] = defaultdict(int)
    for item in items:
        counts[item["ownerUsername"]] += 1
    items = [item for item in items if counts[item["ownerUsername"]] >= MIN_REELS_PER_CREATOR]
    print(f"{len(items)} settled reels from {len({i['ownerUsername'] for i in items})} creators")
    if args.step == "fetch":
        fetch(items, args.workers)
    else:
        build(items, args.out, args.model, min(args.workers, 2), args.refine_model, args.speech_only)


if __name__ == "__main__":
    main()
