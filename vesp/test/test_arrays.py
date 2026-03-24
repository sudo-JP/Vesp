"""
Array extension tests for Vesp compiler.

Covers:
  - Type checker (IR-level, hand-built)
  - Full pipeline (end-to-end: .vsp -> C -> gcc -> stdout)
"""

import pytest
import sys
import subprocess
import tempfile
import textwrap
from pathlib import Path

# -------- path setup --------

_THIS_DIR = Path(__file__).resolve().parent
_VESP_DIR = _THIS_DIR / "vesp"
_AST_DIR = _VESP_DIR / "ast"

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


# -------- fixtures --------

@pytest.fixture
def ir():
    return _import_any("vesp.ir.ir")

@pytest.fixture
def tc_mod():
    return _import_any("vesp.type_checker.type_checker")

@pytest.fixture
def st_mod():
    return _import_any("vesp.type_checker.symbol_table")

@pytest.fixture
def checker(tc_mod):
    return tc_mod.TypeChecker()

@pytest.fixture
def st(st_mod):
    return st_mod.SymbolTable()


# -------- end-to-end pipeline helper --------

def _compile_and_run(vsp_source: str) -> str:
    """
    Run a Vesp source string through the full pipeline:
      parse -> lower -> type check -> codegen -> gcc -> execute

    Returns stdout as a stripped string.
    Raises pytest.fail on any pipeline or compilation error.
    """
    lexer_mod  = _import_any("vesp.lexer.lexer")
    parser_mod = _import_any("vesp.parser.grammar")
    lower_mod  = _import_any("vesp.ir.lowering")
    tc_mod     = _import_any("vesp.type_checker.type_checker")
    cg_mod     = _import_any("vesp.ir.codegen")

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
        pytest.fail("Parser returned None")

    ir_prog = lower_mod.lower_to_ir(ast)
    tc_mod.check_types(ir_prog)
    c_src = cg_mod.generate_c(ir_prog)

    with tempfile.TemporaryDirectory() as tmp:
        c_file  = Path(tmp) / "prog.c"
        exe     = Path(tmp) / "prog"
        c_file.write_text(c_src, encoding="utf-8")

        result = subprocess.run(
            ["gcc", "-o", str(exe), str(c_file)],
            capture_output=True, text=True,
        )
        if result.returncode != 0:
            pytest.fail(f"gcc failed:\n{result.stderr}")

        run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=5)
        return run.stdout.strip()


def _expect_pipeline_error(vsp_source: str, error_types: tuple) -> Exception:
    """
    Run pipeline and expect one of the given exception types to be raised.
    Returns the exception for optional message inspection.
    """
    lexer_mod  = _import_any("vesp.lexer.lexer")
    parser_mod = _import_any("vesp.parser.grammar")
    lower_mod  = _import_any("vesp.ir.lowering")
    tc_mod     = _import_any("vesp.type_checker.type_checker")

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

    with pytest.raises(error_types) as exc_info:
        ast = parser.parser.parse(vsp_source, lexer=_Adapter(lex))
        if ast is None:
            pytest.fail("Parser returned None before error could be raised")
        ir_prog = lower_mod.lower_to_ir(ast)
        tc_mod.check_types(ir_prog)

    return exc_info.value


# ======================================================================
# Type checker -- IR-level unit tests
# ======================================================================

