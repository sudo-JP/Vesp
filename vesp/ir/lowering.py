from __future__ import annotations

from typing import List, Optional

from .ir import (
    IRProgram,
    IRFunction,
    IRTemp,
    IRVar,
    IRConst,
    IRLabel,
    IRAssign,
    IRBinOp,
    IRUnaryOp,
    IRCall,
    IRGoto,
    IRIfFalseGoto,
    IRReturn,
    IRArrayAlloc,
    IRArrayLoad,
    IRArrayStore,
    Operand,
)

from ..ast.base import NodeVisitor
from ..ast.expressions import BinOp, Constant, UnaryOp, Identifier
from ..ast.functions import Param, ReturnStmt, CallExpr, FunctionDef
from ..ast.statement import (
    Program,
    ExprStmt,
    AssignStmt,
    DisplayStmt,
    WhileStmt,
    IfStmt,
    ElifClause,
    ElseClause,
    ArrayDeclStmt,
    ArrayAssignStmt,
    ArrayAccess,
)


class LoweringError(Exception):
    """Raised when AST -> IR lowering fails."""


class IRLowering(NodeVisitor):
    """
    Lowers the Sprint 1 AST into a human-readable three-address IR.

    Design choices:
    - explicit temporaries: t1, t2, ...
    - explicit labels/jumps: L1, L2, ...
    - functions remain high-level containers
    - source variable names are preserved
    - unsupported constructs fail loudly
    """

    def __init__(self) -> None:
        self._temp_counter = 0
        self._label_counter = 0

        self.program: Optional[IRProgram] = None
        self.current_function: Optional[IRFunction] = None
        self.current_body: Optional[List] = None

    # Public API

    def lower(self, node) -> IRProgram:
        """
        Entry point for lowering.

        Expected input:
            Program AST node

        Returns:
            IRProgram
        """
        ir = self.visit(node)
        if not isinstance(ir, IRProgram):
            raise LoweringError(
                f"Lowering entry point must return IRProgram, got {type(ir).__name__}"
            )
        return ir

    # Helpers

    def new_temp(self) -> IRTemp:
        self._temp_counter += 1
        return IRTemp(f"t{self._temp_counter}")

    def new_label(self, prefix: str = "L") -> str:
        self._label_counter += 1
        return f"{prefix}{self._label_counter}"

    def emit(self, instr) -> None:
        if self.current_body is None:
            raise LoweringError("No active IR body to emit into")
        self.current_body.append(instr)

    def _require_name(self, value) -> str:
        """
        Normalize various name carriers into a plain string.
        """
        if isinstance(value, str):
            return value
        if isinstance(value, Identifier):
            return value.name
        if isinstance(value, Param):
            return self._require_name(value.name)

        raise LoweringError(f"Expected a name-like value, got {type(value).__name__}")

    def _const_operand(self, node: Constant) -> IRConst:
        return IRConst(node.type, node.value)

    def _ensure_operand(self, value) -> Operand:
        if isinstance(value, (IRTemp, IRVar, IRConst)):
            return value
        raise LoweringError(f"Expected IR operand, got {type(value).__name__}")

    def _lower_expr(self, node) -> Operand:
        result = self.visit(node)
        return self._ensure_operand(result)

    def _lower_stmt_list(self, stmts) -> None:
        for stmt in stmts:
            if stmt is None:
                continue
            if isinstance(stmt, FunctionDef):
                raise LoweringError("Nested function definitions are not supported")
            self.visit(stmt)

    def _lower_call_expr(self, node: CallExpr) -> IRTemp:
        func_name = self._require_name(node.name)
        args = [self._lower_expr(arg) for arg in node.args]
        target = self.new_temp()
        self.emit(IRCall(func_name, args, target, coord=node.coord))
        return target

    def _lower_call_stmt(self, node: CallExpr) -> None:
        func_name = self._require_name(node.name)
        args = [self._lower_expr(arg) for arg in node.args]
        self.emit(IRCall(func_name, args, None))

    def _lower_if_chain(
        self,
        first_cond,
        first_body,
        elifs,
        else_clause,
    ) -> None:
        """
        Lower:
            if cond then ...
            elif cond then ...
            else ...
        into explicit labels and jumps.
        """
        end_label = self.new_label("Lend_if_")
        next_false_label = self.new_label("Lelse_")

        # First if
        cond_operand = self._lower_expr(first_cond)
        self.emit(IRIfFalseGoto(cond_operand, next_false_label))
        self._lower_stmt_list(first_body)
        self.emit(IRGoto(end_label))
        self.emit(IRLabel(next_false_label))

        # Elif chain
        if elifs:
            for clause in elifs:
                if not isinstance(clause, ElifClause):
                    raise LoweringError(
                        f"Expected ElifClause, got {type(clause).__name__}"
                    )

                next_false_label = self.new_label("Lelse_")
                clause_cond = self._lower_expr(clause.cond)
                self.emit(IRIfFalseGoto(clause_cond, next_false_label))
                self._lower_stmt_list(clause.body)
                self.emit(IRGoto(end_label))
                self.emit(IRLabel(next_false_label))

        # Final else
        if else_clause is not None:
            if not isinstance(else_clause, ElseClause):
                raise LoweringError(
                    f"Expected ElseClause, got {type(else_clause).__name__}"
                )
            self._lower_stmt_list(else_clause.body)

        self.emit(IRLabel(end_label))

    # Program / function lowering

    def visit_Program(self, node: Program, offset: int = 0) -> IRProgram:
        program = IRProgram()
        self.program = program
        self.current_function = None
        self.current_body = program.top_level

        for stmt in node.statements:
            if stmt is None:
                continue

            if isinstance(stmt, FunctionDef):
                fn = self._lower_function(stmt)
                program.add_function(fn)
            else:
                self.visit(stmt)

        return program

    def _lower_function(self, node: FunctionDef) -> IRFunction:
        if self.current_function is not None:
            raise LoweringError("Nested function definitions are not supported")

        fn_name = self._require_name(node.name)
        params = [
            (self._require_name(param.name), param.type)
            for param in node.params
        ]
        fn = IRFunction(
            name=fn_name,
            params=params,
            return_type=node.return_type,
            body=[],
        )

        old_function = self.current_function
        old_body = self.current_body

        self.current_function = fn
        self.current_body = fn.body

        self._lower_stmt_list(node.body)

        self.current_function = old_function
        self.current_body = old_body

        return fn

    def visit_FunctionDef(self, node: FunctionDef, offset: int = 0):
        """
        Function definitions should normally be handled by visit_Program.
        This method exists so direct lowering still behaves sensibly.
        """
        if self.current_function is not None:
            raise LoweringError("Nested function definitions are not supported")
        return self._lower_function(node)

    # Statement lowering

    def visit_ExprStmt(self, node: ExprStmt, offset: int = 0):
        # Most useful expression statement in this language is a function call.
        if isinstance(node.expr, CallExpr):
            self._lower_call_stmt(node.expr)
            return None

        # For any other expression statement, compute it and discard the result.
        self._lower_expr(node.expr)
        return None

    def visit_AssignStmt(self, node: AssignStmt, offset: int = 0):
        target = IRVar(self._require_name(node.name))
        value = self._lower_expr(node.expr)
        self.emit(IRAssign(target, value, coord=node.coord))
        return None

    def visit_DisplayStmt(self, node: DisplayStmt, offset: int = 0):
        value = self._lower_expr(node.expr)
        self.emit(IRCall("display", [value], None))
        return None

    def visit_ArrayDeclStmt(self, node: ArrayDeclStmt, offset: int = 0):
        target = IRVar(self._require_name(node.name))
        size = self._lower_expr(node.size)
        self.emit(IRArrayAlloc(target, node.type, size, coord=node.coord))
        return None

    def visit_ArrayAssignStmt(self, node: ArrayAssignStmt, offset: int = 0):
        array = IRVar(self._require_name(node.name))
        index = self._lower_expr(node.index)
        value = self._lower_expr(node.expr)
        self.emit(IRArrayStore(array, index, value, coord=node.coord))
        return None

    def visit_ReturnStmt(self, node: ReturnStmt, offset: int = 0):
        if node.expr is None:
            self.emit(IRReturn(None, coord=node.coord))
        else:
            value = self._lower_expr(node.expr)
            self.emit(IRReturn(value, coord=node.coord))
        return None

    def visit_WhileStmt(self, node: WhileStmt, offset: int = 0):
        start_label = self.new_label("Lwhile_")
        end_label = self.new_label("Lend_while_")

        self.emit(IRLabel(start_label))
        cond = self._lower_expr(node.cond)
        self.emit(IRIfFalseGoto(cond, end_label))

        self._lower_stmt_list(node.body)

        self.emit(IRGoto(start_label))
        self.emit(IRLabel(end_label))
        return None

    def visit_IfStmt(self, node: IfStmt, offset: int = 0):
        self._lower_if_chain(
            first_cond=node.cond,
            first_body=node.then_body,
            elifs=node.elifs,
            else_clause=node.else_clause,
        )
        return None

    def visit_ElifClause(self, node: ElifClause, offset: int = 0):
        raise LoweringError("ElifClause should only be lowered as part of IfStmt")

    def visit_ElseClause(self, node: ElseClause, offset: int = 0):
        raise LoweringError("ElseClause should only be lowered as part of IfStmt")

    # Expression lowering

    def visit_Identifier(self, node: Identifier, offset: int = 0) -> IRVar:
        return IRVar(node.name)

    def visit_Constant(self, node: Constant, offset: int = 0) -> IRConst:
        return self._const_operand(node)

    def visit_UnaryOp(self, node: UnaryOp, offset: int = 0) -> IRTemp:
        value = self._lower_expr(node.value)
        target = self.new_temp()
        self.emit(IRUnaryOp(target, node.op, value, coord=node.coord))
        return target

    def visit_BinOp(self, node: BinOp, offset: int = 0) -> IRTemp:
        left = self._lower_expr(node.left)
        right = self._lower_expr(node.right)
        target = self.new_temp()
        self.emit(IRBinOp(target, node.op, left, right, coord=node.coord))
        return target

    def visit_ArrayAccess(self, node: ArrayAccess, offset: int = 0) -> IRTemp:
        target = self.new_temp()
        index = self._lower_expr(node.index)
        self.emit(
            IRArrayLoad(
                target,
                IRVar(self._require_name(node.name)),
                index,
                coord=node.coord,
            )
        )
        return target

    def visit_CallExpr(self, node: CallExpr, offset: int = 0) -> IRTemp:
        return self._lower_call_expr(node)

    def visit_Param(self, node: Param, offset: int = 0):
        raise LoweringError("Param nodes should only appear inside FunctionDef")

    # Fallback

    def generic_visit(self, node, offset: int = 0):
        raise LoweringError(f"Unsupported AST node for lowering: {type(node).__name__}")


def lower_to_ir(ast_root: Program) -> IRProgram:
    """
    Convenience wrapper.

    Example:
        ir_program = lower_to_ir(ast)
    """
    return IRLowering().lower(ast_root)


__all__ = [
    "LoweringError",
    "IRLowering",
    "lower_to_ir",
]
