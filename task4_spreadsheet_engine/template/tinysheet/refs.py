"""Cell reference helpers. Columns are A..ZZ, rows start at 1."""
import re

_REF = re.compile(r"^([A-Za-z]{1,2})([1-9][0-9]*)$")


def col_to_index(letters):
    """'A' -> 1, 'Z' -> 26, 'AA' -> 27."""
    n = 0
    for ch in letters.upper():
        n = n * 26 + (ord(ch) - 64)
    return n


def index_to_col(n):
    """1 -> 'A', 27 -> 'AA'."""
    letters = ""
    while n:
        n, rem = divmod(n - 1, 26)
        letters = chr(65 + rem) + letters
    return letters


def parse_ref(text):
    """'b3' -> (2, 3). Raises ValueError for anything that is not a cell reference."""
    m = _REF.match(text.strip())
    if not m:
        raise ValueError(f"invalid cell reference: {text!r}")
    return col_to_index(m.group(1)), int(m.group(2))


def format_ref(col, row):
    """(2, 3) -> 'B3'."""
    return f"{index_to_col(col)}{row}"