class TestIRArrayAlloc:
    def test_int_array_literal_size(self, checker, ir, st):
        node = ir.IRArrayAlloc(ir.IRVar("arr"), "int", ir.IRConst("int", 10))
        result = checker.typecheck(node, st)
        assert result == "int[]"
        assert checker.type_map["arr"] == "int[]"

    def test_float_array(self, checker, ir, st):
        node = ir.IRArrayAlloc(ir.IRVar("arr"), "float", ir.IRConst("int", 5))
        assert checker.typecheck(node, st) == "float[]"

    def test_str_array(self, checker, ir, st):
        node = ir.IRArrayAlloc(ir.IRVar("arr"), "str", ir.IRConst("int", 3))
        assert checker.typecheck(node, st) == "str[]"

    def test_bool_array(self, checker, ir, st):
        node = ir.IRArrayAlloc(ir.IRVar("arr"), "bool", ir.IRConst("int", 2))
        assert checker.typecheck(node, st) == "bool[]"

    def test_int_array_variable_size(self, checker, ir, st):
        st.declare_variable("n", "int")
        node = ir.IRArrayAlloc(ir.IRVar("arr"), "int", ir.IRVar("n"))
        assert checker.typecheck(node, st) == "int[]"

    def test_float_size_raises(self, checker, ir, st, tc_mod):
        node = ir.IRArrayAlloc(ir.IRVar("arr"), "int", ir.IRConst("float", 5.0))
        with pytest.raises(tc_mod.TypeCheckError):
            checker.typecheck(node, st)

    def test_bool_size_raises(self, checker, ir, st, tc_mod):
        node = ir.IRArrayAlloc(ir.IRVar("arr"), "int", ir.IRConst("bool", True))
        with pytest.raises(tc_mod.TypeCheckError):
            checker.typecheck(node, st)


class TestIRArrayStore:
    def _alloc(self, checker, ir, st, elem_type="int", size=10):
        node = ir.IRArrayAlloc(ir.IRVar("arr"), elem_type, ir.IRConst("int", size))
        checker.typecheck(node, st)

    def test_store_int(self, checker, ir, st):
        self._alloc(checker, ir, st, "int")
        node = ir.IRArrayStore(ir.IRVar("arr"), ir.IRConst("int", 1), ir.IRConst("int", 99))
        checker.typecheck(node, st)  # should not raise

    def test_store_float(self, checker, ir, st):
        self._alloc(checker, ir, st, "float")
        node = ir.IRArrayStore(ir.IRVar("arr"), ir.IRConst("int", 1), ir.IRConst("float", 3.14))
        checker.typecheck(node, st)

    def test_store_wrong_type_raises(self, checker, ir, st, tc_mod):
        self._alloc(checker, ir, st, "int")
        node = ir.IRArrayStore(ir.IRVar("arr"), ir.IRConst("int", 1), ir.IRConst("str", "bad"))
        with pytest.raises(tc_mod.TypeCheckError):
            checker.typecheck(node, st)

    def test_float_index_raises(self, checker, ir, st, tc_mod):
        self._alloc(checker, ir, st, "int")
        node = ir.IRArrayStore(ir.IRVar("arr"), ir.IRConst("float", 1.0), ir.IRConst("int", 5))
        with pytest.raises(tc_mod.TypeCheckError):
            checker.typecheck(node, st)

    def test_store_on_non_array_raises(self, checker, ir, st, tc_mod):
        st.declare_variable("x", "int")
        node = ir.IRArrayStore(ir.IRVar("x"), ir.IRConst("int", 1), ir.IRConst("int", 5))
        with pytest.raises(tc_mod.TypeCheckError):
            checker.typecheck(node, st)


