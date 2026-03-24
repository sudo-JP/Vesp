import pytest
import sys
from pathlib import Path

_THIS_DIR = Path(__file__).resolve().parent
_VESP_DIR = _THIS_DIR / "vesp"
_AST_DIR = _VESP_DIR / "ast"

if str(_AST_DIR) not in sys.path:
    sys.path.insert(0, str(_AST_DIR))
if str(_THIS_DIR) not in sys.path:
    sys.path.insert(0, str(_THIS_DIR))


def _import_any(*module_names):
    last_err = None
    for name in module_names:
        try:
            __import__(name)
            return sys.modules[name]
        except Exception as e:
            last_err = e
    pytest.skip(f"Could not import any of {module_names}: {last_err}")


# -------- FIXTURES --------

@pytest.fixture
def ir():
    return _import_any("vesp.ir.ir")

@pytest.fixture
def tc_mod():
    return _import_any("vesp.type_checker.type_checker")

@pytest.fixture
def checker(tc_mod):
    return tc_mod.TypeChecker()

@pytest.fixture
def st_mod():
    return _import_any("vesp.type_checker.symbol_table")

@pytest.fixture
def st(st_mod):
    return st_mod.SymbolTable()


# -------- IRConst --------

class TestIRConst:
    def test_int(self, checker, ir, st):
        node = ir.IRConst("int", 42)
        assert checker.typecheck(node, st) == "int"

    def test_float(self, checker, ir, st):
        node = ir.IRConst("float", 3.14)
        assert checker.typecheck(node, st) == "float"

    def test_str(self, checker, ir, st):
        node = ir.IRConst("str", "hello")
        assert checker.typecheck(node, st) == "str"

    def test_bool(self, checker, ir, st):
        node = ir.IRConst("bool", True)
        assert checker.typecheck(node, st) == "bool"

    def test_nothing(self, checker, ir, st):
        node = ir.IRConst("nothing", None)
        assert checker.typecheck(node, st) == "nothing"


# -------- IRVar / IRTemp --------

class TestIRVarTemp:
    def test_var_lookup(self, checker, ir, st):
        st.declare_variable("x", "int")
        node = ir.IRVar("x")
        assert checker.typecheck(node, st) == "int"

    def test_var_undefined_raises(self, checker, ir, st, st_mod):
        node = ir.IRVar("undefined_var")
        with pytest.raises(st_mod.ParseError):
            checker.typecheck(node, st)

    def test_temp_lookup(self, checker, ir, st):
        st.declare_variable("t1", "float")
        node = ir.IRTemp("t1")
        assert checker.typecheck(node, st) == "float"

    def test_temp_undefined_raises(self, checker, ir, st, st_mod):
        node = ir.IRTemp("t99")
        with pytest.raises(st_mod.ParseError):
            checker.typecheck(node, st)


# -------- IRAssign --------

class TestIRAssign:
    def test_infers_int(self, checker, ir, st):
        node = ir.IRAssign(ir.IRVar("x"), ir.IRConst("int", 1))
        assert checker.typecheck(node, st) == "int"
        assert checker.type_map["x"] == "int"

    def test_infers_str(self, checker, ir, st):
        node = ir.IRAssign(ir.IRVar("name"), ir.IRConst("str", "vesp"))
        assert checker.typecheck(node, st) == "str"

    def test_reassign_same_type_allowed(self, checker, ir, st):
        st.declare_variable("x", "int")
        node = ir.IRAssign(ir.IRVar("x"), ir.IRConst("int", 2))
        assert checker.typecheck(node, st) == "int"

    def test_redeclare_different_type_raises(self, checker, ir, st, st_mod):
        st.declare_variable("x", "int")
        node = ir.IRAssign(ir.IRVar("x"), ir.IRConst("str", "hello"))
        with pytest.raises(st_mod.ParseError):
            checker.typecheck(node, st)

    def test_coord_in_redeclare_error(self, checker, ir, st, st_mod):
        st.declare_variable("x", "int")
        node = ir.IRAssign(ir.IRVar("x"), ir.IRConst("str", "hello"), coord=5)
        with pytest.raises(st_mod.ParseError, match="line 5"):
            checker.typecheck(node, st)


