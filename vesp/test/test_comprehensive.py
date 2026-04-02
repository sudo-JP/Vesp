"""
Comprehensive VESP compiler test suite.

Every test compiles VESP source through the full pipeline
(.vsp -> lex -> parse -> IR -> optimize -> type check -> C -> gcc -> execute)
and compares actual stdout against expected output.

Covers:
  - Arithmetic, comparison, logical, unary operators
  - Variables, assignment, display
  - Strings and concatenation
  - If / else if / else branching
  - While loops
  - Functions (definition, calling, return, recursion)
  - Arrays (declaration, access, in loops, passed to functions)
  - Comments (full-line, inline)
  - Case-insensitive keywords
  - Nested control flow
  - Edge cases (empty function, nothing type, bool logic)
  - Invalid inputs (type errors, syntax errors, undefined vars, bad indentation)
"""

import pytest
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path

_THIS_DIR = Path(__file__).resolve().parent
_AST_DIR = _THIS_DIR.parent / "ast"

for p in [str(_AST_DIR), str(_THIS_DIR)]:
    if p not in sys.path:
        sys.path.insert(0, p)


def _import_any(*module_names):
    last_err = None
    for name in module_names:
        try:
            __import__(name)
            return sys.modules[name]
        except Exception as e:
            last_err = e
    pytest.skip(f"Could not import any of {module_names}: {last_err}")


def _compile_and_run(vsp_source: str) -> str:
    lexer_mod = _import_any("vesp.lexer.lexer")
    parser_mod = _import_any("vesp.parser.grammar")
    lower_mod = _import_any("vesp.ir.lowering")
    opt_mod = _import_any("vesp.ir.optimizer")
    tc_mod = _import_any("vesp.type_checker.type_checker")
    cg_mod = _import_any("vesp.ir.codegen")

    class _Adapter:
        def __init__(self, lex):
            self._lex = lex
        def input(self, data):
            self._lex.input(data)
        def token(self):
            return self._lex.next_token()

    lex = lexer_mod.VespLexer()
    lex.build()
    parser = parser_mod.VespParser()
    parser.build()

    ast = parser.parser.parse(vsp_source, lexer=_Adapter(lex))
    if ast is None:
        pytest.fail("Parser returned None (syntax error)")

    ir_prog = lower_mod.lower_to_ir(ast)
    ir_prog = opt_mod.Optimizer().optimize(ir_prog)
    tc_mod.check_types(ir_prog)
    c_src = cg_mod.generate_c(ir_prog)

    with tempfile.TemporaryDirectory() as tmp:
        c_file = Path(tmp) / "prog.c"
        exe = Path(tmp) / "prog.exe"
        c_file.write_text(c_src, encoding="utf-8")

        comp = subprocess.run(
            ["gcc", "-o", str(exe), str(c_file), "-lm"],
            capture_output=True, text=True,
        )
        if comp.returncode != 0:
            pytest.fail(f"gcc failed:\n{comp.stderr}")

        run = subprocess.run(
            [str(exe)], capture_output=True, text=True, timeout=10,
        )
        if run.returncode != 0 and run.stderr.strip():
            pytest.fail(f"Runtime error:\n{run.stderr.strip()}")
        return run.stdout.strip()


def _expect_error(vsp_source: str):
    lexer_mod = _import_any("vesp.lexer.lexer")
    parser_mod = _import_any("vesp.parser.grammar")
    lower_mod = _import_any("vesp.ir.lowering")
    opt_mod = _import_any("vesp.ir.optimizer")
    tc_mod = _import_any("vesp.type_checker.type_checker")

    class _Adapter:
        def __init__(self, lex):
            self._lex = lex
        def input(self, data):
            self._lex.input(data)
        def token(self):
            return self._lex.next_token()

    lex = lexer_mod.VespLexer()
    lex.build()
    parser = parser_mod.VespParser()
    parser.build()

    try:
        ast = parser.parser.parse(vsp_source, lexer=_Adapter(lex))
        if ast is None:
            return
        ir_prog = lower_mod.lower_to_ir(ast)
        ir_prog = opt_mod.Optimizer().optimize(ir_prog)
        tc_mod.check_types(ir_prog)
        pytest.fail("Expected an error but pipeline succeeded")
    except (SyntaxError, Exception):
        pass


