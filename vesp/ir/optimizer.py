from .ir import IRArrayAlloc, IRArrayLoad, IRArrayStore, IRAssign, IRCall, IRConst, IRIfFalseGoto, IRIfGoto, IRInstruction, IROperand, IRProgram, IRBinOp, IRReturn, IRTemp, IRUnaryOp, IRVar, Operand
from typing import cast

COMPARISON_OPS = {">", ">=", "<", "<=", "is", "is not"}
LOGICAL_OPS = {"and", "or"}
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
    "and":    lambda a, b: a and b,
    "or":     lambda a, b: a or b,
}
class Optimizer:

    def optimize(self, program: IRProgram) -> IRProgram:
        program = self.constant_fold(program)
        program = self.constant_propagation(program)
        program = self.dead_code_elimination(program)
        return program

    def _collect_reads(self, instructions: list[IRInstruction]) -> set[str]:
        reads = set()
        def add(operand):
            if isinstance(operand, (IRVar, IRTemp)):
                reads.add(operand.name)
        for instr in instructions:
            if isinstance(instr, IRBinOp):
                add(instr.left); add(instr.right)
            elif isinstance(instr, (IRAssign, IRUnaryOp)):
                add(instr.value)
            elif isinstance(instr, IRReturn) and instr.value:
                add(instr.value)
            elif isinstance(instr, IRCall):
                for arg in instr.args: add(arg)
            elif isinstance(instr, IRArrayAlloc):
                add(instr.size)
            elif isinstance(instr, IRArrayLoad):
                add(instr.array); add(instr.index)
            elif isinstance(instr, IRArrayStore):
                add(instr.array); add(instr.index); add(instr.value)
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
        variables = {}
        def expand(operand: Operand) -> Operand:
            if isinstance(operand, (IRVar, IRTemp)):
                if operand.name in variables:
                    return variables[operand.name]
            return operand

        def propagration(instr: IRInstruction):
            if isinstance(instr, IRAssign):
                expanded = expand(instr.value)
                if isinstance(expanded, IRConst):
                    variables[instr.target.name] = expanded
                elif instr.target.name in variables:
                    del variables[instr.target.name]  # invalidate on reassignment
                return IRAssign(instr.target, expanded)
            if isinstance(instr, IRBinOp):
                # if target also appears in the operands, don't propagate
                if (isinstance(instr.left, (IRVar, IRTemp)) and instr.left.name == instr.target.name) or \
                (isinstance(instr.right, (IRVar, IRTemp)) and instr.right.name == instr.target.name):
                    # invalidate, do not fold
                    if instr.target.name in variables:
                        del variables[instr.target.name]
                    return instr  # leave as-is
            elif isinstance(instr, IRUnaryOp):
                expanded = expand(instr.value) 
                return IRUnaryOp(target=instr.target, op=instr.op, value=expanded, coord=instr.coord)
            return instr

        opt_top_lvl = []
        for instr in program.top_level:
            opt_top_lvl.append(propagration(instr))
        program.top_level = opt_top_lvl

        for fn in program.functions:
            variables = {}
            opt_body = []
            for instr in fn.body:
                opt_body.append(propagration(instr))
            fn.body = opt_body

        return program

    def _try_fold_constant(self, instr: IRInstruction): 
        if isinstance(instr, IRBinOp):
            if isinstance(instr.left, IRConst) and isinstance(instr.right, IRConst):
                if instr.op not in _FOLD_MAP:
                    return instr
                value = _FOLD_MAP[instr.op](instr.left.value, instr.right.value)
                result_type = "bool" if instr.op in COMPARISON_OPS | LOGICAL_OPS else instr.left.type
                return IRAssign(instr.target, IRConst(type=result_type, value=value))
            return instr
        elif isinstance(instr, IRUnaryOp):
            if isinstance(instr.value, IRConst):
                if instr.op == '-': 
                    raw = cast(float, instr.value.value) if instr.value.type == "float" else cast(int, instr.value.value)
                    negate = -raw
                    return IRAssign(instr.target, IRConst(type=instr.value.type, value=negate))
                elif instr.op == 'not':
                    negate = not bool(instr.value.value)
                    return IRAssign(instr.target, IRConst(type="bool", value=negate))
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

