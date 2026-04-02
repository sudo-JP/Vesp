from .ir import (
    IRArrayAlloc,
    IRArrayLoad,
    IRArrayStore,
    IRAssign,
    IRCall,
    IRConst,
    IRGoto,
    IRIfFalseGoto,
    IRIfGoto,
    IRInstruction,
    IRLabel,
    IRProgram,
    IRBinOp,
    IRReturn,
    IRTemp,
    IRUnaryOp,
    IRVar,
    Operand,
)
from typing import cast

COMPARISON_OPS = {">", ">=", "<", "<=", "is", "is not"}
LOGICAL_OPS = {"and", "or"}


def _vesp_bool(val) -> bool:
    if isinstance(val, bool):
        return val
    if isinstance(val, str):
        return val.strip().lower() == "true"
    return bool(val)


_FOLD_MAP = {
    "+":      lambda a, b: a + b,
    "-":      lambda a, b: a - b,
    "*":      lambda a, b: a * b,
    "/":      lambda a, b: a // b if isinstance(a, int) and isinstance(b, int) else a / b,
    "%":      lambda a, b: a % b,
    ">":      lambda a, b: a > b,
    ">=":     lambda a, b: a >= b,
    "<":      lambda a, b: a < b,
    "<=":     lambda a, b: a <= b,
    "is":     lambda a, b: a == b,
    "is not": lambda a, b: a != b,
    "and":    lambda a, b: _vesp_bool(a) and _vesp_bool(b),
    "or":     lambda a, b: _vesp_bool(a) or _vesp_bool(b),
}


