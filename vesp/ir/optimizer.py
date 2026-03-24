from .ir import IRAssign, IRConst, IRInstruction, IROperand, IRProgram, IRBinOp, IRTemp, IRUnaryOp, IRVar, Operand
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
            elif isinstance(instr, IRBinOp):
                expanded_left = expand(instr.left)
                expanded_right = expand(instr.right)
                binop = IRBinOp(target=instr.target, left=expanded_left, op=instr.op, right=expanded_right, coord=instr.coord)
                result = self._try_fold_constant(binop)
                if isinstance(result, IRAssign) and isinstance(result.value, IRConst):
                    variables[result.target.name] = result.value
                return result
            elif isinstance(instr, IRUnaryOp):
                expanded = expand(instr.value) 
                return IRUnaryOp(target=instr.target, op=instr.op, value=expanded, coord=instr.coord)
            return instr

        opt_top_lvl = []
        for instr in program.top_level:
            opt_top_lvl.append(propagration(instr))
        program.top_level = opt_top_lvl

        for fn in program.functions:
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