class TestIRArrayLoad:
    def _alloc(self, checker, ir, st, elem_type="int", size=10):
        node = ir.IRArrayAlloc(ir.IRVar("arr"), elem_type, ir.IRConst("int", size))
        checker.typecheck(node, st)

    def test_load_int(self, checker, ir, st):
        self._alloc(checker, ir, st, "int")
        node = ir.IRArrayLoad(ir.IRTemp("t1"), ir.IRVar("arr"), ir.IRConst("int", 1))
        assert checker.typecheck(node, st) == "int"
        assert checker.type_map["t1"] == "int"

    def test_load_float(self, checker, ir, st):
        self._alloc(checker, ir, st, "float")
        node = ir.IRArrayLoad(ir.IRTemp("t1"), ir.IRVar("arr"), ir.IRConst("int", 1))
        assert checker.typecheck(node, st) == "float"

    def test_load_result_usable_in_binop(self, checker, ir, st):
        self._alloc(checker, ir, st, "int")
        load = ir.IRArrayLoad(ir.IRTemp("t1"), ir.IRVar("arr"), ir.IRConst("int", 1))
        checker.typecheck(load, st)
        binop = ir.IRBinOp(ir.IRTemp("t2"), "+", ir.IRTemp("t1"), ir.IRConst("int", 5))
        assert checker.typecheck(binop, st) == "int"

    def test_float_index_raises(self, checker, ir, st, tc_mod):
        self._alloc(checker, ir, st, "int")
        node = ir.IRArrayLoad(ir.IRTemp("t1"), ir.IRVar("arr"), ir.IRConst("float", 1.0))
        with pytest.raises(tc_mod.TypeCheckError):
            checker.typecheck(node, st)

    def test_load_from_non_array_raises(self, checker, ir, st, tc_mod):
        st.declare_variable("x", "int")
        node = ir.IRArrayLoad(ir.IRTemp("t1"), ir.IRVar("x"), ir.IRConst("int", 1))
        with pytest.raises(tc_mod.TypeCheckError):
            checker.typecheck(node, st)

    def test_load_undeclared_array_raises(self, checker, ir, st, st_mod):
        node = ir.IRArrayLoad(ir.IRTemp("t1"), ir.IRVar("arr"), ir.IRConst("int", 1))
        with pytest.raises(st_mod.ParseError):
            checker.typecheck(node, st)


class TestIRArrayInFunction:
    def test_array_param_accessible_in_body(self, checker, ir, st):
        # function take foo(arr: int[], n: int) return int
        #   t1 = arr[n]
        #   return t1
        load = ir.IRArrayLoad(ir.IRTemp("t1"), ir.IRVar("arr"), ir.IRVar("n"))
        ret  = ir.IRReturn(ir.IRTemp("t1"))
        fn   = ir.IRFunction(
            "foo",
            params=[("arr", "int[]"), ("n", "int")],
            return_type="int",
            body=[load, ret],
        )
        checker.check_IRFunction(fn, st)
        assert checker.type_map["foo"] == "int"

    def test_array_param_wrong_index_type_raises(self, checker, ir, st, tc_mod):
        load = ir.IRArrayLoad(ir.IRTemp("t1"), ir.IRVar("arr"), ir.IRConst("float", 1.0))
        fn   = ir.IRFunction(
            "foo",
            params=[("arr", "int[]"), ("n", "int")],
            return_type="int",
            body=[load],
        )
        with pytest.raises(tc_mod.TypeCheckError):
            checker.check_IRFunction(fn, st)

    def test_array_decl_inside_function(self, checker, ir, st):
        alloc = ir.IRArrayAlloc(ir.IRVar("buf"), "int", ir.IRConst("int", 5))
        store = ir.IRArrayStore(ir.IRVar("buf"), ir.IRConst("int", 1), ir.IRConst("int", 42))
        fn    = ir.IRFunction("bar", params=[], return_type="nothing", body=[alloc, store])
        checker.check_IRFunction(fn, st)
        assert checker.type_map["buf"] == "int[]"


# ======================================================================
# End-to-end pipeline tests (.vsp -> gcc -> stdout)
# ======================================================================

