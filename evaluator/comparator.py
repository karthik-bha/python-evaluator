def _normalize(text: str) -> str:
    """Ignore line-ending style, trailing spaces on each line, and
    leading/trailing blank space around the whole output."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return "\n".join(line.rstrip() for line in text.strip().split("\n"))


def compare_output(actual_output: str, expected_output: str) -> bool:
    return _normalize(actual_output) == _normalize(expected_output)


def _show(line):
    # ascii() makes invisible characters visible: '\xa0' (non-breaking space),
    # '\t', '\u200b' (zero-width space), and so on.
    return "<missing line>" if line is None else ascii(line)


def describe_difference(actual_output: str, expected_output: str):
    """Return None if the outputs match, otherwise a one-line description of
    the first differing line with invisible characters escaped."""
    actual = _normalize(actual_output).split("\n")
    expected = _normalize(expected_output).split("\n")
    for i in range(max(len(actual), len(expected))):
        a = actual[i] if i < len(actual) else None
        e = expected[i] if i < len(expected) else None
        if a != e:
            return f"line {i + 1}: expected {_show(e)}, got {_show(a)}"
    return None
