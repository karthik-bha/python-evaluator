import pytest

from evaluator.comparator import compare_output, describe_difference
from evaluator.verdicts import Verdict, determine_verdict


@pytest.mark.parametrize("actual", [
    "a\nb\n",              # trailing newline
    "a\r\nb\r\n",          # Windows line endings
    "a  \nb \n",           # trailing spaces on lines
    "\n\na\nb\n\n",        # surrounding blank lines
])
def test_harmless_differences_are_ignored(actual):
    assert compare_output(actual, "a\nb")


@pytest.mark.parametrize("actual, expected", [
    ("a\nc", "a\nb"),                  # wrong content
    ("a\n\nb", "a\nb"),                # extra blank line in the middle
    ("a\nb\nc", "a\nb"),               # extra line
    ("a\n b", "a\nb"),                 # leading space on a later line matters
    ("a:\u00a01", "a: 1"),             # non-breaking space is not a space
    ("a:\t1", "a: 1"),                 # tab is not a space
])
def test_real_differences_still_fail(actual, expected):
    assert not compare_output(actual, expected)


def test_describe_difference():
    assert describe_difference("a\nb", "a\nb\n") is None

    msg = describe_difference("AVERAGE:\u00a0150.00", "AVERAGE: 150.00")
    assert msg is not None
    assert msg.startswith("line 1")
    assert "\\xa0" in msg

    missing = describe_difference("a", "a\nb")
    assert missing is not None
    assert "<missing line>" in missing


def out(**kw):
    base = {"returncode": 0, "timed_out": False, "error": None}
    base.update(kw)
    return base


def test_verdicts():
    assert determine_verdict(out(), True) is Verdict.ACCEPTED
    assert determine_verdict(out(), False) is Verdict.WRONG_ANSWER
    assert determine_verdict(out(returncode=1), False) is Verdict.RUNTIME_ERROR
    assert determine_verdict(out(returncode=None, timed_out=True), False) is Verdict.TIME_LIMIT_EXCEEDED
    assert determine_verdict(out(returncode=None, error="x"), False) is Verdict.INTERNAL_ERROR