import os
import textwrap

import pytest

from evaluator.runner import MAX_OUTPUT_BYTES, run_program

posix_only = pytest.mark.skipif(os.name != "posix", reason="needs POSIX resource limits")


def run(path, input_data: str | None = "", **kwargs):
    # Generous default: the first Python start-up on Windows (antivirus,
    # cold disk cache) can take longer than the runner's 2s default.
    kwargs.setdefault("timeout", 10)
    return run_program(path, input_data, **kwargs)


def write(tmp_path, code, name="sub.py"):
    path = tmp_path / name
    path.write_text(textwrap.dedent(code), encoding="utf-8")
    return path


def test_reads_stdin_and_prints(tmp_path):
    p = write(tmp_path, "print(int(input()) + int(input()))")
    r = run(p, "4\n5\n")
    assert r["stdout"] == "9\n"
    assert r["returncode"] == 0
    assert not r["timed_out"] and r["error"] is None


def test_crash_reports_traceback(tmp_path):
    p = write(tmp_path, "raise ValueError('boom')")
    r = run(p, "")
    assert r["returncode"] == 1
    assert "ValueError: boom" in r["stderr"]


def test_timeout(tmp_path):
    p = write(tmp_path, "while True:\n    pass")
    r = run(p, "", timeout=0.5)
    assert r["timed_out"] is True
    assert r["returncode"] is None
    assert r["duration"] < 5


def test_non_utf8_output_does_not_crash(tmp_path):
    p = write(tmp_path, "import sys; sys.stdout.buffer.write(b'ok \\xff\\xfe\\n')")
    r = run(p, "")
    assert r["returncode"] == 0
    assert r["stdout"].startswith("ok ")


def test_crlf_is_normalised(tmp_path):
    p = write(tmp_path, "import sys; sys.stdout.buffer.write(b'a\\r\\nb\\r\\n')")
    assert run(p, "")["stdout"] == "a\nb\n"


def test_none_input_does_not_hang(tmp_path):
    p = write(tmp_path, "input()")
    r = run(p, None, timeout=5)
    assert not r["timed_out"]
    assert "EOFError" in r["stderr"]


def test_missing_file(tmp_path):
    r = run(tmp_path / "nope.py", "")
    assert r["error"] and "not found" in r["error"]
    assert r["returncode"] is None and not r["timed_out"]


def test_bad_random_seed(tmp_path):
    p = write(tmp_path, "print(1)")
    assert "random_seed" in run(p, "", random_seed="abc")["error"]


def test_random_seed_is_deterministic(tmp_path):
    p = write(tmp_path, "import random; print(random.randint(0, 10**9))")
    runs = [run(p, "", random_seed=seed) for seed in (7, 7, 8)]
    for r in runs:
        assert r["returncode"] == 0 and not r["timed_out"], r   # shows stderr/duration if not
    a, b, c = (r["stdout"] for r in runs)
    assert a == b and a != c


def test_output_flood_is_capped(tmp_path):
    p = write(tmp_path, "while True:\n    print('x' * 100)")
    r = run(p, "", timeout=3)
    assert r["output_truncated"] is True
    assert len(r["stdout"].encode()) <= MAX_OUTPUT_BYTES


@posix_only
def test_memory_hog_is_stopped(tmp_path):
    p = write(tmp_path, """
        b = bytearray()
        while True:
            b.extend(bytes(10**7))
    """)
    r = run(p, "", timeout=5, memory_limit_mb=256)
    assert not r["timed_out"]
    assert "MemoryError" in r["stderr"]