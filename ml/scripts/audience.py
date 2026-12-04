"""Scripts that answer a comment theme (SRS FR-3.6).

The theme's comments go into the prompt word for word, and the theme's most common label
sets how the video talks to those viewers: a request gets a how-to, an objection gets proof.
The comments also pick the language, because a reply should sound like the people it answers.
"""

import re
from collections.abc import Sequence

from ml.comments.labels import CommentLabel
from ml.scoring.features import ROMAN_URDU_WORDS
from ml.scripts.schema import AudienceBrief, ScriptLanguage

INTENT_GUIDANCE: dict[CommentLabel, str] = {
    CommentLabel.QUESTION: "They are asking questions. Answer the question plainly early on, then show how.",
    CommentLabel.REQUEST: (
        "They are asking for something. Give them exactly that, step by step, like a how-to."
    ),
    CommentLabel.OBJECTION: (
        "They doubt it. Take the doubt seriously and answer it with proof or a demonstration. "
        "Never mock them."
    ),
    CommentLabel.COMPLAINT: (
        "They are unhappy. Acknowledge the problem first, then show the fix. Stay calm, never defensive."
    ),
    CommentLabel.PRAISE: "They liked it. Thank them in one line, then give them more of what they liked.",
    # Themes leave spam out, so this only covers a theme made before that rule.
    CommentLabel.SPAM: "Treat them as general viewers.",
}
# Share of words that are Roman Urdu, above which the script mixes Roman Urdu and English.
# Comments like "Bhai ye kaise karte hain?" score about 0.4; English comments score 0.
ROMAN_URDU_SHARE_FOR_MIX = 0.15

_WORD = re.compile(r"\w+", flags=re.UNICODE)
_URDU_SCRIPT = re.compile(f"[{chr(0x0600)}-{chr(0x06FF)}]")


def audience_language(comments: Sequence[str]) -> ScriptLanguage:
    """Mixed when the viewers write Roman Urdu or Urdu script, English otherwise."""
    if any(_URDU_SCRIPT.search(comment) for comment in comments):
        return ScriptLanguage.MIXED
    words = [word.casefold() for comment in comments for word in _WORD.findall(comment)]
    if not words:
        return ScriptLanguage.ENGLISH
    share = sum(word in ROMAN_URDU_WORDS for word in words) / len(words)
    return ScriptLanguage.MIXED if share >= ROMAN_URDU_SHARE_FOR_MIX else ScriptLanguage.ENGLISH


def describe_audience(audience: AudienceBrief) -> str:
    """The prompt section for a script that answers viewers."""
    comments = "\n".join(f'- "{comment.strip()}"' for comment in audience.comments)
    return (
        f'This video answers the creator\'s viewers. Theme: "{audience.theme}" ({audience.size} comments).\n'
        f"Some of their comments:\n{comments}\n"
        f"What they want: {INTENT_GUIDANCE[audience.intent]}\n"
        "Speak to these viewers directly, and make every hook show the video answers them."
    )
