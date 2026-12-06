# tinysheet v2 specification

The current package implements v1: numbers, text, and formulas with `+ - * /`, unary minus, parentheses and cell references. Implement everything below. The public API stays `from tinysheet import Sheet`; you may restructure the internals freely. Standard library only.

## 1. Values

`Sheet.get(ref)` returns one of:

- `None` for an empty cell,
- a `float` for a number,
- a `str` for a text cell (the stored text, unchanged),
- a `str` error code, one of: `"#PARSE!"`, `"#NAME?"`, `"#VALUE!"`, `"#DIV/0!"`, `"#REF!"`, `"#CYCLE!"`.

`set` never raises because of a formula's content, and `get` never raises because of a formula: every formula problem becomes an error code.

A reference to an empty cell used as a value is `0.0`. A formula that is just a reference to a text cell (`=A1`) evaluates to that text.

## 2. Formula language

Operators, lowest to highest precedence:

1. comparisons `<  >  <=  >=  =  <>` (left-associative; result is `1.0` for true, `0.0` for false)
2. `+  -`
3. `*  /`
4. unary `-`

Other elements: numbers (`1`, `1.5`, `.5`), parentheses, cell references (`A1`..`ZZ` columns, rows from 1, case-insensitive), ranges (`A1:B3`, corners in any order), function calls `NAME(arg, arg, ...)` with case-insensitive names, and the literal token `#REF!`. Whitespace is allowed between tokens.

## 3. Errors

- A formula that does not follow the grammar evaluates to `#PARSE!`.
- A function name that is not defined below gives `#NAME?`, without evaluating its arguments. A bare word that is not a valid cell reference and is not followed by `(` (for example `=FOO+1`) also gives `#NAME?`.
- Division by zero gives `#DIV/0!`.
- The token `#REF!` evaluates to `#REF!`.
- Binary operators (arithmetic and comparisons): if the left operand is an error, the result is that error; otherwise if the right operand is an error, the result is that error; otherwise if either operand is text, the result is `#VALUE!`.
- Unary minus: an error operand gives that error; a text operand gives `#VALUE!`.
- A range used anywhere other than as an argument of an aggregate function (section 4) evaluates to `#VALUE!`.

## 4. Functions

Aggregate functions: `SUM`, `AVG`, `MIN`, `MAX`, `COUNT`. They take one or more arguments; zero arguments gives `#VALUE!`. Arguments are processed left to right:

- A range argument contributes its cells in row-major order (top row first, left to right within a row). Empty cells and text cells are skipped. A cell holding an error makes the whole function return that error.
- A plain cell reference argument (`A1`) behaves like a one-cell range.
- Any other expression is evaluated: an error makes the function return that error, text gives `#VALUE!`, a number is included.

The first error met in this order is the result. Otherwise, over the collected numbers: `SUM` is the sum (0 if none), `COUNT` is how many, `AVG` is the mean (`#DIV/0!` if none), `MIN` / `MAX` are the smallest / largest (`0.0` if none).

Scalar functions. A wrong number of arguments gives `#VALUE!`. A range passed as an argument evaluates to `#VALUE!`.

- `ABS(x)`.
- `ROUND(x, n)`: rounds `x` to `n` decimal places, with halves rounded away from zero (`ROUND(2.5, 0)` is `3`, `ROUND(-2.5, 0)` is `-3`). `n` may be negative (`ROUND(1234.5, -2)` is `1200`). A non-integer `n` gives `#VALUE!`. Text arguments give `#VALUE!`, error arguments give that error.
- `IF(cond, a, b)`: `cond` must be a number (an error gives that error, text gives `#VALUE!`). If `cond` is non-zero the result is the value of `a`, otherwise the value of `b`. Only the chosen branch is evaluated, so `IF(1, 5, 1/0)` is `5`. The chosen branch's value is returned as is, so it may be text.

## 5. Cycles

A cell depends on every cell referenced anywhere in its formula text, including every cell inside its ranges and including references in `IF` branches that are not taken. If a cell is part of a dependency cycle (including a cell that references itself), or depends directly or indirectly on a cell that is part of a cycle, its value is `#CYCLE!`. This takes priority over any other result. Cells not connected to a cycle are unaffected, and changing a cell so that the cycle disappears restores normal values.

## 6. Scale

- A dependency chain 20,000 cells long (`A2 = A1+1`, `A3 = A2+1`, ...) must evaluate correctly.
- Shared sub-results must not be recomputed exponentially: with `B1 = 1` and `Bk = B(k-1) + B(k-1)` for k up to 200, `get("B200")` must return promptly.

## 7. Row operations

`Sheet.insert_row(n)` inserts an empty row before row `n`: cells in rows >= `n` move down one row.

`Sheet.delete_row(n)` removes row `n`: its cells are discarded and cells in rows > `n` move up one row.

Both rewrite the stored text of every formula in the sheet so that references keep pointing at the same cells:

- Insert: a reference to row r >= n becomes row r+1. Range endpoints are adjusted the same way, each independently.
- Delete: a single reference to row r > n becomes r-1; a single reference to row n is replaced by the token `#REF!`.
- Delete, ranges: an endpoint in a row > n moves up one row. An endpoint exactly on row n stays on row n if it is the endpoint with the smaller row number, and becomes row n-1 if it is the endpoint with the larger row number. If both endpoints are on row n, the whole range (both endpoints and the colon) is replaced by the token `#REF!`.

When rewriting, every cell reference token in every formula is written in upper case (`a1` becomes `A1`), and every other character of the formula text is preserved exactly, including spacing and the case of function names. Formulas that evaluate to `#PARSE!` are left unchanged. `Sheet.raw(ref)` returns the rewritten text.

## 8. CSV export

`Sheet.to_csv()` returns a string. Rows run from 1 to the last row containing a non-empty cell, columns from A to the last column containing a non-empty cell. Each row is one line ending with `\n`, using standard CSV quoting (as Python's `csv` module does by default). An empty sheet returns `""`.

- Empty cell: empty field.
- Number: if it is integer-valued, written without a decimal point (`3`); otherwise formatted with `"%.10g"` (so `0.1+0.2` is written `0.3`).
- Text and error codes: written as is.
