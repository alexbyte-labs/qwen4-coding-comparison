import signal
import unittest
from contextlib import contextmanager

from tinysheet import Sheet


@contextmanager
def time_limit(seconds):
    def handler(signum, frame):
        raise TimeoutError(f"took longer than {seconds}s")
    old = signal.signal(signal.SIGALRM, handler)
    signal.alarm(seconds)
    try:
        yield
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old)


def sheet(**cells):
    s = Sheet()
    for ref, raw in cells.items():
        s.set(ref, raw)
    return s


class T(unittest.TestCase):
    def v(self, formula, expect, **cells):
        s = sheet(**cells)
        s.set("Z9", formula)
        with time_limit(10):
            got = s.get("Z9")
        self.assertEqual(got, expect)
        if isinstance(expect, float):
            self.assertIs(type(got), float)

    # --- 1 values / v1 behavior
    def test_a01_v1_arith(self): self.v("=1+2*3-(4-6)/2", 8.0)
    def test_a02_empty_ref_zero(self): self.v("=A1+1", 1.0)
    def test_a03_ref_to_text(self): self.v("=A1", "hello", A1="hello")
    def test_a04_ref_to_empty(self): self.v("=A1", 0.0)
    def test_a05_decimal_forms(self): self.v("=.5+1.+2.25", 3.75)
    def test_a06_whitespace(self): self.v("=  ( 1 +2 ) *  a1 ", 9.0, A1="3")
    def test_a07_recalc(self):
        s = sheet(A1="1", A2="=A1+1", A3="=SUM(A1:A2)")
        self.assertEqual(s.get("A3"), 3.0)
        s.set("A1", "10")
        self.assertEqual(s.get("A2"), 11.0)
        self.assertEqual(s.get("A3"), 21.0)
    def test_a08_unary_minus(self): self.v("=--3*-2", -6.0)

    # --- 2 comparisons
    def test_b01_lt(self): self.v("=1<2", 1.0)
    def test_b02_le(self): self.v("=2<=2", 1.0)
    def test_b03_eq(self): self.v("=2=3", 0.0)
    def test_b04_ne(self): self.v("=2<>3", 1.0)
    def test_b05_precedence(self): self.v("=1+1=2", 1.0)
    def test_b06_chain(self): self.v("=3>2>0", 1.0)
    def test_b07_ge_gt(self): self.v("=(2>=3)+(5>4)", 1.0)
    def test_b08_text_compare(self): self.v("=A1=1", "#VALUE!", A1="x")

    # --- 3 errors
    def test_c01_div0(self): self.v("=1/0", "#DIV/0!")
    def test_c02_div0_ref(self): self.v("=5/A1", "#DIV/0!")
    def test_c03_text_arith(self): self.v("=A1+1", "#VALUE!", A1="abc")
    def test_c04_parse_trailing_op(self): self.v("=1+", "#PARSE!")
    def test_c05_parse_paren(self): self.v("=(1+2", "#PARSE!")
    def test_c06_parse_two_numbers(self): self.v("=1 2", "#PARSE!")
    def test_c07_parse_bad_char(self): self.v("=1 $ 2", "#PARSE!")
    def test_c08_name_function(self): self.v("=FOO(1)", "#NAME?")
    def test_c09_name_before_args(self): self.v("=FOO(1/0)", "#NAME?")
    def test_c10_name_bare_word(self): self.v("=FOO+1", "#NAME?")
    def test_c11_left_error_wins(self): self.v("=A1+B1", "#DIV/0!", A1="=1/0", B1="=FOO(1)")
    def test_c12_right_error_beats_text(self): self.v("=A1+B1", "#DIV/0!", A1="x", B1="=1/0")
    def test_c13_neg_text(self): self.v("=-A1", "#VALUE!", A1="x")
    def test_c14_neg_error(self): self.v("=-A1", "#DIV/0!", A1="=1/0")
    def test_c15_referr_token(self): self.v("=#REF!+1", "#REF!")
    def test_c16_propagation_chain(self): self.v("=B1*2", "#DIV/0!", A1="=1/0", B1="=A1+1")
    def test_c17_range_as_scalar(self): self.v("=A1:A3+1", "#VALUE!", A1="1")
    def test_c18_parse_empty_formula(self): self.v("=", "#PARSE!")
    def test_c19_set_never_raises(self):
        s = Sheet()
        for bad in ("=)(", "=1//2", "=SUM(", "=A1:", "=,", "=1 <> <> 2"):
            s.set("A1", bad)
            self.assertEqual(s.get("A1"), "#PARSE!")

    # --- 4 functions
    def test_d01_sum_range(self): self.v("=SUM(A1:B2)", 10.0, A1="1", B1="2", A2="3", B2="4")
    def test_d02_sum_reversed(self): self.v("=SUM(B2:A1)", 10.0, A1="1", B1="2", A2="3", B2="4")
    def test_d03_sum_mixed_args(self): self.v("=SUM(A1:A2, 10, B1*2)", 18.0, A1="1", A2="3", B1="2")
    def test_d04_sum_skips_text_empty(self): self.v("=SUM(A1:A4)", 4.0, A1="1", A2="note", A4="3")
    def test_d05_sum_error_in_range(self): self.v("=SUM(A1:A3)", "#DIV/0!", A1="1", A2="=1/0")
    def test_d06_first_error_row_major(self): self.v("=SUM(A1:B2)", "#DIV/0!", B1="=1/0", A2="=FOO(1)")
    def test_d07_first_error_arg_order(self): self.v("=SUM(B1, A1:A2)", "#NAME?", A1="=1/0", B1="=FOO(1)")
    def test_d08_count(self): self.v("=COUNT(A1:A4, 7)", 3.0, A1="1", A2="note", A4="3")
    def test_d09_avg(self): self.v("=AVG(A1:A3)", 2.0, A1="1", A2="2", A3="3")
    def test_d10_avg_none(self): self.v("=AVG(A1:A3)", "#DIV/0!", A2="note")
    def test_d11_min_max(self): self.v("=MAX(A1:A3)-MIN(A1:A3)", 7.0, A1="-2", A2="5", A3="1")
    def test_d12_max_none(self): self.v("=MAX(A1:A3)", 0.0)
    def test_d13_case_insensitive(self): self.v("=sum(a1:a2)+Max(A1,a2)", 5.0, A1="1", A2="2")
    def test_d14_no_args(self): self.v("=SUM()", "#VALUE!")
    def test_d15_ref_arg_text_skipped(self): self.v("=SUM(A1, 5)", 5.0, A1="note")
    def test_d16_expr_arg_text(self): self.v("=SUM(A1+0, 5)", "#VALUE!", A1="note")
    def test_d17_abs(self): self.v("=ABS(-3.5)+ABS(2)", 5.5)
    def test_d18_abs_argcount(self): self.v("=ABS(1, 2)", "#VALUE!")
    def test_d19_abs_range(self): self.v("=ABS(A1:A2)", "#VALUE!", A1="1")
    def test_d20_round_half_up(self): self.v("=ROUND(2.5, 0)", 3.0)
    def test_d21_round_half_neg(self): self.v("=ROUND(-2.5, 0)", -3.0)
    def test_d22_round_decimals(self): self.v("=ROUND(0.125, 2)", 0.13)
    def test_d23_round_negative_n(self): self.v("=ROUND(1234.5, -2)", 1200.0)
    def test_d24_round_tens_half(self): self.v("=ROUND(25, -1)", 30.0)
    def test_d25_round_bad_n(self): self.v("=ROUND(1, 0.5)", "#VALUE!")
    def test_d26_round_error_arg(self): self.v("=ROUND(1/0, 1)", "#DIV/0!")
    def test_d27_if_true_false(self): self.v("=IF(A1>5, 10, 20)+IF(A1<5, 1, 2)", 12.0, A1="7")
    def test_d28_if_lazy(self): self.v("=IF(1, 5, 1/0)", 5.0)
    def test_d29_if_lazy_other(self): self.v("=IF(0, 1/0, 6)", 6.0)
    def test_d30_if_text_branch(self): self.v("=IF(1, A1, 0)", "yes", A1="yes")
    def test_d31_if_cond_text(self): self.v("=IF(A1, 1, 2)", "#VALUE!", A1="yes")
    def test_d32_if_cond_error(self): self.v("=IF(1/0, 1, 2)", "#DIV/0!")
    def test_d33_if_argcount(self): self.v("=IF(1, 2)", "#VALUE!")
    def test_d34_if_range_cond(self): self.v("=IF(A1:A2, 1, 2)", "#VALUE!", A1="1")
    def test_d35_nested(self): self.v("=IF(SUM(A1:A3)>=6, ROUND(AVG(A1:A3)/3, 1), -1)", 0.7, A1="1", A2="2", A3="3")
    def test_d36_if_empty_branch(self): self.v("=IF(1, A1, 5)", 0.0)

    # --- 5 cycles
    def test_e01_self(self): self.v("=Z9+1", "#CYCLE!")
    def test_e02_two_cells(self):
        s = sheet(A1="=B1+1", B1="=A1+1")
        self.assertEqual((s.get("A1"), s.get("B1")), ("#CYCLE!", "#CYCLE!"))
    def test_e03_dependent(self):
        s = sheet(A1="=B1", B1="=A1", C1="=A1+1", D1="=SUM(C1:C2)", E1="5", F1="=E1*2")
        self.assertEqual(s.get("C1"), "#CYCLE!")
        self.assertEqual(s.get("D1"), "#CYCLE!")
        self.assertEqual(s.get("F1"), 10.0)
    def test_e04_via_range(self): self.v("=SUM(Z1:Z9)", "#CYCLE!", Z1="1")
    def test_e05_untaken_branch(self): self.v("=IF(0, Z9, 5)", "#CYCLE!")
    def test_e06_priority(self):
        s = sheet(A1="=B1", B1="=A1+1/0")
        self.assertEqual((s.get("A1"), s.get("B1")), ("#CYCLE!", "#CYCLE!"))
    def test_e07_recover(self):
        s = sheet(A1="=B1+1", B1="=A1+1", C1="=A1*2")
        self.assertEqual(s.get("C1"), "#CYCLE!")
        s.set("B1", "4")
        self.assertEqual((s.get("A1"), s.get("C1")), (5.0, 10.0))
    def test_e08_long_cycle(self):
        s = Sheet()
        for i in range(1, 3001):
            s.set(f"A{i}", f"=A{i % 3000 + 1}+1")
        with time_limit(20):
            self.assertEqual(s.get("A1500"), "#CYCLE!")
    def test_e09_lazy_dependency_on_cycle(self):
        s = sheet(A1="=A1", B1="=IF(1, 5, A1)")
        self.assertEqual(s.get("B1"), "#CYCLE!")

    # --- 6 scale
    def test_f01_long_chain(self):
        s = Sheet()
        s.set("A1", "1")
        for i in range(2, 20001):
            s.set(f"A{i}", f"=A{i - 1}+1")
        with time_limit(30):
            self.assertEqual(s.get("A20000"), 20000.0)
    def test_f02_ladder(self):
        s = Sheet()
        s.set("B1", "1")
        for i in range(2, 201):
            s.set(f"B{i}", f"=B{i - 1}+B{i - 1}")
        with time_limit(10):
            self.assertEqual(s.get("B200"), float(2 ** 199))
    def test_f03_chain_then_change(self):
        s = Sheet()
        s.set("A1", "1")
        for i in range(2, 5001):
            s.set(f"A{i}", f"=A{i - 1}+1")
        with time_limit(30):
            self.assertEqual(s.get("A5000"), 5000.0)
            s.set("A1", "101")
            self.assertEqual(s.get("A5000"), 5100.0)

    # --- 7 row operations
    def base(self):
        return sheet(A1="1", A2="2", A3="3", A4="4", B1="=A1+A3", B2="=SUM(A1:A4)", B4="=A4*2", C5="=B4+a2")
    def test_g01_insert_moves_cells(self):
        s = self.base(); s.insert_row(3)
        self.assertEqual([s.get(f"A{i}") for i in range(1, 6)], [1.0, 2.0, None, 3.0, 4.0])
    def test_g02_insert_rewrites_refs(self):
        s = self.base(); s.insert_row(3)
        self.assertEqual(s.raw("B1"), "=A1+A4")
        self.assertEqual(s.raw("B5"), "=A5*2")
        self.assertEqual(s.raw("C6"), "=B5+A2")
    def test_g03_insert_expands_range(self):
        s = self.base(); s.insert_row(3)
        self.assertEqual(s.raw("B2"), "=SUM(A1:A5)")
    def test_g04_insert_values_stable(self):
        s = self.base(); s.insert_row(3)
        self.assertEqual((s.get("B1"), s.get("B2"), s.get("B5"), s.get("C6")), (4.0, 10.0, 8.0, 10.0))
    def test_g05_insert_at_top(self):
        s = self.base(); s.insert_row(1)
        self.assertEqual(s.raw("B2"), "=A2+A4")
        self.assertEqual(s.raw("B3"), "=SUM(A2:A5)")
        self.assertEqual(s.get("B3"), 10.0)
    def test_g06_insert_below_all(self):
        s = self.base(); s.insert_row(9)
        self.assertEqual(s.raw("B2"), "=SUM(A1:A4)")
        self.assertEqual(s.raw("C5"), "=B4+A2")
    def test_g07_insert_preserves_text(self):
        s = sheet(A1="= sum( a1:A3 )  +  if(B5 > 2 , b5, 0)")
        s.insert_row(2)
        self.assertEqual(s.raw("A1"), "= sum( A1:A4 )  +  if(B6 > 2 , B6, 0)")
    def test_g08_insert_parse_error_untouched(self):
        s = sheet(A1="=a5+")
        s.insert_row(2)
        self.assertEqual(s.raw("A1"), "=a5+")
    def test_g09_insert_reversed_range(self):
        s = sheet(C1="=SUM(B4:A2)")
        s.insert_row(3)
        self.assertEqual(s.raw("C1"), "=SUM(B5:A2)")
    def test_g10_delete_moves_cells(self):
        s = self.base(); s.delete_row(2)
        self.assertEqual([s.get(f"A{i}") for i in range(1, 5)], [1.0, 3.0, 4.0, None])
    def test_g11_delete_ref_becomes_referr(self):
        s = self.base(); s.delete_row(2)
        self.assertEqual(s.raw("C4"), "=B3+#REF!")
        self.assertEqual(s.get("C4"), "#REF!")
    def test_g12_delete_shifts_refs(self):
        s = self.base(); s.delete_row(2)
        self.assertEqual(s.raw("B1"), "=A1+A2")
        self.assertEqual(s.raw("B3"), "=A3*2")
        self.assertEqual((s.get("B1"), s.get("B3")), (4.0, 8.0))
    def test_g13_delete_inside_range(self):
        s = sheet(A1="1", A2="2", A3="3", A4="4", C1="=SUM(A1:A4)")
        s.delete_row(2)
        self.assertEqual(s.raw("C1"), "=SUM(A1:A3)")
        self.assertEqual(s.get("C1"), 8.0)
    def test_g14_delete_range_low_endpoint(self):
        s = sheet(A2="2", A3="3", A4="4", C1="=SUM(A2:A4)")
        s.delete_row(2)
        self.assertEqual(s.raw("C1"), "=SUM(A2:A3)")
        self.assertEqual(s.get("C1"), 7.0)
    def test_g15_delete_range_high_endpoint(self):
        s = sheet(A2="2", A3="3", A4="4", C1="=SUM(A2:A4)")
        s.delete_row(4)
        self.assertEqual(s.raw("C1"), "=SUM(A2:A3)")
        self.assertEqual(s.get("C1"), 5.0)
    def test_g16_delete_single_row_range(self):
        s = sheet(A3="3", B3="4", C1="=SUM(A3:B3)+1")
        s.delete_row(3)
        self.assertEqual(s.raw("C1"), "=SUM(#REF!)+1")
        self.assertEqual(s.get("C1"), "#REF!")
    def test_g17_delete_reversed_range(self):
        s = sheet(A2="2", A3="3", A4="4", C1="=SUM(A4:A2)")
        s.delete_row(2)
        self.assertEqual(s.raw("C1"), "=SUM(A3:A2)")
        self.assertEqual(s.get("C1"), 7.0)
    def test_g18_delete_above_range(self):
        s = sheet(A3="3", A4="4", C2="=MAX( a3 : A4 )")
        s.delete_row(1)
        self.assertEqual(s.raw("C1"), "=MAX( A2 : A3 )")
        self.assertEqual(s.get("C1"), 4.0)
    def test_g19_function_named_like_ref_untouched(self):
        s = sheet(A1="=AB12(1)+A5")
        s.insert_row(2)
        self.assertEqual(s.raw("A1"), "=AB12(1)+A6")
    def test_g20_insert_then_delete_roundtrip(self):
        s = self.base(); s.insert_row(2); s.delete_row(2)
        self.assertEqual(s.raw("B2"), "=SUM(A1:A4)")
        self.assertEqual(s.raw("C5"), "=B4+A2")
        self.assertEqual(s.get("C5"), 10.0)

    # --- 8 csv
    def test_h01_basic(self):
        s = sheet(A1="1", B1="2.5", A2="=A1+B1", B2="hi")
        self.assertEqual(s.to_csv(), "1,2.5\n3.5,hi\n")
    def test_h02_integer_valued(self):
        s = sheet(A1="=10/2", B1="=2*1.5", C1="-4.0")
        self.assertEqual(s.to_csv(), "5,3,-4\n")
    def test_h03_ten_digits(self):
        s = sheet(A1="=0.1+0.2", B1="=1/3")
        self.assertEqual(s.to_csv(), "0.3,0.3333333333\n")
    def test_h04_quoting(self):
        s = sheet(A1="a,b", B1='say "hi"')
        self.assertEqual(s.to_csv(), '"a,b","say ""hi"""\n')
    def test_h05_errors_and_gaps(self):
        s = sheet(A1="=1/0", C1="x", B3="=A3")
        self.assertEqual(s.to_csv(), "#DIV/0!,,x\n,,\n,0,\n")
    def test_h06_empty_sheet(self):
        self.assertEqual(Sheet().to_csv(), "")
    def test_h07_bounds_shrink_after_clear(self):
        s = sheet(A1="1", C3="2")
        s.set("C3", "")
        self.assertEqual(s.to_csv(), "1\n")
    def test_h08_cycle_in_csv(self):
        s = sheet(A1="=A1", B1="=A1+1")
        self.assertEqual(s.to_csv(), "#CYCLE!,#CYCLE!\n")


if __name__ == "__main__":
    unittest.main()