# -------- IRBinOp --------

class TestIRBinOp:
    # Arithmetic
    def test_int_add(self, checker, ir, st):
        node = ir.IRBinOp(ir.IRTemp("t1"), "+", ir.IRConst("int", 1), ir.IRConst("int", 2))
        assert checker.typecheck(node, st) == "int"

    def test_float_mul(self, checker, ir, st):
        node = ir.IRBinOp(ir.IRTemp("t1"), "*", ir.IRConst("float", 1.0), ir.IRConst("float", 2.0))
        assert checker.typecheck(node, st) == "float"

    def test_int_mod(self, checker, ir, st):
        node = ir.IRBinOp(ir.IRTemp("t1"), "%", ir.IRConst("int", 10), ir.IRConst("int", 3))
        assert checker.typecheck(node, st) == "int"

    # Comparison returns bool
    def test_int_gt_returns_bool(self, checker, ir, st):
        node = ir.IRBinOp(ir.IRTemp("t1"), ">", ir.IRConst("int", 5), ir.IRConst("int", 3))
        assert checker.typecheck(node, st) == "bool"

    def test_float_lt_returns_bool(self, checker, ir, st):
        node = ir.IRBinOp(ir.IRTemp("t1"), "<", ir.IRConst("float", 1.0), ir.IRConst("float", 2.0))
        assert checker.typecheck(node, st) == "bool"

    def test_is_returns_bool(self, checker, ir, st):
        node = ir.IRBinOp(ir.IRTemp("t1"), "is", ir.IRConst("int", 1), ir.IRConst("int", 1))
        assert checker.typecheck(node, st) == "bool"

    def test_is_not_returns_bool(self, checker, ir, st):
        node = ir.IRBinOp(ir.IRTemp("t1"), "is not", ir.IRConst("int", 1), ir.IRConst("int", 2))
        assert checker.typecheck(node, st) == "bool"

    # String ops
    def test_str_concat(self, checker, ir, st):
        node = ir.IRBinOp(ir.IRTemp("t1"), "+", ir.IRConst("str", "a"), ir.IRConst("str", "b"))
        assert checker.typecheck(node, st) == "str"

    def test_str_is(self, checker, ir, st):
        node = ir.IRBinOp(ir.IRTemp("t1"), "is", ir.IRConst("str", "a"), ir.IRConst("str", "a"))
        assert checker.typecheck(node, st) == "bool"

    def test_str_invalid_op_raises(self, checker, ir, st, tc_mod):
        node = ir.IRBinOp(ir.IRTemp("t1"), "-", ir.IRConst("str", "a"), ir.IRConst("str", "b"))
        with pytest.raises(tc_mod.TypeCheckError):
            checker.typecheck(node, st)

    def test_str_gt_raises(self, checker, ir, st, tc_mod):
        node = ir.IRBinOp(ir.IRTemp("t1"), ">", ir.IRConst("str", "a"), ir.IRConst("str", "b"))
        with pytest.raises(tc_mod.TypeCheckError):
            checker.typecheck(node, st)

    # Bool ops
    def test_bool_and(self, checker, ir, st):
        node = ir.IRBinOp(ir.IRTemp("t1"), "and", ir.IRConst("bool", True), ir.IRConst("bool", False))
        assert checker.typecheck(node, st) == "bool"

    def test_bool_or(self, checker, ir, st):
        node = ir.IRBinOp(ir.IRTemp("t1"), "or", ir.IRConst("bool", True), ir.IRConst("bool", False))
        assert checker.typecheck(node, st) == "bool"

    def test_bool_is(self, checker, ir, st):
        node = ir.IRBinOp(ir.IRTemp("t1"), "is", ir.IRConst("bool", True), ir.IRConst("bool", True))
        assert checker.typecheck(node, st) == "bool"

    # Type mismatch
    def test_int_float_coercion_add(self, checker, ir, st):
        node = ir.IRBinOp(ir.IRTemp("t1"), "+", ir.IRConst("int", 1), ir.IRConst("float", 1.0))
        assert checker.typecheck(node, st) == "float"

    def test_int_float_coercion_compare(self, checker, ir, st):
        node = ir.IRBinOp(ir.IRTemp("t1"), "<", ir.IRConst("int", 1), ir.IRConst("float", 2.0))
        assert checker.typecheck(node, st) == "bool"

    def test_int_str_mismatch_raises(self, checker, ir, st, tc_mod):
        node = ir.IRBinOp(ir.IRTemp("t1"), "-", ir.IRConst("int", 1), ir.IRConst("str", "a"))
        with pytest.raises(tc_mod.TypeCheckError, match="mismatch"):
            checker.typecheck(node, st)

    def test_bool_int_mismatch_raises(self, checker, ir, st, tc_mod):
        node = ir.IRBinOp(ir.IRTemp("t1"), "and", ir.IRConst("bool", True), ir.IRConst("int", 1))
        with pytest.raises(tc_mod.TypeCheckError, match="mismatch"):
            checker.typecheck(node, st)


