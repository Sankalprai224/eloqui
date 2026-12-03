import json

import pytest

from transcriber import check_quotes

TRANSCRIPT = (
    "topic: weekend | 5s | 71 wpm | long pauses: 1 | fillers: 1 | model: turbo int8\n"
    "I [um] I [pause 1.8s] go to home yesterday.(?) It wasn't far.\n"
)
SPEECH = [{"word": "go", "start": 0.0, "end": 0.5, "confidence": 0.9}]


def session(practice, name, summary=None, words=SPEECH):
    folder = practice / "sessions" / name
    folder.mkdir(parents=True)
    (folder / "words.json").write_text(
        json.dumps({"model": "turbo", "duration": 5.0, "words": words}))
    (folder / "transcript.txt").write_text(TRANSCRIPT)
    if summary is not None:
        (folder / "summary.md").write_text(summary)
    return folder


@pytest.mark.parametrize("quote", [
    "I [um] I [pause 1.8s] go to home",
    "go  to home yesterday.(?)",
    "It wasn't far",
])
def test_exact_quotes_pass(tmp_path, quote):
    folder = session(tmp_path, "2026-01-01-1", f"## Problems\n> {quote}\nBetter: x\n")
    assert check_quotes.check(folder) == (1, [])


@pytest.mark.parametrize("quote", [
    "I went home",  # corrected wording
    "go to hom",  # cut word
    "It wasn",  # cut contraction
    "to home yesterday",  # dropped the (?) mark
    "long pauses: 1",  # header, not speech
    "",
])
def test_wrong_quotes_fail(tmp_path, quote):
    folder = session(tmp_path, "2026-01-01-1", f"> {quote}\n")
    assert check_quotes.check(folder)[1] == [quote]
    with pytest.raises(SystemExit):
        check_quotes.main([str(folder)])


def test_pending(tmp_path):
    session(tmp_path, "2026-01-01-1", "> go to home\n")
    unreviewed = session(tmp_path, "2026-01-01-2")
    bad = session(tmp_path, "2026-01-01-10", "> I went home\n")
    session(tmp_path, "2026-01-01-3", words=[])  # no speech: nothing to review
    assert check_quotes.pending(tmp_path) == [unreviewed, bad]
