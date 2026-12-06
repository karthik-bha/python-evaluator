import textwrap
from types import SimpleNamespace

import pytest

import evaluator.evaluator as ev
from evaluator.evaluator import evaluate_submission
from evaluator.verdicts import Verdict


def case(inp, exp, name="t"):
    return SimpleNamespace(name=name, input_data=inp, expected_output=exp, random_seed=None)


@pytest.fixture
def double(tmp_path):
    p = tmp_path / "double.py"
    p.write_text(textwrap.dedent("print(int(input()) * 2)"), encoding="utf-8")
    return p


def verdicts(results):
    return [r["verdict"].value for r in results]


def test_basic_verdicts(double):
    res = evaluate_submission(double, [case("2\n", "4"), case("2\n", "5"), case("x\n", "0")])
    assert verdicts(res) == ["AC", "WA", "RE"]


def test_bad_test_case_does_not_stop_the_rest(double):
    broken = SimpleNamespace(name="broken", input_data="1\n", random_seed=None)  # no expected_output
    res = evaluate_submission(double, [broken, case("3\n", "6")])
    assert verdicts(res) == ["IE", "AC"]
    assert "expected_output" in res[0]["execution"]["error"]


def test_comparator_crash_is_isolated(double, monkeypatch):
    calls = {"n": 0}

    def flaky(actual, expected):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("comparator bug")
        return actual.strip() == expected.strip()

    monkeypatch.setattr(ev, "compare_output", flaky)
    res = evaluate_submission(double, [case("1\n", "2"), case("2\n", "4")])
    assert verdicts(res) == ["IE", "AC"]


def test_verdict_function_crash_is_isolated(double, monkeypatch):
    monkeypatch.setattr(ev, "determine_verdict", lambda output, ok: 1 / 0)
    assert verdicts(evaluate_submission(double, [case("1\n", "2")])) == ["IE"]


def test_runner_error_becomes_ie(double, monkeypatch):
    failed = {"returncode": None, "stdout": "", "stderr": "could not start",
              "timed_out": False, "error": "could not start",
              "output_truncated": False, "duration": 0.0}
    monkeypatch.setattr(ev, "run_program", lambda *a, **k: dict(failed))
    res = evaluate_submission(double, [case("1\n", "2")])
    assert verdicts(res) == ["IE"]
    assert res[0]["verdict"] is Verdict.INTERNAL_ERROR


def test_missing_submission_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        evaluate_submission(tmp_path / "nope.py", [case("1\n", "2")])


def test_no_test_cases_raises(double):
    with pytest.raises(ValueError):
        evaluate_submission(double, [])


def test_bad_timeout_raises(double):
    with pytest.raises(ValueError):
        evaluate_submission(double, [case("1\n", "2")], timeout=0)


def test_wrong_answer_explains_the_difference(tmp_path):
    p = tmp_path / "labels.py"
    p.write_text('print("AVERAGE:\\u00a0150.00")', encoding="utf-8")   # NBSP after the colon
    res = evaluate_submission(p, [case("", "AVERAGE: 150.00")])
    assert res[0]["verdict"] is Verdict.WRONG_ANSWER
    assert "\\xa0" in res[0]["execution"]["diff_hint"]


def test_correct_answer_has_no_diff_hint(double):
    res = evaluate_submission(double, [case("2\n", "4")])
    assert res[0]["execution"]["diff_hint"] is None