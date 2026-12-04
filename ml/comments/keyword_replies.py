"""Comments that answer a "Comment X" call to action.

Creators often write 'Comment "tool" for the link' and send the link by DM. A reply like "Tool"
asks the creator to do something, so it is a `request` (label guideline, step 5). It says nothing
about the content, though, so it is counted as a lead and kept out of themes. On accounts that
use these calls to action, such replies can be most of the comments.

Keywords come from the words the creator's captions put in quotes after a call to action, across
all their reels: a reel's call to action is sometimes only spoken or shown on screen, and its
replies still use a keyword from another caption. The rule never guesses a keyword no caption names.
"""

import re
from collections.abc import Collection, Iterable

RULE_VERSION = "keyword-reply-v1"
# A reply can carry a word or two more ("Tool bro", "Email please"). Longer comments are
# real sentences, such as "Is this your tool?", and go to the classifier.
MAX_WORDS = 3
# Words that can sit next to a keyword in a bare reply. Anything else ("Nice video") makes the
# comment a real sentence about the content, so the classifier decides.
FILLER = frozenset(
    {"please", "pls", "plz", "bro", "bhai", "sir", "yes", "done", "dm", "me", "send", "link", "and"}
)
# Quoted words in a caption that are never the keyword ('the "best" way... Comment "tool"').
NOT_KEYWORDS = FILLER | {
    "the",
    "a",
    "an",
    "to",
    "for",
    "you",
    "it",
    "this",
    "that",
    "or",
    "of",
    "in",
    "on",
    "is",
    "i",
}

_CALL_TO_ACTION = re.compile(r"\b(comment|type|drop|reply|likho|likhein|likhen)\b", re.IGNORECASE)
# An opening quote after a space or at the start, then the word right after it. The space rule
# skips apostrophes ("I'll"). A missing closing quote ('Comment "Tool@ for') still works, and a
# stray quote before a space ('Comment "video " for') doesn't turn "for" into a keyword.
_QUOTED_WORD = re.compile(r"(?:^|\s)[\"“‘']([^\W_]+)")
_TAG = re.compile(r"@\S+")
_WORD = re.compile(r"[^\W_]+")


def caption_keywords(caption: str | None) -> frozenset[str]:
    """The words a caption asks people to comment, lowercased. Empty without a call to action."""
    if not caption or not _CALL_TO_ACTION.search(caption):
        return frozenset()
    words = (word.casefold() for word in _QUOTED_WORD.findall(caption))
    return frozenset(word for word in words if word not in NOT_KEYWORDS)


def account_keywords(captions: Iterable[str | None]) -> frozenset[str]:
    """Every keyword any of the creator's captions asks for."""
    return frozenset().union(*(caption_keywords(caption) for caption in captions))


def _distance(first: str, second: str) -> int:
    """Edit distance (insertions, deletions, substitutions). Words here are short."""
    previous = list(range(len(second) + 1))
    for row, left in enumerate(first, start=1):
        current = [row]
        for column, right in enumerate(second, start=1):
            current.append(
                min(previous[column] + 1, current[column - 1] + 1, previous[column - 1] + (left != right))
            )
        previous = current
    return previous[-1]


def _matches(word: str, keyword: str) -> bool:
    """Exact, or one typo from 5 letters and two from 8 ("Redit", "Linkdinn"). Short words must be exact."""
    if word == keyword:
        return True
    allowed = 2 if len(keyword) >= 8 else 1 if len(keyword) >= 5 else 0
    return allowed > 0 and abs(len(word) - len(keyword)) <= allowed and _distance(word, keyword) <= allowed


def _is_keyword(word: str, keywords: Collection[str]) -> bool:
    return any(_matches(word, keyword) for keyword in keywords)


def is_keyword_reply(text: str, keywords: Collection[str]) -> bool:
    """True for a short comment made only of keywords and filler, ignoring case, tags and emoji."""
    if not keywords:
        return False
    words = [word.casefold() for word in _WORD.findall(_TAG.sub(" ", text))]
    if not words or len(words) > MAX_WORDS:
        return False
    if _is_keyword("".join(words), keywords):  # "Linked in"
        return True
    found = [word for word in words if _is_keyword(word, keywords)]
    return bool(found) and all(word in FILLER or word in found for word in words)