# ======================================================================
# VALID INPUTS — output compared against expected
# ======================================================================


class TestBasicDisplay:
    def test_display_int(self):
        assert _compile_and_run("display 42\n") == "42"

    def test_display_float(self):
        assert _compile_and_run("display 3.14\n") == "3.14"

    def test_display_string(self):
        src = 'display "hello world"\n'
        assert _compile_and_run(src) == "hello world"

    def test_display_bool_true(self):
        assert _compile_and_run("display true\n") == "true"

    def test_display_bool_false(self):
        assert _compile_and_run("display false\n") == "false"

    def test_display_nothing(self):
        assert _compile_and_run("display nothing\n") == "nothing"


class TestVariables:
    def test_int_variable(self):
        src = textwrap.dedent("""\
            set x to 10
            display x
        """)
        assert _compile_and_run(src) == "10"

    def test_float_variable(self):
        src = textwrap.dedent("""\
            set pi to 3.14
            display pi
        """)
        assert _compile_and_run(src) == "3.14"

    def test_string_variable(self):
        src = textwrap.dedent("""\
            set name to "VESP"
            display name
        """)
        assert _compile_and_run(src) == "VESP"

    def test_bool_variable(self):
        src = textwrap.dedent("""\
            set flag to true
            display flag
        """)
        assert _compile_and_run(src) == "true"

    def test_reassign_same_type(self):
        src = textwrap.dedent("""\
            set x to 1
            set x to 99
            display x
        """)
        assert _compile_and_run(src) == "99"

    def test_multiple_variables(self):
        src = textwrap.dedent("""\
            set a to 1
            set b to 2
            set c to 3
            display a
            display b
            display c
        """)
        assert _compile_and_run(src) == "1\n2\n3"


class TestArithmetic:
    def test_addition(self):
        src = textwrap.dedent("""\
            set x to 10 + 5
            display x
        """)
        assert _compile_and_run(src) == "15"

    def test_subtraction(self):
        src = textwrap.dedent("""\
            set x to 20 - 3
            display x
        """)
        assert _compile_and_run(src) == "17"

    def test_multiplication(self):
        src = textwrap.dedent("""\
            set x to 4 * 7
            display x
        """)
        assert _compile_and_run(src) == "28"

    def test_division(self):
        src = textwrap.dedent("""\
            set x to 9 / 3
            display x
        """)
        assert _compile_and_run(src) == "3"

    def test_modulo(self):
        src = textwrap.dedent("""\
            set x to 10 % 3
            display x
        """)
        assert _compile_and_run(src) == "1"

    def test_chained_arithmetic(self):
        src = textwrap.dedent("""\
            set x to 2 + 3 * 4
            display x
        """)
        assert _compile_and_run(src) == "14"

    def test_parentheses(self):
        src = textwrap.dedent("""\
            set x to (2 + 3) * 4
            display x
        """)
        assert _compile_and_run(src) == "20"

    def test_negative_result(self):
        src = textwrap.dedent("""\
            set x to 3 - 10
            display x
        """)
        assert _compile_and_run(src) == "-7"


class TestFloatArithmetic:
    def test_float_add(self):
        src = textwrap.dedent("""\
            set x to 1.5 + 2.5
            display x
        """)
        assert _compile_and_run(src) == "4"

    def test_float_mul(self):
        src = textwrap.dedent("""\
            set x to 2.0 * 3.5
            display x
        """)
        assert _compile_and_run(src) == "7"

    def test_int_float_promotion(self):
        src = textwrap.dedent("""\
            set a to 5
            set b to 2.0
            set c to a + b
            display c
        """)
        assert _compile_and_run(src) == "7"


class TestComparison:
    def test_less_than_true(self):
        src = textwrap.dedent("""\
            set x to 3 < 5
            display x
        """)
        assert _compile_and_run(src) == "true"

    def test_less_than_false(self):
        src = textwrap.dedent("""\
            set x to 5 < 3
            display x
        """)
        assert _compile_and_run(src) == "false"

    def test_greater_equal(self):
        src = textwrap.dedent("""\
            set x to 5 >= 5
            display x
        """)
        assert _compile_and_run(src) == "true"

    def test_is_equality(self):
        src = textwrap.dedent("""\
            set x to 10 is 10
            display x
        """)
        assert _compile_and_run(src) == "true"

    def test_is_not_inequality(self):
        src = textwrap.dedent("""\
            set x to 10 is not 5
            display x
        """)
        assert _compile_and_run(src) == "true"


