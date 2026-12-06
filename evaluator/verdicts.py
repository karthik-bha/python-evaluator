from enum import Enum


class Verdict(Enum):
    ACCEPTED = "AC"
    WRONG_ANSWER = "WA"
    RUNTIME_ERROR = "RE"
    TIME_LIMIT_EXCEEDED = "TLE"
    INTERNAL_ERROR = "IE"


def determine_verdict(output, is_correct):
    # The evaluator could not run the submission at all: not the student's fault.
    if output.get("error"):
        return Verdict.INTERNAL_ERROR

    if output["timed_out"]:
        return Verdict.TIME_LIMIT_EXCEEDED

    # Also covers returncode None (nothing ran to completion).
    if output["returncode"] != 0:
        return Verdict.RUNTIME_ERROR

    if is_correct:
        return Verdict.ACCEPTED

    return Verdict.WRONG_ANSWER