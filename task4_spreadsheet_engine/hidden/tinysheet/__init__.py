"""Reference implementation of tinysheet v2 (grader only)."""
import csv
import io
import re
from decimal import Decimal, ROUND_HALF_UP


class Err(str):
    pass


PARSE, NAME, VALUE, DIV, REF, CYCLE = (Err(x) for x in ("#PARSE!", "#NAME?", "#VALUE!", "#DIV/0!", "#REF!", "#CYCLE!"))
_REF = re.compile(r"^([A-Za-z]{1,2})([1-9][0-9]*)$")
_NUMBER = re.compile(r"^[+-]?(\d+(\.\d*)?|\.\d+)$")
_TOKEN = re.compile(r"\s*(?:(?P<num>\d+\.\d*|\.\d+|\d+)|(?P<word>[A-Za-z][A-Za-z0-9]*)|(?P<referr>#REF!)"
                    r"|(?P<op><=|>=|<>|[-+*/<>=])|(?P<lp>\()|(?P<rp>\))|(?P<comma>,)|(?P<colon>:))")
AGG = {"SUM", "AVG", "MIN", "MAX", "COUNT"}
FUNCS = AGG | {"ABS", "ROUND", "IF"}


class FormulaError(Exception):
    pass


def col_to_index(letters):
    n = 0
    for ch in letters.upper():
        n = n * 26 + (ord(ch) - 64)
    return n


def index_to_col(n):
    s = ""
    while n:
        n, rem = divmod(n - 1, 26)
        s = chr(65 + rem) + s
    return s


def parse_ref(text):
    m = _REF.match(text.strip())
    if not m:
        raise ValueError(f"invalid cell reference: {text!r}")
    return col_to_index(m.group(1)), int(m.group(2))


def try_ref(word):
    m = _REF.match(word)
    return (col_to_index(m.group(1)), int(m.group(2))) if m else None


def tokenize(text):
    tokens, pos = [], 0
    while pos < len(text):
        if text[pos:].strip() == "":
            break
        m = _TOKEN.match(text, pos)
        if not m:
            raise FormulaError("bad character")
        kind = m.lastgroup
        tokens.append((kind, m.group(kind), m.start(kind), m.end(kind)))
        pos = m.end()
    return tokens


class _Parser:
    def __init__(self, tokens):
        self.t, self.i = tokens, 0

    def kind(self, k=0):
        j = self.i + k
        return self.t[j][0] if j < len(self.t) else None

    def val(self):
        return self.t[self.i][1] if self.i < len(self.t) else None

    def expr(self):
        node = self.add()
        while self.kind() == "op" and self.val() in ("<", ">", "<=", ">=", "=", "<>"):
            op = self.val(); self.i += 1
            node = ("bin", op, node, self.add())
        return node

    def add(self):
        node = self.mul()
        while self.kind() == "op" and self.val() in "+-":
            op = self.val(); self.i += 1
            node = ("bin", op, node, self.mul())
        return node

    def mul(self):
        node = self.unary()
        while self.kind() == "op" and self.val() in "*/":
            op = self.val(); self.i += 1
            node = ("bin", op, node, self.unary())
        return node

    def unary(self):
        if self.kind() == "op" and self.val() == "-":
            self.i += 1
            return ("neg", self.unary())
        return self.primary()

    def primary(self):
        k, v = self.kind(), self.val()
        self.i += 1
        if k == "num":
            return ("num", float(v))
        if k == "referr":
            return ("referr",)
        if k == "lp":
            node = self.expr()
            if self.kind() != "rp":
                raise FormulaError("expected )")
            self.i += 1
            return node
        if k == "word":
            if self.kind() == "lp":
                self.i += 1
                args = []
                if self.kind() == "rp":
                    self.i += 1
                    return ("call", v.upper(), args)
                while True:
                    args.append(self.expr())
                    if self.kind() == "comma":
                        self.i += 1
                        continue
                    if self.kind() == "rp":
                        self.i += 1
                        return ("call", v.upper(), args)
                    raise FormulaError("expected , or )")
            ref = try_ref(v)
            if ref is None:
                return ("nameerr",)
            if self.kind() == "colon":
                if self.kind(1) != "word":
                    raise FormulaError("bad range")
                other = try_ref(self.t[self.i + 1][1])
                if other is None or self.kind(2) == "lp":
                    raise FormulaError("bad range")
                self.i += 2
                return ("range", ref, other)
            return ("ref", ref)
        raise FormulaError("unexpected token")


def parse(text):
    p = _Parser(tokenize(text))
    node = p.expr()
    if p.i != len(p.t):
        raise FormulaError("trailing input")
    return node


def _round_half_away(x, n):
    q = Decimal(1).scaleb(-n)
    return float(Decimal(repr(x)).quantize(q, rounding=ROUND_HALF_UP))