class TestLogical:
    def test_and_true(self):
        src = textwrap.dedent("""\
            set x to true and true
            display x
        """)
        assert _compile_and_run(src) == "true"

    def test_and_false(self):
        src = textwrap.dedent("""\
            set x to true and false
            display x
        """)
        assert _compile_and_run(src) == "false"

    def test_or_true(self):
        src = textwrap.dedent("""\
            set x to false or true
            display x
        """)
        assert _compile_and_run(src) == "true"

    def test_or_false(self):
        src = textwrap.dedent("""\
            set x to false or false
            display x
        """)
        assert _compile_and_run(src) == "false"

    def test_not_true(self):
        src = textwrap.dedent("""\
            set x to not true
            display x
        """)
        assert _compile_and_run(src) == "false"

    def test_not_false(self):
        src = textwrap.dedent("""\
            set x to not false
            display x
        """)
        assert _compile_and_run(src) == "true"

    def test_compound_logic(self):
        src = textwrap.dedent("""\
            set a to true
            set b to false
            set c to a and not b
            display c
        """)
        assert _compile_and_run(src) == "true"


class TestUnary:
    def test_negate_int(self):
        src = textwrap.dedent("""\
            set x to -5
            display x
        """)
        assert _compile_and_run(src) == "-5"

    def test_negate_float(self):
        src = textwrap.dedent("""\
            set x to -3.14
            display x
        """)
        assert _compile_and_run(src) == "-3.14"

    def test_double_negate(self):
        src = textwrap.dedent("""\
            set x to 7
            set y to -x
            set z to -y
            display z
        """)
        assert _compile_and_run(src) == "7"


class TestStringConcat:
    def test_str_plus_str(self):
        src = textwrap.dedent("""\
            set a to "hello"
            set b to " world"
            display a + b
        """)
        assert _compile_and_run(src) == "hello world"

    def test_str_plus_int_var(self):
        src = textwrap.dedent("""\
            set x to 42
            display "value: " + x
        """)
        assert _compile_and_run(src) == "value: 42"

    def test_int_var_plus_str(self):
        src = textwrap.dedent("""\
            set x to 10
            display x + " is the answer"
        """)
        assert _compile_and_run(src) == "10 is the answer"

    def test_str_plus_bool_var(self):
        src = textwrap.dedent("""\
            set flag to true
            display "result: " + flag
        """)
        assert _compile_and_run(src) == "result: true"

    def test_multi_concat(self):
        src = textwrap.dedent("""\
            set a to 1
            set b to 2
            set c to a + b
            display "sum of " + a + " and " + b + " is " + c
        """)
        assert _compile_and_run(src) == "sum of 1 and 2 is 3"


class TestIfElse:
    def test_if_true(self):
        src = textwrap.dedent("""\
            set x to 10
            if x > 5 then
                display "big"
        """)
        assert _compile_and_run(src) == "big"

    def test_if_false_no_output(self):
        src = textwrap.dedent("""\
            set x to 3
            if x > 5 then
                display "big"
            display "done"
        """)
        assert _compile_and_run(src) == "done"

    def test_if_else(self):
        src = textwrap.dedent("""\
            set x to 3
            if x > 5 then
                display "big"
            else
                display "small"
        """)
        assert _compile_and_run(src) == "small"

    def test_if_elif_else(self):
        src = textwrap.dedent("""\
            set x to 5
            if x > 10 then
                display "big"
            else if x > 3 then
                display "medium"
            else
                display "small"
        """)
        assert _compile_and_run(src) == "medium"

    def test_multiple_elif(self):
        src = textwrap.dedent("""\
            set x to 1
            if x is 3 then
                display "three"
            else if x is 2 then
                display "two"
            else if x is 1 then
                display "one"
            else
                display "other"
        """)
        assert _compile_and_run(src) == "one"

    def test_oneline_if(self):
        src = textwrap.dedent("""\
            set x to 10
            if x > 0 then display x
        """)
        assert _compile_and_run(src) == "10"

    def test_nested_if(self):
        src = textwrap.dedent("""\
            set x to 5
            set y to 10
            if x > 0 then
                if y > 5 then
                    display "both"
        """)
        assert _compile_and_run(src) == "both"


