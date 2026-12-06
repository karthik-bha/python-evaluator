import json
from types import SimpleNamespace

from evaluator.evaluator import evaluate_submission
from evaluator.reporter import (
    MAX_REPORT_CHARS,
    generate_assignment_report,
    generate_report,
)


def case(inp, exp, name="t"):
    return SimpleNamespace(name=name, input_data=inp, expected_output=exp, random_seed=None)


def script(tmp_path, code, name="sub.py"):
    p = tmp_path / name
    p.write_text(code, encoding="utf-8")
    return p


def test_report_end_to_end(tmp_path):
    p = script(tmp_path, "print(int(input()) * 2)")
    results = evaluate_submission(p, [case("2\n", "4"), case("2\n", "5"), case("x\n", "0")])
    report = generate_report(results)

    json.dumps(report)  # nothing non-serialisable (e.g. enums) may leak through
    assert [r["verdict"] for r in report["results"]] == ["AC", "WA", "RE"]
    assert (report["passed"], report["failed"], report["internal_errors"]) == (1, 2, 0)
    assert report["score"] == 33.33
    assert "diff_hint" not in report["results"][0]
    assert report["results"][1]["diff_hint"] == "line 1: expected '5', got '4'"


def test_internal_errors_are_counted_and_explained(tmp_path):
    p = script(tmp_path, "print(int(input()) * 2)")
    # e.g. a question config where expected_output was left empty
    broken = SimpleNamespace(name="broken", input_data="1\n", expected_output=None, random_seed=None)
    report = generate_report(evaluate_submission(p, [broken, case("3\n", "6")]))

    assert [r["verdict"] for r in report["results"]] == ["IE", "AC"]
    assert report["internal_errors"] == 1
    assert "AttributeError" in report["results"][0]["error"]
    assert report["results"][0]["expected_output"] is None


def test_huge_output_is_clipped_in_the_report(tmp_path):
    p = script(tmp_path, "print('x' * 50000)")
    report = generate_report(evaluate_submission(p, [case("", "x" * 50000)]))
    entry = report["results"][0]

    assert entry["verdict"] == "AC"          # verdict used the full output
    assert len(entry["actual_output"]) < MAX_REPORT_CHARS + 100
    assert "truncated" in entry["actual_output"]


def test_assignment_summary_handles_old_and_new_reports():
    summary = generate_assignment_report([
        {"assignment_id": "a", "question_id": "q1", "score": 50.0, "passed": 1,
         "total_tests": 2, "internal_errors": 1},
        # shape written by the workflow's fallback: no internal_errors key
        {"assignment_id": "a", "question_id": "q2", "score": 0.0, "passed": 0,
         "total_tests": 0, "status": "error"},
    ])
    assert summary["internal_errors"] == 1
    assert summary["question_errors"] == 1
    assert (summary["passed"], summary["total_tests"], summary["score"]) == (1, 2, 50.0)