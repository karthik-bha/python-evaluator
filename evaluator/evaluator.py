"""Run one submission against its test cases and collect per-test results.

A failure in one test case (bad test data, comparator bug, runner problem)
is logged and recorded as Verdict.INTERNAL_ERROR for that test only. The
remaining tests still run and the report still gets written.
"""
import logging
from pathlib import Path

from evaluator.comparator import compare_output, describe_difference
from evaluator.runner import run_program
from evaluator.verdicts import Verdict, determine_verdict

logger = logging.getLogger(__name__)


def _failed_execution(message):
    return {
        "returncode": None,
        "stdout": "",
        "stderr": message,
        "timed_out": False,
        "error": message,
        "output_truncated": False,
        "duration": 0.0,
        "diff_hint": None,
    }


def _evaluate_one(file_path, test_case, timeout):
    output = run_program(
        file_path,
        test_case.input_data,
        timeout=timeout,
        random_seed=getattr(test_case, "random_seed", None),
    )

    # If the runner reported an error, returncode is None, so the compare
    # below is skipped and determine_verdict() returns INTERNAL_ERROR.
    is_correct = (
        output["returncode"] == 0
        and not output["timed_out"]
        and not output["output_truncated"]
        and compare_output(output["stdout"], test_case.expected_output)
    )
    verdict = determine_verdict(output, is_correct)

    # For wrong answers, say exactly which line differs (invisible
    # characters escaped) so "looks identical but fails" is diagnosable.
    output["diff_hint"] = (
        describe_difference(output["stdout"], test_case.expected_output)
        if verdict is Verdict.WRONG_ANSWER
        else None
    )
    return output, verdict


def evaluate_submission(file_path, test_cases, timeout: float = 2.0):
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(f"Submission not found: {path}")

    test_cases = list(test_cases or [])
    if not test_cases:
        raise ValueError("No test cases to run")

    if timeout is None or timeout <= 0:
        raise ValueError(f"timeout must be a positive number, got {timeout!r}")

    execution_results = []

    for test_case in test_cases:
        try:
            execution, verdict = _evaluate_one(path, test_case, timeout)
        except Exception as exc:  # noqa: BLE001 - one bad test must not sink the rest
            name = getattr(test_case, "name", "<unnamed>")
            logger.exception("Internal error on test %r for %s", name, path)
            execution = _failed_execution(f"{type(exc).__name__}: {exc}")
            verdict = Verdict.INTERNAL_ERROR

        execution_results.append({
            "test_case": test_case,
            "execution": execution,
            "verdict": verdict,
        })

    return execution_results