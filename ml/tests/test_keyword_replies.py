import pytest

from ml.comments.keyword_replies import account_keywords, caption_keywords, is_keyword_reply


@pytest.mark.parametrize(
    ("caption", "expected"),
    [
        ("Comment “tool” for the link.", {"tool"}),
        ('Want it for free? 👇 Comment "FUNNEL" below', {"funnel"}),
        ("Comment “app” for the guide and “tool” for the link", {"app", "tool"}),
        ("Comment “Tool@ for the link", {"tool"}),  # closing quote missing
        ("Comment “video “ for the complete setup", {"video"}),
        ("Playbook + 20 DM templates: comment “300” and I’ll DM it to you", {"300"}),
        ("Comment 'LinkedIn' and I'll send it", {"linkedin"}),  # the apostrophe in I'll is skipped
        ("“Never give up” is the whole lesson", set()),  # quotes, but no call to action
        ('The "the" trick: comment "app"', {"app"}),  # common words are never keywords
        ("Start with warm outreach", set()),
        (None, set()),
    ],
)
def test_caption_keywords(caption: str | None, expected: set[str]) -> None:
    assert caption_keywords(caption) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Email", True),
        ("email please 🙏", True),
        ("Linked in", True),  # spaced out
        ("@friend tool", True),  # tags don't count as words
        ("Tool!!", True),
        ("App tool", True),  # two keywords
        ("Redit", True),  # one typo in a 6-letter keyword
        ("Linkdinn", True),  # two typos in an 8-letter keyword
        ("Apo", False),  # 3-letter keywords must be exact
        ("Nice video", False),  # praise that mentions a keyword
        ("Is this your tool?", False),  # a real question
        ("Email bhejo jaldi please bhai", False),  # too long to be a bare reply
        ("🔥🔥", False),
        ("Funnel", False),  # no caption asks for it
    ],
)
def test_is_keyword_reply(text: str, expected: bool) -> None:
    assert is_keyword_reply(text, {"email", "tool", "linkedin", "reddit", "app", "video"}) is expected


def test_no_keywords_means_no_reply() -> None:
    assert is_keyword_reply("tool", frozenset()) is False


def test_account_keywords_join_every_caption() -> None:
    captions = ['Comment "tool" for the link', None, "Comment “email” for the framework", "No call to action"]

    assert account_keywords(captions) == {"tool", "email"}
