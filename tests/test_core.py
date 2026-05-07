from types import SimpleNamespace

import pytest

from app import core


def segment(start, end, text):
    return SimpleNamespace(start=start, end=end, text=text)


@pytest.mark.parametrize(
    "url",
    [
        "https://www.youtube.com/watch?v=abc123",
        "https://youtu.be/abc123?t=10",
        "https://youtube.com/shorts/abc123",
        "https://m.youtube.com/live/abc123",
        "https://music.youtube.com/watch?v=abc123",
    ],
)
def test_validate_youtube_url_accepts_direct_video_urls(url):
    assert core.validate_youtube_url(url)


@pytest.mark.parametrize(
    "url",
    [
        "https://example.com/watch?v=abc123",
        "ftp://youtube.com/watch?v=abc123",
        "https://youtube.com/playlist?list=abc123",
        "https://youtu.be/",
        "https://youtube.com/shorts/",
    ],
)
def test_validate_youtube_url_rejects_unsupported_urls(url):
    with pytest.raises(ValueError):
        core.validate_youtube_url(url)


def test_validate_youtube_url_removes_fragments():
    assert (
        core.validate_youtube_url("https://www.youtube.com/watch?v=abc123#comments")
        == "https://www.youtube.com/watch?v=abc123"
    )


def test_build_paragraphs_splits_on_long_pause():
    paragraphs = core.build_paragraphs(
        [
            segment(0.0, 1.0, "پہلا جملہ"),
            segment(1.5, 2.0, "دوسرا جملہ"),
            segment(6.0, 7.0, "نیا پیراگراف"),
        ],
        pause_threshold=2.5,
    )

    assert paragraphs == ["پہلا جملہ دوسرا جملہ", "نیا پیراگراف"]


def test_apply_english_rule_puts_long_english_phrase_on_own_line():
    text = core._apply_english_rule("یہ this is a long english phrase ہے", 4)

    assert text == "یہ\nthis is a long english phrase\nہے"


def test_deduplicate_lines_only_removes_adjacent_duplicates():
    assert core._deduplicate_lines(["Hello", "hello", "World", "Hello"]) == [
        "Hello",
        "World",
        "Hello",
    ]


def test_safe_filename_removes_invalid_characters_and_limits_length():
    value = core._safe_filename('Bad:/Name* With   Spaces "Here"', max_length=18)

    assert value == "BadName With Space"