# -------- IRUnaryOp --------

class TestIRUnaryOp:
    def test_negate_int(self, checker, ir, st):
        node = ir.IRUnaryOp(ir.IRTemp("t1"), "-", ir.IRConst("int", 5))
        assert checker.typecheck(node, st) == "int"

    def test_negate_float(self, checker, ir, st):
        node = ir.IRUnaryOp(ir.IRTemp("t1"), "-", ir.IRConst("float", 3.14))
        assert checker.typecheck(node, st) == "float"

    def test_not_bool(self, checker, ir, st):
        node = ir.IRUnaryOp(ir.IRTemp("t1"), "not", ir.IRConst("bool", True))
        assert checker.typecheck(node, st) == "bool"

    def test_negate_str_raises(self, checker, ir, st, tc_mod):
        node = ir.IRUnaryOp(ir.IRTemp("t1"), "-", ir.IRConst("str", "x"))
        with pytest.raises(tc_mod.TypeCheckError):
            checker.typecheck(node, st)

    def test_not_int_raises(self, checker, ir, st, tc_mod):
        node = ir.IRUnaryOp(ir.IRTemp("t1"), "not", ir.IRConst("int", 1))
        with pytest.raises(tc_mod.TypeCheckError):
            checker.typecheck(node, st)


# -------- IRFunction --------

class TestIRFunction:
    def test_declares_function_in_type_map(self, checker, ir, st):
        fn = ir.IRFunction("add", params=[("a", "int"), ("b", "int")], return_type="int", body=[])
        checker.check_IRFunction(fn, st)
        assert checker.type_map["add"] == "int"

    def test_declares_params_in_type_map(self, checker, ir, st):
        fn = ir.IRFunction("add", params=[("a", "int"), ("b", "float")], return_type="int", body=[])
        checker.check_IRFunction(fn, st)
        assert checker.type_map["a"] == "int"
        assert checker.type_map["b"] == "float"

    def test_nothing_return_type(self, checker, ir, st):
        fn = ir.IRFunction("noop", params=[], return_type=None, body=[])
        checker.check_IRFunction(fn, st)
        assert checker.type_map["noop"] == "nothing"

    def test_body_instructions_checked(self, checker, ir, st, tc_mod):
        bad_instr = ir.IRBinOp(
            ir.IRTemp("t1"), "-",
            ir.IRConst("int", 1),
            ir.IRConst("str", "x")
        )
        fn = ir.IRFunction("bad", params=[], return_type="int", body=[bad_instr])
        with pytest.raises(tc_mod.TypeCheckError):
            checker.check_IRFunction(fn, st)


# -------- IRCall --------