class TestWhileLoop:
    def test_basic_loop(self):
        src = textwrap.dedent("""\
            set i to 1
            while i <= 5 do
                display i
                set i to i + 1
        """)
        assert _compile_and_run(src) == "1\n2\n3\n4\n5"

    def test_countdown(self):
        src = textwrap.dedent("""\
            set i to 3
            while i > 0 do
                display i
                set i to i - 1
        """)
        assert _compile_and_run(src) == "3\n2\n1"

    def test_accumulator(self):
        src = textwrap.dedent("""\
            set sum to 0
            set i to 1
            while i <= 10 do
                set sum to sum + i
                set i to i + 1
            display sum
        """)
        assert _compile_and_run(src) == "55"

    def test_oneline_while(self):
        src = textwrap.dedent("""\
            set x to 0
            while x is 0 do set x to 1
            display x
        """)
        assert _compile_and_run(src) == "1"

    def test_nested_while(self):
        src = textwrap.dedent("""\
            set count to 0
            set i to 1
            while i <= 3 do
                set j to 1
                while j <= 3 do
                    set count to count + 1
                    set j to j + 1
                set i to i + 1
            display count
        """)
        assert _compile_and_run(src) == "9"


class TestFunctions:
    def test_simple_return(self):
        src = textwrap.dedent("""\
            Function add take(a: int, b: int) return int
                return a + b
            display add(3, 4)
        """)
        assert _compile_and_run(src) == "7"

    def test_alt_syntax(self):
        src = textwrap.dedent("""\
            function take add(a: int, b: int) return int
                return a + b
            display add(10, 20)
        """)
        assert _compile_and_run(src) == "30"

    def test_void_function(self):
        src = textwrap.dedent("""\
            Function greet take() return nothing
                display "hello"
            greet()
        """)
        assert _compile_and_run(src) == "hello"

    def test_string_return(self):
        src = textwrap.dedent("""\
            Function getMessage take() return str
                return "ok"
            display getMessage()
        """)
        assert _compile_and_run(src) == "ok"

    def test_bool_return(self):
        src = textwrap.dedent("""\
            Function isPositive take(n: int) return bool
                if n > 0 then
                    return true
                return false
            display isPositive(5)
            display isPositive(0)
        """)
        assert _compile_and_run(src) == "true\nfalse"

    def test_function_with_loop(self):
        src = textwrap.dedent("""\
            Function factorial take(n: int) return int
                set result to 1
                set i to 2
                while i <= n do
                    set result to result * i
                    set i to i + 1
                return result
            display factorial(5)
        """)
        assert _compile_and_run(src) == "120"

    def test_multiple_functions(self):
        src = textwrap.dedent("""\
            Function square take(n: int) return int
                return n * n
            Function cube take(n: int) return int
                return n * n * n
            display square(3)
            display cube(3)
        """)
        assert _compile_and_run(src) == "9\n27"

    def test_function_calling_function(self):
        src = textwrap.dedent("""\
            Function dbl take(n: int) return int
                return n * 2
            Function quadruple take(n: int) return int
                return dbl(dbl(n))
            display quadruple(5)
        """)
        assert _compile_and_run(src) == "20"

    def test_recursive_function(self):
        src = textwrap.dedent("""\
            Function fib take(n: int) return int
                if n <= 1 then
                    return n
                return fib(n - 1) + fib(n - 2)
            display fib(10)
        """)
        assert _compile_and_run(src) == "55"


