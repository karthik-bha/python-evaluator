"""Run a submitted Python file in a subprocess and report what happened.

run_program() never raises for problems caused by the submission or the
environment. Everything that can go wrong comes back in the returned dict:

    returncode        int or None (None on timeout / failure to start)
    stdout, stderr    str (decoded as UTF-8 with replacement, capped in size)
    timed_out         bool
    error             None, or a message when the *evaluator* could not run
                      the submission (missing file, cannot spawn, I/O error)
    output_truncated  True if stdout or stderr hit MAX_OUTPUT_BYTES
    duration          wall-clock seconds
"""
import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

MAX_OUTPUT_BYTES = 1_000_000      # cap per stream (stdout / stderr)
DEFAULT_MEMORY_LIMIT_MB = 512     # enforced on Linux/macOS only; None disables

_SEEDED_RUNNER = (
    "import os, random, runpy, sys; "
    "random.seed(int(sys.argv[1])); "
    "script_path = sys.argv[2]; "
    "sys.path.insert(0, os.path.dirname(os.path.abspath(script_path))); "
    "sys.argv = [script_path]; "
    "runpy.run_path(script_path, run_name='__main__')"
)


def _result(returncode=None, stdout="", stderr="", timed_out=False,
            error=None, output_truncated=False, duration=0.0):
    return {
        "returncode": returncode,
        "stdout": stdout,
        "stderr": stderr or (error or ""),
        "timed_out": timed_out,
        "error": error,
        "output_truncated": output_truncated,
        "duration": duration,
    }


def _decode(data: bytes) -> str:
    # Bad bytes must never crash the evaluator. Newlines are normalised the
    # same way text=True used to (so Windows "\r\n" becomes "\n").
    text = data.decode("utf-8", errors="replace")
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _read_capped(f):
    f.seek(0, os.SEEK_END)
    size = f.tell()
    f.seek(0)
    return _decode(f.read(MAX_OUTPUT_BYTES)), size > MAX_OUTPUT_BYTES


def _make_preexec(memory_limit_mb):
    """Resource limits applied inside the child before it starts (POSIX)."""
    def apply_limits():
        if sys.platform == "win32":
            return
        import resource
        # A file larger than this makes writes fail with EFBIG, so an
        # infinite print loop cannot fill the disk.
        cap = MAX_OUTPUT_BYTES + 4096
        try:
            resource.setrlimit(resource.RLIMIT_FSIZE, (cap, cap))
        except (ValueError, OSError):
            pass
        if memory_limit_mb:
            limit = int(memory_limit_mb) * 1024 * 1024
            try:
                resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
            except (ValueError, OSError):
                pass
    return apply_limits


def _kill_tree(proc):
    """Kill the process and anything it spawned."""
    try:
        if sys.platform == "win32":
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                capture_output=True, timeout=5,
            )
        else:
            os.killpg(proc.pid, signal.SIGKILL)   # own session, so pgid == pid
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        proc.kill()
    except OSError:
        pass


def run_program(file_path, input_data, timeout: float = 2.0, random_seed=None,
                memory_limit_mb=DEFAULT_MEMORY_LIMIT_MB):
    path = Path(file_path)
    if not path.is_file():
        return _result(error=f"Submission file not found: {path}")

    command = [sys.executable, str(path)]
    if random_seed is not None:
        try:
            seed = int(random_seed)
        except (TypeError, ValueError):
            return _result(error=f"Invalid random_seed: {random_seed!r}")
        command = [sys.executable, "-c", _SEEDED_RUNNER, str(seed), str(path)]

    # Always give the child a real stdin. With input=None it would inherit
    # ours and input() could block until the timeout.
    if input_data is None:
        input_data = ""
    if isinstance(input_data, bytes):
        stdin_bytes = input_data
    else:
        stdin_bytes = str(input_data).encode("utf-8", errors="replace")

    env = {
        **os.environ,
        "PYTHONUTF8": "1",
        "PYTHONIOENCODING": "utf-8",
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    popen_kwargs: dict[str, Any] = {"env": env}
    if sys.platform != "win32":
        popen_kwargs["start_new_session"] = True      # lets us kill the whole tree
        popen_kwargs["preexec_fn"] = _make_preexec(memory_limit_mb)

    started = time.monotonic()
    try:
        # Temp files instead of pipes: no pipe-buffer deadlocks, no
        # unbounded memory growth, nothing to hang on after a kill.
        with tempfile.TemporaryFile() as stdin_f, \
                tempfile.TemporaryFile() as stdout_f, \
                tempfile.TemporaryFile() as stderr_f:
            stdin_f.write(stdin_bytes)
            stdin_f.flush()
            stdin_f.seek(0)

            try:
                proc = subprocess.Popen(
                    command, stdin=stdin_f, stdout=stdout_f, stderr=stderr_f,
                    **popen_kwargs,
                )
            except (OSError, ValueError, subprocess.SubprocessError) as exc:
                return _result(error=f"Could not start submission: {exc}")

            timed_out = False
            try:
                proc.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
            finally:
                # Also covers Ctrl+C / unexpected errors: never leave a
                # student process running behind us.
                if proc.poll() is None:
                    _kill_tree(proc)
                    try:
                        proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        pass

            duration = time.monotonic() - started
            stdout, out_cut = _read_capped(stdout_f)
            stderr, err_cut = _read_capped(stderr_f)
    except OSError as exc:
        return _result(error=f"I/O error while running submission: {exc}",
                       duration=time.monotonic() - started)

    return _result(
        returncode=None if timed_out else proc.returncode,
        stdout=stdout,
        stderr=stderr,
        timed_out=timed_out,
        output_truncated=out_cut or err_cut,
        duration=duration,
    )