class TestIRCall:
    def test_returns_function_type(self, checker, ir, st):
        st.declare_variable("add", "int")
        node = ir.IRCall("add", [ir.IRConst("int", 1), ir.IRConst("int", 2)], ir.IRTemp("t1"))
        assert checker.typecheck(node, st) == "int"

    def test_undefined_function_raises(self, checker, ir, st, st_mod):
        node = ir.IRCall("undefined_fn", [], None)
        with pytest.raises(st_mod.ParseError):
            checker.typecheck(node, st)

    def test_coord_in_undefined_error(self, checker, ir, st, st_mod):
        node = ir.IRCall("undefined_fn", [], None, coord=10)
        with pytest.raises(st_mod.ParseError, match="line 10"):
            checker.typecheck(node, st)


# -------- IRReturn --------

class TestIRReturn:
    def test_none_returns_nothing(self, checker, ir, st):
        node = ir.IRReturn(None)
        assert checker.typecheck(node, st) == "nothing"

    def test_int_return(self, checker, ir, st):
        node = ir.IRReturn(ir.IRConst("int", 42))
        assert checker.typecheck(node, st) == "int"

    def test_bool_return(self, checker, ir, st):
        node = ir.IRReturn(ir.IRConst("bool", True))
        assert checker.typecheck(node, st) == "bool"


# -------- IRIfFalseGoto / IRIfGoto --------

class TestIRBranching:
    def test_iffalse_bool_passes(self, checker, ir, st):
        node = ir.IRIfFalseGoto(ir.IRConst("bool", True), "L1")
        assert checker.typecheck(node, st) is None

    def test_iffalse_non_bool_raises(self, checker, ir, st, tc_mod):
        node = ir.IRIfFalseGoto(ir.IRConst("int", 1), "L1")
        with pytest.raises(tc_mod.TypeCheckError, match="bool"):
            checker.typecheck(node, st)

    def test_ifgoto_bool_passes(self, checker, ir, st):
        node = ir.IRIfGoto(ir.IRConst("bool", False), "L1")
        assert checker.typecheck(node, st) is None

    def test_ifgoto_non_bool_raises(self, checker, ir, st, tc_mod):
        node = ir.IRIfGoto(ir.IRConst("str", "x"), "L1")
        with pytest.raises(tc_mod.TypeCheckError, match="bool"):
            checker.typecheck(node, st)


# -------- No symbol table --------

class TestNoSymbolTable:
    def test_raises_without_st(self, checker, ir, tc_mod):
        node = ir.IRConst("int", 1)
        with pytest.raises(tc_mod.TypeCheckError, match="No symbol table"):
            checker.typecheck(node, None)


# -------- Full program smoke test --------

class TestFullProgram:
    def test_simple_program(self, tc_mod, ir):
        # set x to 1
        # set y to 2
        # t1 = x + y
        program = ir.IRProgram()
        program.append_top(ir.IRAssign(ir.IRVar("x"), ir.IRConst("int", 1)))
        program.append_top(ir.IRAssign(ir.IRVar("y"), ir.IRConst("int", 2)))
        program.append_top(ir.IRBinOp(ir.IRTemp("t1"), "+", ir.IRVar("x"), ir.IRVar("y")))

        type_map = tc_mod.check_types(program)
        assert type_map["x"] == "int"
        assert type_map["y"] == "int"

    def test_function_program(self, tc_mod, ir):
        # function add(a: int, b: int) -> int
        #   return a + b
        ret = ir.IRReturn(
            ir.IRBinOp(ir.IRTemp("t1"), "+", ir.IRVar("a"), ir.IRVar("b"))
        )
        fn = ir.IRFunction("add", params=[("a", "int"), ("b", "int")], return_type="int", body=[ret])
        program = ir.IRProgram()
        program.add_function(fn)

        type_map = tc_mod.check_types(program)
        assert type_map["add"] == "int"
        assert type_map["a"] == "int"
        assert type_map["b"] == "int"