class Sheet:
    def __init__(self):
        self._cells = {}
        self._ast = {}
        self._memo = {}
        self._depcache = {}

    # ---- storage
    def _changed(self):
        self._memo.clear()
        self._depcache.clear()

    def set(self, ref, raw):
        pos = parse_ref(ref)
        if raw is None or str(raw).strip() == "":
            self._cells.pop(pos, None)
        else:
            self._cells[pos] = str(raw)
        self._ast.pop(pos, None)
        self._changed()

    def raw(self, ref):
        return self._cells.get(parse_ref(ref))

    def get(self, ref):
        pos = parse_ref(ref)
        if pos not in self._cells:
            return None
        self._ensure(pos)
        v = self._memo[pos]
        return str(v) if isinstance(v, Err) else v

    # ---- parsing / deps
    def _formula(self, pos):
        """Return AST, PARSE, or None if the cell is not a formula."""
        text = self._cells[pos].strip()
        if not text.startswith("="):
            return None
        if pos not in self._ast:
            try:
                self._ast[pos] = parse(text[1:])
            except FormulaError:
                self._ast[pos] = PARSE
        return self._ast[pos]

    def _range_cells(self, a, b):
        c1, c2 = sorted((a[0], b[0]))
        r1, r2 = sorted((a[1], b[1]))
        if (c2 - c1 + 1) * (r2 - r1 + 1) <= len(self._cells):
            cells = [(c, r) for r in range(r1, r2 + 1) for c in range(c1, c2 + 1) if (c, r) in self._cells]
        else:
            cells = sorted((p for p in self._cells if c1 <= p[0] <= c2 and r1 <= p[1] <= r2), key=lambda p: (p[1], p[0]))
        return cells

    def _deps(self, pos):
        if pos in self._depcache:
            return self._depcache[pos]
        out = set()
        ast = self._formula(pos)
        if ast is not None and ast is not PARSE:
            stack = [ast]
            while stack:
                node = stack.pop()
                k = node[0]
                if k == "ref":
                    if node[1] in self._cells:
                        out.add(node[1])
                elif k == "range":
                    out.update(self._range_cells(node[1], node[2]))
                elif k == "neg":
                    stack.append(node[1])
                elif k == "bin":
                    stack.extend((node[2], node[3]))
                elif k == "call":
                    stack.extend(node[2])
        self._depcache[pos] = out
        return out

    # ---- evaluation (iterative Tarjan SCC, dependencies first)
    def _ensure(self, root):
        if root in self._memo:
            return
        index, low, on, stack = {root: 0}, {root: 0}, {root}, [root]
        counter = 1
        work = [(root, iter(self._deps(root)))]
        while work:
            node, it = work[-1]
            pushed = False
            for d in it:
                if d in self._memo:
                    continue
                if d not in index:
                    index[d] = low[d] = counter
                    counter += 1
                    stack.append(d)
                    on.add(d)
                    work.append((d, iter(self._deps(d))))
                    pushed = True
                    break
                if d in on:
                    low[node] = min(low[node], index[d])
            if pushed:
                continue
            work.pop()
            if work:
                parent = work[-1][0]
                low[parent] = min(low[parent], low[node])
            if low[node] == index[node]:
                comp = []
                while True:
                    w = stack.pop()
                    on.discard(w)
                    comp.append(w)
                    if w == node:
                        break
                cyclic = len(comp) > 1 or node in self._deps(node)
                if not cyclic:
                    cyclic = any(self._memo.get(d) == CYCLE and isinstance(self._memo.get(d), Err) for d in self._deps(node))
                if cyclic:
                    for w in comp:
                        self._memo[w] = CYCLE
                else:
                    self._memo[node] = self._eval_cell(node)

    def _eval_cell(self, pos):
        raw = self._cells[pos]
        ast = self._formula(pos)
        if ast is None:
            return float(raw.strip()) if _NUMBER.match(raw.strip()) else raw
        if ast is PARSE:
            return PARSE
        return self._eval(ast)

    def _cell_value(self, pos):
        if pos not in self._cells:
            return None
        self._ensure(pos)
        return self._memo[pos]

    def _eval(self, node):
        k = node[0]
        if k == "num":
            return node[1]
        if k == "ref":
            v = self._cell_value(node[1])
            return 0.0 if v is None else v
        if k == "referr":
            return REF
        if k == "nameerr":
            return NAME
        if k == "range":
            return VALUE
        if k == "neg":
            v = self._eval(node[1])
            if isinstance(v, Err):
                return v
            return VALUE if isinstance(v, str) else -v
        if k == "bin":
            op = node[1]
            left = self._eval(node[2])
            if isinstance(left, Err):
                return left
            right = self._eval(node[3])
            if isinstance(right, Err):
                return right
            if isinstance(left, str) or isinstance(right, str):
                return VALUE
            if op == "+": return left + right
            if op == "-": return left - right
            if op == "*": return left * right
            if op == "/": return DIV if right == 0 else left / right
            res = {"<": left < right, ">": left > right, "<=": left <= right, ">=": left >= right,
                   "=": left == right, "<>": left != right}[op]
            return 1.0 if res else 0.0
        name, args = node[1], node[2]
        if name not in FUNCS:
            return NAME
        if name in AGG:
            if not args:
                return VALUE
            nums = []
            for a in args:
                if a[0] in ("range", "ref"):
                    cells = self._range_cells(a[1], a[2]) if a[0] == "range" else [a[1]]
                    for p in cells:
                        v = self._cell_value(p)
                        if isinstance(v, Err):
                            return v
                        if isinstance(v, float):
                            nums.append(v)
                else:
                    v = self._eval(a)
                    if isinstance(v, Err):
                        return v
                    if isinstance(v, str):
                        return VALUE
                    nums.append(v)
            if name == "SUM": return float(sum(nums))
            if name == "COUNT": return float(len(nums))
            if name == "AVG": return sum(nums) / len(nums) if nums else DIV
            if name == "MIN": return min(nums) if nums else 0.0
            return max(nums) if nums else 0.0
        if name == "IF":
            if len(args) != 3:
                return VALUE
            c = self._eval(args[0])
            if isinstance(c, Err):
                return c
            if isinstance(c, str):
                return VALUE
            return self._eval(args[1] if c != 0 else args[2])
        want = 1 if name == "ABS" else 2
        if len(args) != want:
            return VALUE
        vals = []
        for a in args:
            v = self._eval(a)
            if isinstance(v, Err):
                return v
            vals.append(v)
        if any(isinstance(v, str) for v in vals):
            return VALUE
        if name == "ABS":
            return abs(vals[0])
        if vals[1] != int(vals[1]):
            return VALUE
        return _round_half_away(vals[0], int(vals[1]))

    # ---- row operations
    def _rewrite(self, n, delete):
        def fmt(ref):
            return f"{index_to_col(ref[0])}{ref[1]}"

        for pos in list(self._cells):
            ast = self._formula(pos)
            if ast is None or ast is PARSE:
                continue
            raw = self._cells[pos]
            eq = raw.index("=") + 1
            body = raw[eq:]
            toks = tokenize(body)
            out, last, i = [], 0, 0
            while i < len(toks):
                kind, val, s, e = toks[i]
                nxt = toks[i + 1][0] if i + 1 < len(toks) else None
                ref = try_ref(val) if kind == "word" and nxt != "lp" else None
                if ref is None:
                    i += 1
                    continue
                if nxt == "colon":
                    _, val2, s2, e2 = toks[i + 2]
                    ref2 = try_ref(val2)
                    r1, r2 = ref[1], ref2[1]
                    if delete:
                        if r1 == n and r2 == n:
                            out.append(body[last:s] + "#REF!")
                            last = e2
                            i += 3
                            continue
                        def adj(r, other):
                            if r > n: return r - 1
                            if r == n: return n if r < other else n - 1
                            return r
                        n1, n2 = adj(r1, r2), adj(r2, r1)
                    else:
                        n1, n2 = (r1 + 1 if r1 >= n else r1), (r2 + 1 if r2 >= n else r2)
                    out.append(body[last:s] + fmt((ref[0], n1)) + body[e:s2] + fmt((ref2[0], n2)))
                    last = e2
                    i += 3
                    continue
                r = ref[1]
                if delete:
                    text = "#REF!" if r == n else fmt((ref[0], r - 1 if r > n else r))
                else:
                    text = fmt((ref[0], r + 1 if r >= n else r))
                out.append(body[last:s] + text)
                last = e
                i += 1
            out.append(body[last:])
            self._cells[pos] = raw[:eq] + "".join(out)

    def insert_row(self, n):
        self._rewrite(n, delete=False)
        self._cells = {((c, r + 1) if r >= n else (c, r)): v for (c, r), v in self._cells.items()}
        self._ast.clear()
        self._changed()

    def delete_row(self, n):
        self._rewrite(n, delete=True)
        self._cells = {((c, r - 1) if r > n else (c, r)): v for (c, r), v in self._cells.items() if r != n}
        self._ast.clear()
        self._changed()

    # ---- export
    def to_csv(self):
        if not self._cells:
            return ""
        max_c = max(c for c, _ in self._cells)
        max_r = max(r for _, r in self._cells)
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\n")
        for r in range(1, max_r + 1):
            row = []
            for c in range(1, max_c + 1):
                v = self.get(f"{index_to_col(c)}{r}")
                if v is None:
                    row.append("")
                elif isinstance(v, float):
                    row.append(str(int(v)) if v == int(v) and abs(v) < 1e15 else "%.10g" % v)
                else:
                    row.append(v)
            w.writerow(row)
        return buf.getvalue()