class TestArrayEndToEnd:
    def test_simple_read_write(self):
        src = textwrap.dedent("""\
            set n to 5
            set arr[1..n] to new int array
            set arr[1] to 10
            set arr[2] to 20
            set x to arr[1] + arr[2]
            display x
        """)
        assert _compile_and_run(src) == "30"

    def test_literal_size(self):
        src = textwrap.dedent("""\
            set arr[1..10] to new int array
            set arr[5] to 99
            display arr[5]
        """)
        assert _compile_and_run(src) == "99"

    def test_float_array(self):
        src = textwrap.dedent("""\
            set n to 3
            set arr[1..n] to new float array
            set arr[1] to 1.5
            set arr[2] to 2.5
            set x to arr[1] + arr[2]
            display x
        """)
        assert _compile_and_run(src) == "4"

    def test_bool_array(self):
        src = textwrap.dedent("""\
            set n to 2
            set arr[1..n] to new bool array
            set arr[1] to true
            display arr[1]
        """)
        assert _compile_and_run(src) == "true"

    def test_array_in_while_loop(self):
        # fill arr[1..5] with 1,2,3,4,5 then sum
        src = textwrap.dedent("""\
            set n to 5
            set arr[1..n] to new int array
            set i to 1
            while i <= n do
                set arr[i] to i
                set i to i + 1
            set sum to 0
            set j to 1
            while j <= n do
                set sum to sum + arr[j]
                set j to j + 1
            display sum
        """)
        assert _compile_and_run(src) == "15"

    def test_array_passed_to_function(self):
        src = textwrap.dedent("""\
            function take get_first(arr: int[], n: int) return int
                return arr[1]
            set n to 3
            set arr[1..n] to new int array
            set arr[1] to 42
            display get_first(arr, n)
        """)
        assert _compile_and_run(src) == "42"

    def test_overwrite_element(self):
        src = textwrap.dedent("""\
            set n to 3
            set arr[1..n] to new int array
            set arr[1] to 5
            set arr[1] to 99
            display arr[1]
        """)
        assert _compile_and_run(src) == "99"

    def test_default_zero_init(self):
        # unwritten int element should be 0
        src = textwrap.dedent("""\
            set n to 5
            set arr[1..n] to new int array
            display arr[3]
        """)
        assert _compile_and_run(src) == "0"

    def test_index_out_of_bounds_exits(self):
        src = textwrap.dedent("""\
            set n to 3
            set arr[1..n] to new int array
            display arr[5]
        """)
        with tempfile.TemporaryDirectory() as tmp:
            lexer_mod  = _import_any("vesp.lexer.lexer")
            parser_mod = _import_any("vesp.parser.grammar")
            lower_mod  = _import_any("vesp.ir.lowering")
            tc_mod     = _import_any("vesp.type_checker.type_checker")
            cg_mod     = _import_any("vesp.ir.codegen")

            class _Adapter:
                def __init__(self, lex):
                    self._lex = lex
                def input(self, data):
                    self._lex.input(data)
                def token(self):
                    return self._lex.next_token()

            lex = lexer_mod.VespLexer(); lex.build()
            parser = parser_mod.VespParser(); parser.build()
            ast = parser.parser.parse(src, lexer=_Adapter(lex))
            ir_prog = lower_mod.lower_to_ir(ast)
            tc_mod.check_types(ir_prog)
            c_src = cg_mod.generate_c(ir_prog)

            c_file = Path(tmp) / "prog.c"
            exe    = Path(tmp) / "prog"
            c_file.write_text(c_src, encoding="utf-8")
            subprocess.run(["gcc", "-o", str(exe), str(c_file)], check=True)
            run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=5)
            assert run.returncode != 0
            assert "out of bounds" in run.stderr


# ======================================================================
# Type error pipeline tests (should raise before codegen)
# ======================================================================

class TestArrayTypeErrors:
    def test_store_wrong_type(self):
        src = textwrap.dedent("""\
            set n to 3
            set arr[1..n] to new int array
            set arr[1] to "hello"
        """)
        tc_mod = _import_any("vesp.type_checker.type_checker")
        _expect_pipeline_error(src, (tc_mod.TypeCheckError,))

    def test_load_from_non_array(self):
        src = textwrap.dedent("""\
            set x to 5
            set y to x[1]
        """)
        tc_mod = _import_any("vesp.type_checker.type_checker")
        _expect_pipeline_error(src, (tc_mod.TypeCheckError, Exception))

    def test_undeclared_array_access(self):
        src = textwrap.dedent("""\
            set x to arr[1]
        """)
        st_mod = _import_any("vesp.type_checker.symbol_table")
        _expect_pipeline_error(src, (st_mod.ParseError, Exception))