class TestArrays:
    def test_int_array_read_write(self):
        src = textwrap.dedent("""\
            set arr[1..3] to new int array
            set arr[1] to 10
            set arr[2] to 20
            set arr[3] to 30
            display arr[1] + arr[2] + arr[3]
        """)
        assert _compile_and_run(src) == "60"

    def test_str_array(self):
        src = textwrap.dedent("""\
            set arr[1..3] to new str array
            set arr[1] to "hello"
            set arr[2] to " "
            set arr[3] to "world"
            display arr[1] + arr[2] + arr[3]
        """)
        assert _compile_and_run(src) == "hello world"

    def test_float_array(self):
        src = textwrap.dedent("""\
            set arr[1..2] to new float array
            set arr[1] to 1.5
            set arr[2] to 2.5
            display arr[1] + arr[2]
        """)
        assert _compile_and_run(src) == "4"

    def test_bool_array(self):
        src = textwrap.dedent("""\
            set arr[1..2] to new bool array
            set arr[1] to true
            set arr[2] to false
            display arr[1]
            display arr[2]
        """)
        assert _compile_and_run(src) == "true\nfalse"

    def test_array_variable_size(self):
        src = textwrap.dedent("""\
            set n to 5
            set arr[1..n] to new int array
            set i to 1
            while i <= n do
                set arr[i] to i * 10
                set i to i + 1
            display arr[3]
        """)
        assert _compile_and_run(src) == "30"

    def test_array_default_value(self):
        src = textwrap.dedent("""\
            set arr[1..3] to new int array
            display arr[1]
        """)
        assert _compile_and_run(src) == "0"

    def test_array_sum_function(self):
        src = textwrap.dedent("""\
            function take sumArr(a: int[], n: int) return int
                set total to 0
                set i to 1
                while i <= n do
                    set total to total + a[i]
                    set i to i + 1
                return total
            set n to 4
            set arr[1..n] to new int array
            set arr[1] to 10
            set arr[2] to 20
            set arr[3] to 30
            set arr[4] to 40
            display sumArr(arr, n)
        """)
        assert _compile_and_run(src) == "100"

    def test_array_overwrite(self):
        src = textwrap.dedent("""\
            set arr[1..3] to new int array
            set arr[1] to 5
            set arr[1] to 99
            display arr[1]
        """)
        assert _compile_and_run(src) == "99"

    def test_array_in_if(self):
        src = textwrap.dedent("""\
            set arr[1..3] to new int array
            set arr[1] to 10
            set arr[2] to 20
            if arr[2] > arr[1] then
                display arr[2]
            else
                display arr[1]
        """)
        assert _compile_and_run(src) == "20"


class TestComments:
    def test_fullline_comment(self):
        src = textwrap.dedent("""\
            comment: this is ignored
            display 1
        """)
        assert _compile_and_run(src) == "1"

    def test_inline_note(self):
        src = textwrap.dedent("""\
            set x to 5 note: inline comment
            display x
        """)
        assert _compile_and_run(src) == "5"

    def test_case_insensitive_comment(self):
        src = textwrap.dedent("""\
            COMMENT: this is ignored
            Comment: also ignored
            display 42
        """)
        assert _compile_and_run(src) == "42"

    def test_note_in_string_preserved(self):
        src = textwrap.dedent("""\
            set x to "note: inside string"
            display x
        """)
        assert _compile_and_run(src) == "note: inside string"


class TestCaseInsensitive:
    def test_uppercase_keywords(self):
        src = textwrap.dedent("""\
            Set X to 10
            Display X
        """)
        assert _compile_and_run(src) == "10"

    def test_mixed_case_if(self):
        src = textwrap.dedent("""\
            Set x to 5
            If x > 0 Then
                Display "positive"
        """)
        assert _compile_and_run(src) == "positive"

    def test_mixed_case_function(self):
        src = textwrap.dedent("""\
            Function add Take(a: int, b: int) Return int
                Return a + b
            Display add(1, 2)
        """)
        assert _compile_and_run(src) == "3"


class TestNestedControlFlow:
    def test_if_inside_while(self):
        src = textwrap.dedent("""\
            set i to 1
            while i <= 5 do
                if i % 2 is 0 then
                    display i
                set i to i + 1
        """)
        assert _compile_and_run(src) == "2\n4"

    def test_while_inside_if(self):
        src = textwrap.dedent("""\
            set flag to true
            if flag then
                set i to 1
                while i <= 3 do
                    display i
                    set i to i + 1
        """)
        assert _compile_and_run(src) == "1\n2\n3"

    def test_deep_nesting(self):
        src = textwrap.dedent("""\
            set x to true
            set y to true
            set z to true
            if x then
                set a to 7
                if y then
                    set b to 27
                    if z then
                        set c to 67
                        display c
        """)
        assert _compile_and_run(src) == "67"


