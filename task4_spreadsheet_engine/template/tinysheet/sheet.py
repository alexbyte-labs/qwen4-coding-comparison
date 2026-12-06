"""The Sheet class."""
import re

from .parser import parse
from .refs import parse_ref

_NUMBER = re.compile(r"^[+-]?(\d+(\.\d*)?|\.\d+)$")


class Sheet:
    """A grid of cells holding numbers, text, or formulas."""

    def __init__(self):
        self._cells = {}

    def set(self, ref, raw):
        """Store `raw` (a string) in cell `ref`. None or a blank string clears the cell."""
        pos = parse_ref(ref)
        if raw is None or raw.strip() == "":
            self._cells.pop(pos, None)
        else:
            self._cells[pos] = raw

    def raw(self, ref):
        """Return the stored text of cell `ref`, or None if it is empty."""
        return self._cells.get(parse_ref(ref))

    def get(self, ref):
        """Return the value of cell `ref`: a float, a text string, or None if empty."""
        return self._value(parse_ref(ref))

    def _value(self, pos):
        raw = self._cells.get(pos)
        if raw is None:
            return None
        text = raw.strip()
        if text.startswith("="):
            return self._eval(parse(text[1:]))
        if _NUMBER.match(text):
            return float(text)
        return raw

    def _eval(self, node):
        kind = node[0]
        if kind == "num":
            return node[1]
        if kind == "ref":
            value = self._value(node[1])
            return 0.0 if value is None else value
        if kind == "neg":
            return -self._eval(node[1])
        op, left, right = node[1], self._eval(node[2]), self._eval(node[3])
        if op == "+":
            return left + right
        if op == "-":
            return left - right
        if op == "*":
            return left * right
        return left / right
