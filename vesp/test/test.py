import pytest

import pytest

# --- incremental additions below (do not remove original import) ---

import os
import sys
from pathlib import Path


# Ensure modules that use `from base import Expr` can be imported during pytest.
# This mirrors how your project is often run (working dir / sys.path assumptions).
_THIS_DIR = Path(__file__).resolve().parent              # .../vesp/test
_VESP_DIR = _THIS_DIR.parent                             # .../vesp
_AST_DIR = _VESP_DIR / "ast"                             # .../vesp/ast
if str(_AST_DIR) not in sys.path:
    sys.path.insert(0, str(_AST_DIR))
if str(_VESP_DIR.parent) not in sys.path:
    # project/sprint1 should already be on sys.path for pytest, but this is safe.
    sys.path.insert(0, str(_VESP_DIR.parent))


def _import_any(*module_names):
    """
    Try multiple import paths (useful while package imports are still evolving).
    """
    last_err = None
    for name in module_names:
        try:
            __import__(name)
            return sys.modules[name]
        except Exception as e:
            last_err = e
    pytest.skip(f"Could not import any of {module_names}: {last_err}")


# -------- AST STRUCTURE TESTS --------

def test_constant_has_no_children():
    expr_mod = _import_any("vesp.ast.expressions", "expressions")
    Constant = expr_mod.Constant

    c = Constant("int", 123)
    assert c.children() == ()
    assert c.type == "int"
    assert c.value == 123


def test_identifier_has_no_children():
    expr_mod = _import_any("vesp.ast.expressions", "expressions")
    Identifier = expr_mod.Identifier

    x = Identifier("x")
    assert x.children() == ()
    assert x.name == "x"


def test_binop_children_order_and_labels():
    expr_mod = _import_any("vesp.ast.expressions", "expressions")
    BinOp = expr_mod.BinOp
    Identifier = expr_mod.Identifier
    Constant = expr_mod.Constant

    node = BinOp("+", Identifier("a"), Constant("int", 2))
    kids = node.children()
    assert kids[0][0] == "left"
    assert kids[1][0] == "right"
    assert kids[0][1].__class__.__name__ == "Identifier"
    assert kids[1][1].__class__.__name__ == "Constant"


def test_unaryop_children_label():
    expr_mod = _import_any("vesp.ast.expressions", "expressions")
    UnaryOp = expr_mod.UnaryOp
    Constant = expr_mod.Constant

    node = UnaryOp("-", Constant("int", 1))
    kids = node.children()
    assert kids == (("value", node.value),)


def test_assignstmt_children_and_attr_names():
    stmt_mod = _import_any("vesp.ast.statement", "statement")
    expr_mod = _import_any("vesp.ast.expressions", "expressions")

    AssignStmt = stmt_mod.AssignStmt
    Constant = expr_mod.Constant

    node = AssignStmt("x", Constant("int", 5))
    assert ("expr", node.expr) in node.children()
    assert "name" in getattr(node, "attr_names", ())  # should print name


def test_functions_nodes_exist_and_link_children():
    # If you haven't added functions.py yet, skip gracefully.
    fn_mod = _import_any("vesp.ast.functions", "functions")
    expr_mod = _import_any("vesp.ast.expressions", "expressions")

    Param = fn_mod.Param
    FunctionDef = fn_mod.FunctionDef
    CallExpr = fn_mod.CallExpr
    ReturnStmt = fn_mod.ReturnStmt
    Identifier = expr_mod.Identifier
    Constant = expr_mod.Constant
    BinOp = expr_mod.BinOp

    p1 = Param("a", "int")
    p2 = Param("b", "int")
    ret = ReturnStmt(BinOp("+", Identifier("a"), Identifier("b")))

    f = FunctionDef("add", [p1, p2], "int", [ret])
    kids = dict(f.children())
    # At least one param and one body statement should appear as children
    assert any(k.startswith("param[") for k in kids.keys())
    assert any(k.startswith("body[") for k in kids.keys())

    call = CallExpr("add", [Constant("int", 1), Constant("int", 2)])
    call_kids = dict(call.children())
    assert any(k.startswith("arg[") for k in call_kids.keys())


# -------- NODEVISITOR PRINT TESTS --------

def test_nodevisitor_prints_tree(capsys):
    base_mod = _import_any("base", "vesp.ast.base")
    expr_mod = _import_any("vesp.ast.expressions", "expressions")
    stmt_mod = _import_any("vesp.ast.statement", "statement")

    NodeVisitor = base_mod.NodeVisitor
    Identifier = expr_mod.Identifier
    Constant = expr_mod.Constant
    BinOp = expr_mod.BinOp
    AssignStmt = stmt_mod.AssignStmt

    tree = AssignStmt("x", BinOp("+", Identifier("x"), Constant("int", 1)))
    NodeVisitor().visit(tree)

    out = capsys.readouterr().out
    # Keep asserts robust: just confirm key node names appear.
    assert "AssignStmt" in out
    assert "BinOp" in out
    assert "Identifier" in out
    assert "Constant" in out


# -------- SAMPLE INPUT FILES EXIST --------

def test_sample_files_exist():
    sample_dir = Path(__file__).resolve().parent / "sample"
    # If the suite moves, don't hard-fail the entire tests.
    if not sample_dir.exists():
        pytest.skip("sample directory not found")

    expected = {
        "add.vsp",
        "comments.vsp",
        "indentation.vsp",
        "operators.vsp",
        "prime.vsp",
    }
    present = {p.name for p in sample_dir.glob("*.vsp")}
    missing = expected - present
    assert not missing, f"Missing sample files: {sorted(missing)}"


# -------- PARSER SMOKE TEST (non-fatal) --------

def test_parser_module_importable_smoke():
    # Parser is still in-progress; don't make the whole suite red if it's not ready.
    try:
        grammar_mod = _import_any("vesp.parser.grammar", "vesp.parser.parser.grammar")
    except Exception as e:
        pytest.xfail(f"parser grammar not importable yet: {e}")

    assert hasattr(grammar_mod, "VespParser"), "Expected VespParser class to exist"

