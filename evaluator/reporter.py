from evaluator.verdicts import Verdict

# Keep reports (and CI logs) readable even if a submission prints a lot.
# Verdicts are decided on the full output; this only limits what is shown.
MAX_REPORT_CHARS = 10_000


def _clip(text, limit=MAX_REPORT_CHARS):
    if text is None or len(text) <= limit:
        return text
    return text[:limit] + f"\n... [truncated {len(text) - limit} more characters]"


def generate_report(execution_results):
    total_tests = len(execution_results)

    passed = sum(
        1
        for result in execution_results
        if result["verdict"] is Verdict.ACCEPTED
    )

    # Tests the evaluator itself could not run (not the student's fault).
    internal_errors = sum(
        1
        for result in execution_results
        if result["verdict"] is Verdict.INTERNAL_ERROR
    )

    failed = total_tests - passed

    score = (
        round((passed / total_tests) * 100, 2)
        if total_tests > 0
        else 0.0
    )

    test_results = []

    for result in execution_results:
        test_case = result["test_case"]
        execution = result["execution"]
        verdict = result["verdict"]

        entry = {
            "name": test_case.name,
            "verdict": verdict.value,
            "expected_output": test_case.expected_output,
            "actual_output": _clip(execution["stdout"]),
            "returncode": execution["returncode"],
            "timed_out": execution["timed_out"],
            "stderr": _clip(execution["stderr"])
        }

        # Optional fields, only present when there is something to say.
        if execution.get("diff_hint"):
            entry["diff_hint"] = execution["diff_hint"]
        if execution.get("error"):
            entry["error"] = execution["error"]
        if execution.get("output_truncated"):
            entry["output_truncated"] = True

        test_results.append(entry)

    return {
        "total_tests": total_tests,
        "passed": passed,
        "failed": failed,
        "internal_errors": internal_errors,
        "score": score,
        "results": test_results
    }


def generate_assignment_report(question_reports):
    """Summarize the question reports present for this evaluation run."""
    questions = []
    total_tests = 0
    passed = 0
    errors = 0
    internal_errors = 0

    for report in question_reports:
        question = {
            "question_id": report.get("question_id"),
            "question": report.get("question"),
            "score": report.get("score", 0.0),
            "passed": report.get("passed", 0),
            "total_tests": report.get("total_tests", 0),
            "internal_errors": report.get("internal_errors", 0),
            "status": report.get("status", "evaluated")
        }
        questions.append(question)
        if question["status"] == "error":
            errors += 1
        total_tests += question["total_tests"]
        passed += question["passed"]
        internal_errors += question["internal_errors"]

    return {
        "assignment_id": (question_reports[0].get("assignment_id")
                          if question_reports else None),
        "questions_submitted": len(questions),
        "questions_evaluated": len(questions) - errors,
        "question_errors": errors,
        "total_tests": total_tests,
        "passed": passed,
        "failed": total_tests - passed,
        "internal_errors": internal_errors,
        "score": round((passed / total_tests) * 100, 2) if total_tests else 0.0,
        "questions": questions
    }