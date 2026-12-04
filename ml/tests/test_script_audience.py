import pytest

from ml.comments.labels import CommentLabel
from ml.dna.schema import Beat, DnaRecord, HookType, ReelSignals
from ml.scripts.audience import INTENT_GUIDANCE, audience_language
from ml.scripts.generate import build_prompt
from ml.scripts.schema import AudienceBrief, CreatorVoice, ScriptLanguage, ScriptRequest

TEMPLATE = DnaRecord(
    signals=ReelSignals(
        length_s=20,
        cut_times_s=[3],
        pacing_cuts_per_10s=0.5,
        detected_language="en",
        transcript=[],
        hook_candidate_text="",
        keyframe_paths=[],
        model_version="w",
    ),
    hook_type=HookType.LIST,
    hook_text="3 tools I use",
    beats=[Beat(label="Hook", start_s=0, end_s=3, description="Promises a list.")],
    overlays=[],
    cta="Save this",
    model_version="m",
)
AUDIENCE = AudienceBrief(
    theme="Removing hardcoded captions",
    intent=CommentLabel.REQUEST,
    size=9,
    comments=["Bhai captions kaise remove karein?", "Please make a video on this"],
)


def _request(audience: AudienceBrief | None) -> ScriptRequest:
    return ScriptRequest(
        topic="Remove hardcoded captions with AI",
        language=ScriptLanguage.MIXED,
        creator=CreatorVoice(niche="AI automation", tone="Calm", goals="10k followers"),
        templates=[TEMPLATE],
        audience=audience,
    )


@pytest.mark.parametrize(
    ("comments", "expected"),
    [
        (["How do I remove captions from a video?"], ScriptLanguage.ENGLISH),
        (["Bhai ye kaise karte hain?"], ScriptLanguage.MIXED),
        (["یہ کیسے کرتے ہیں"], ScriptLanguage.MIXED),  # Urdu script
        (["How do I start?", "Who said ? I mean Kuc bhi", "Great video"], ScriptLanguage.ENGLISH),
        (["🔥🔥"], ScriptLanguage.ENGLISH),
    ],
)
def test_the_comments_pick_the_language(comments: list[str], expected: ScriptLanguage) -> None:
    assert audience_language(comments) is expected


def test_every_label_says_how_to_answer() -> None:
    assert set(INTENT_GUIDANCE) == set(CommentLabel)


def test_the_prompt_quotes_the_comments_and_what_they_want() -> None:
    user = build_prompt(_request(AUDIENCE)).user

    assert 'Theme: "Removing hardcoded captions" (9 comments)' in user
    assert '- "Bhai captions kaise remove karein?"' in user
    assert INTENT_GUIDANCE[CommentLabel.REQUEST] in user
    assert user.index("Topic:") < user.index("Theme:") < user.index("Template 1")


def test_a_plain_script_has_no_viewer_section() -> None:
    assert "Theme:" not in build_prompt(_request(None)).user