class TestComplexPrograms:
    def test_prime_checker(self):
        src = textwrap.dedent("""\
            Function isPrime take(num: int) return bool
                if num <= 1 then
                    return false
                set i to 2
                while i < num do
                    if num % i is 0 then
                        return false
                    set i to i + 1
                return true
            display isPrime(7)
            display isPrime(4)
            display isPrime(2)
            display isPrime(1)
        """)
        assert _compile_and_run(src) == "true\nfalse\ntrue\nfalse"

    def test_fizzbuzz_style(self):
        src = textwrap.dedent("""\
            set i to 1
            while i <= 6 do
                if i % 3 is 0 then
                    display "fizz"
                else if i % 2 is 0 then
                    display "even"
                else
                    display i
                set i to i + 1
        """)
        assert _compile_and_run(src) == "1\neven\nfizz\neven\n5\nfizz"

    def test_factorial_recursive(self):
        src = textwrap.dedent("""\
            Function fact take(n: int) return int
                if n <= 1 then
                    return 1
                return n * fact(n - 1)
            display fact(6)
        """)
        assert _compile_and_run(src) == "720"

    def test_string_concat_in_loop(self):
        src = textwrap.dedent("""\
            Function printNum take(n: int) return nothing
                display "Number " + n
            set i to 1
            while i <= 3 do
                printNum(i)
                set i to i + 1
        """)
        assert _compile_and_run(src) == "Number 1\nNumber 2\nNumber 3"


# ======================================================================
# OPTIMIZATION-SPECIFIC TESTS
# ======================================================================


class TestAlgebraicSimplification:
    """Verify identity/zero patterns are simplified without breaking output."""

    def test_add_zero_right(self):
        src = textwrap.dedent("""\
            Function f take(x: int) return int
                return x + 0
            display f(42)
        """)
        assert _compile_and_run(src) == "42"

    def test_add_zero_left(self):
        src = textwrap.dedent("""\
            Function f take(x: int) return int
                return 0 + x
            display f(7)
        """)
        assert _compile_and_run(src) == "7"

    def test_subtract_zero(self):
        src = textwrap.dedent("""\
            Function f take(x: int) return int
                return x - 0
            display f(99)
        """)
        assert _compile_and_run(src) == "99"

    def test_multiply_by_one_right(self):
        src = textwrap.dedent("""\
            Function f take(x: int) return int
                return x * 1
            display f(13)
        """)
        assert _compile_and_run(src) == "13"

    def test_multiply_by_one_left(self):
        src = textwrap.dedent("""\
            Function f take(x: int) return int
                return 1 * x
            display f(13)
        """)
        assert _compile_and_run(src) == "13"

    def test_multiply_by_zero_right(self):
        src = textwrap.dedent("""\
            Function f take(x: int) return int
                return x * 0
            display f(999)
        """)
        assert _compile_and_run(src) == "0"

    def test_multiply_by_zero_left(self):
        src = textwrap.dedent("""\
            Function f take(x: int) return int
                return 0 * x
            display f(999)
        """)
        assert _compile_and_run(src) == "0"

    def test_divide_by_one(self):
        src = textwrap.dedent("""\
            Function f take(x: int) return int
                return x / 1
            display f(50)
        """)
        assert _compile_and_run(src) == "50"

    def test_float_add_zero(self):
        src = textwrap.dedent("""\
            Function f take(x: float) return float
                return x + 0.0
            display f(3.14)
        """)
        out = _compile_and_run(src)
        assert out.startswith("3.14")

    def test_combined_identities(self):
        src = textwrap.dedent("""\
            Function calc take(a: int, b: int) return int
                set x to a + 0
                set y to 1 * b
                set z to x * 1
                return z + y
            display calc(10, 20)
        """)
        assert _compile_and_run(src) == "30"


class TestStrengthReduction:
    """Verify x * 2 is compiled correctly (reduced to x + x internally)."""

    def test_multiply_by_two_right(self):
        src = textwrap.dedent("""\
            Function dbl take(x: int) return int
                return x * 2
            display dbl(21)
        """)
        assert _compile_and_run(src) == "42"

    def test_multiply_by_two_left(self):
        src = textwrap.dedent("""\
            Function dbl take(x: int) return int
                return 2 * x
            display dbl(15)
        """)
        assert _compile_and_run(src) == "30"

    def test_strength_reduction_in_loop(self):
        src = textwrap.dedent("""\
            set i to 1
            while i <= 5 do
                display i * 2
                set i to i + 1
        """)
        assert _compile_and_run(src) == "2\n4\n6\n8\n10"