class Optimizer:
    def optimize(self, program: IRProgram) -> IRProgram:
        program = self.constant_fold(program)
        program = self.constant_propagation(program)
        program = self.constant_fold(program)  # fold newly exposed constants
        program = self.dead_code_elimination(program)
        return program

    def _collect_reads(self, instructions: list[IRInstruction]) -> set[str]:
        reads = set()

        def add(operand):
            if isinstance(operand, (IRVar, IRTemp)):
                reads.add(operand.name)

        for instr in instructions:
            if isinstance(instr, IRBinOp):
                add(instr.left)
                add(instr.right)
            elif isinstance(instr, (IRAssign, IRUnaryOp)):
                add(instr.value)
            elif isinstance(instr, IRReturn) and instr.value:
                add(instr.value)
            elif isinstance(instr, IRCall):
                for arg in instr.args:
                    add(arg)
            elif isinstance(instr, IRArrayAlloc):
                add(instr.size)
            elif isinstance(instr, IRArrayLoad):
                add(instr.array)
                add(instr.index)
            elif isinstance(instr, IRArrayStore):
                add(instr.array)
                add(instr.index)
                add(instr.value)
            elif isinstance(instr, (IRIfFalseGoto, IRIfGoto)):
                add(instr.cond)

        return reads

    def dead_code_elimination(self, program: IRProgram) -> IRProgram:
        def dce(body: list[IRInstruction]) -> list[IRInstruction]:
            reads = self._collect_reads(body)
            result = []

            for instr in body:
                if isinstance(instr, (IRAssign, IRBinOp, IRUnaryOp, IRArrayLoad)):
                    if instr.target.name not in reads:
                        continue
                result.append(instr)

            return result

        program.top_level = dce(program.top_level)
        for fn in program.functions:
            fn.body = dce(fn.body)

        return program

    """
    Precondition: The program has already constant folded
    """
    def constant_propagation(self, program: IRProgram) -> IRProgram:
        def propagate_body(body: list[IRInstruction]) -> list[IRInstruction]:
            variables: dict[str, IRConst] = {}

            def expand(operand: Operand) -> Operand:
                if isinstance(operand, (IRVar, IRTemp)) and operand.name in variables:
                    return variables[operand.name]
                return operand

            def kill(name: str) -> None:
                variables.pop(name, None)

            def remember_if_const(name: str, operand: Operand) -> None:
                if isinstance(operand, IRConst):
                    variables[name] = operand
                else:
                    kill(name)

            def propagation(instr: IRInstruction) -> IRInstruction:
                if isinstance(instr, IRAssign):
                    expanded = expand(instr.value)
                    remember_if_const(instr.target.name, expanded)
                    return IRAssign(instr.target, expanded, coord=instr.coord)

                if isinstance(instr, IRBinOp):
                    left = expand(instr.left)
                    right = expand(instr.right)
                    kill(instr.target.name)
                    return IRBinOp(
                        target=instr.target,
                        op=instr.op,
                        left=left,
                        right=right,
                        coord=instr.coord,
                    )

                if isinstance(instr, IRUnaryOp):
                    expanded = expand(instr.value)
                    kill(instr.target.name)
                    return IRUnaryOp(
                        target=instr.target,
                        op=instr.op,
                        value=expanded,
                        coord=instr.coord,
                    )

                if isinstance(instr, IRCall):
                    args = [expand(arg) for arg in instr.args]
                    if instr.target is not None:
                        kill(instr.target.name)
                    return IRCall(
                        name=instr.name,
                        args=args,
                        target=instr.target,
                        coord=instr.coord,
                    )

                if isinstance(instr, IRArrayAlloc):
                    size = expand(instr.size)
                    kill(instr.target.name)
                    return IRArrayAlloc(
                        target=instr.target,
                        elem_type=instr.elem_type,
                        size=size,
                        coord=instr.coord,
                    )

                if isinstance(instr, IRArrayLoad):
                    index = expand(instr.index)
                    kill(instr.target.name)
                    return IRArrayLoad(
                        target=instr.target,
                        array=instr.array,
                        index=index,
                        coord=instr.coord,
                    )

                if isinstance(instr, IRArrayStore):
                    index = expand(instr.index)
                    value = expand(instr.value)
                    return IRArrayStore(
                        array=instr.array,
                        index=index,
                        value=value,
                        coord=instr.coord,
                    )

                if isinstance(instr, IRReturn):
                    value = expand(instr.value) if instr.value is not None else None
                    variables.clear()
                    return IRReturn(value, coord=instr.coord)

                if isinstance(instr, IRIfFalseGoto):
                    cond = expand(instr.cond)
                    variables.clear()  # stop propagation across control-flow edges
                    return IRIfFalseGoto(cond, instr.label)

                if isinstance(instr, IRIfGoto):
                    cond = expand(instr.cond)
                    variables.clear()  # stop propagation across control-flow edges
                    return IRIfGoto(cond, instr.label)

                if isinstance(instr, IRGoto):
                    variables.clear()
                    return instr

                if isinstance(instr, IRLabel):
                    variables.clear()
                    return instr

                return instr

            return [propagation(instr) for instr in body]

        program.top_level = propagate_body(program.top_level)

        for fn in program.functions:
            fn.body = propagate_body(fn.body)

        return program

    def _try_fold_constant(self, instr: IRInstruction):
        if isinstance(instr, IRBinOp):
            if isinstance(instr.left, IRConst) and isinstance(instr.right, IRConst):
                if instr.op not in _FOLD_MAP:
                    return instr
                lv, rv = instr.left.value, instr.right.value
                lt, rt = instr.left.type, instr.right.type
                if instr.op == "+" and (lt == "str" or rt == "str"):
                    lv, rv = str(lv), str(rv)
                if instr.op in ("/", "%") and rv == 0:
                    return instr
                try:
                    value = _FOLD_MAP[instr.op](lv, rv)
                except Exception:
                    return instr
                if instr.op in COMPARISON_OPS | LOGICAL_OPS:
                    result_type = "bool"
                elif lt == "str" or rt == "str":
                    result_type = "str"
                elif lt == "float" or rt == "float":
                    result_type = "float"
                else:
                    result_type = lt
                return IRAssign(
                    instr.target,
                    IRConst(type=result_type, value=value),
                    coord=instr.coord,
                )
            return instr

        elif isinstance(instr, IRUnaryOp):
            if isinstance(instr.value, IRConst):
                if instr.op == "-":
                    raw = cast(float, instr.value.value) if instr.value.type == "float" else cast(int, instr.value.value)
                    negate = -raw
                    return IRAssign(
                        instr.target,
                        IRConst(type=instr.value.type, value=negate),
                        coord=instr.coord,
                    )
                elif instr.op == "not":
                    negate = not _vesp_bool(instr.value.value)
                    return IRAssign(
                        instr.target,
                        IRConst(type="bool", value=negate),
                        coord=instr.coord,
                    )
            return instr

        else:
            return instr

    def constant_fold(self, program: IRProgram) -> IRProgram:
        opt_top_lvl = []
        for instr in program.top_level:
            opt_top_lvl.append(self._try_fold_constant(instr))
        program.top_level = opt_top_lvl

        for fn in program.functions:
            opt_body = []
            for instr in fn.body:
                opt_body.append(self._try_fold_constant(instr))
            fn.body = opt_body

        return program