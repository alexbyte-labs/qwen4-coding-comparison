"""Recursive-descent formula parser.

AST nodes are tuples:
    ("num", float)
    ("ref", (col, row))
    ("neg", node)
    ("bin", op, left, right)   with op in "+-*/"
"""
from .tokenizer import FormulaError, tokenize

__all__ = ["FormulaError", "parse"]


class _Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.i = 0

    def peek(self):
        return self.tokens[self.i] if self.i < len(self.tokens) else (None, None)

    def take(self):
        tok = self.peek()
        self.i += 1
        return tok

    def expr(self):
        node = self.term()
        while self.peek() in (("op", "+"), ("op", "-")):
            op = self.take()[1]
            node = ("bin", op, node, self.term())
        return node

    def term(self):
        node = self.unary()
        while self.peek() in (("op", "*"), ("op", "/")):
            op = self.take()[1]
            node = ("bin", op, node, self.unary())
        return node

    def unary(self):
        if self.peek() == ("op", "-"):
            self.take()
            return ("neg", self.unary())
        return self.primary()

    def primary(self):
        kind, value = self.take()
        if kind == "num":
            return ("num", value)
        if kind == "ref":
            return ("ref", value)
        if kind == "lp":
            node = self.expr()
            if self.take()[0] != "rp":
                raise FormulaError("expected ')'")
            return node
        raise FormulaError("unexpected token")


def parse(text):
    """Parse formula text (without the leading '=') into an AST."""
    parser = _Parser(tokenize(text))
    node = parser.expr()
    if parser.i != len(parser.tokens):
        raise FormulaError("unexpected trailing input")
    return node