class TestDeadBranchElimination:
    """Verify constant-condition branches are pruned correctly."""

    def test_if_true_taken(self):
        src = textwrap.dedent("""\
            if true then
                display "yes"
        """)
        assert _compile_and_run(src) == "yes"

    def test_if_false_skipped(self):
        src = textwrap.dedent("""\
            if false then
                display "no"
            display "done"
        """)
        assert _compile_and_run(src) == "done"

    def test_if_true_else_dead(self):
        src = textwrap.dedent("""\
            if true then
                display "alive"
            else
                display "dead"
        """)
        assert _compile_and_run(src) == "alive"

    def test_if_false_else_taken(self):
        src = textwrap.dedent("""\
            if false then
                display "dead"
            else
                display "alive"
        """)
        assert _compile_and_run(src) == "alive"

    def test_nested_constant_branches(self):
        src = textwrap.dedent("""\
            if true then
                if false then
                    display "inner dead"
                else
                    display "inner alive"
            else
                display "outer dead"
        """)
        assert _compile_and_run(src) == "inner alive"

    def test_dead_branch_with_computation(self):
        src = textwrap.dedent("""\
            set x to 10
            if false then
                set x to 999
            display x
        """)
        assert _compile_and_run(src) == "10"

    def test_constant_condition_while(self):
        src = textwrap.dedent("""\
            set count to 0
            set running to true
            while running do
                set count to count + 1
                if count is 5 then
                    set running to false
            display count
        """)
        assert _compile_and_run(src) == "5"


# ======================================================================
# INVALID INPUTS — should raise errors during compilation
# ======================================================================


class TestInvalidTypeMismatch:
    def test_int_minus_str(self):
        src = textwrap.dedent("""\
            set x to 5 - "hello"
        """)
        _expect_error(src)

    def test_str_multiply(self):
        src = textwrap.dedent("""\
            set x to "a" * "b"
        """)
        _expect_error(src)

    def test_bool_arithmetic(self):
        src = textwrap.dedent("""\
            Function bad take(a: bool, b: bool) return bool
                return a + b
            bad(true, false)
        """)
        _expect_error(src)

    def test_str_greater_than(self):
        src = textwrap.dedent("""\
            Function bad take(a: str, b: str) return bool
                return a > b
            bad("a", "b")
        """)
        _expect_error(src)

    def test_bool_and_int(self):
        src = textwrap.dedent("""\
            Function bad take(a: bool, b: int) return bool
                return a and b
            bad(true, 5)
        """)
        _expect_error(src)

    def test_negate_string(self):
        src = textwrap.dedent("""\
            Function bad take(a: str) return str
                return -a
            bad("hello")
        """)
        _expect_error(src)

    def test_not_int(self):
        src = textwrap.dedent("""\
            Function bad take(a: int) return bool
                return not a
            bad(5)
        """)
        _expect_error(src)

    def test_store_wrong_type_in_array(self):
        src = textwrap.dedent("""\
            set arr[1..3] to new int array
            set arr[1] to "hello"
        """)
        _expect_error(src)


class TestInvalidUndefined:
    def test_undefined_variable(self):
        src = textwrap.dedent("""\
            display x
        """)
        _expect_error(src)

    def test_undefined_function(self):
        src = textwrap.dedent("""\
            display foo()
        """)
        _expect_error(src)

    def test_undefined_array(self):
        src = textwrap.dedent("""\
            set x to arr[1]
        """)
        _expect_error(src)


class TestInvalidSyntax:
    def test_bad_indentation(self):
        src = "if true then\n  display 1\n"
        _expect_error(src)

    def test_missing_then(self):
        src = textwrap.dedent("""\
            if true
                display 1
        """)
        _expect_error(src)

    def test_missing_do(self):
        src = textwrap.dedent("""\
            while true
                display 1
        """)
        _expect_error(src)

    def test_odd_indentation(self):
        src = "set x to 1\n   display x\n"
        _expect_error(src)


class TestInvalidRedeclaration:
    def test_int_minus_str_in_function(self):
        src = textwrap.dedent("""\
            Function bad take(x: int) return int
                return x - "hello"
            bad(5)
        """)
        _expect_error(src)
