"""Formula tokenizer."""
import re

from .refs import parse_ref

_TOKEN = re.compile(r"\s*(?:(?P<num>\d+\.\d*|\.\d+|\d+)|(?P<ref>[A-Za-z]{1,2}[1-9][0-9]*)|(?P<op>[-+*/])|(?P<lp>\()|(?P<rp>\)))")


class FormulaError(Exception):
    """Raised for a formula that cannot be parsed."""


def tokenize(text):
    """Split formula text (without the leading '=') into (kind, value) tokens."""
    tokens = []
    pos = 0
    while pos < len(text):
        if text[pos:].strip() == "":
            break
        m = _TOKEN.match(text, pos)
        if not m:
            raise FormulaError(f"unexpected character at {pos}: {text[pos:pos + 10]!r}")
        kind = m.lastgroup
        value = m.group(kind)
        if kind == "num":
            value = float(value)
        elif kind == "ref":
            value = parse_ref(value)
        tokens.append((kind, value))
        pos = m.end()
    return tokens
