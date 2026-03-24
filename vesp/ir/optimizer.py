from .ir import IRAssign, IRConst, IRInstruction, IRProgram, IRBinOp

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

        return program

    def constant_fold(self, program: IRProgram) -> IRProgram: 
        opt_top_lvl = []

        def fold(instr: IRInstruction): 
            if isinstance(instr, IRBinOp):
                if isinstance(instr.left, IRConst) and isinstance(instr.right, IRConst):
                    if instr.op not in _FOLD_MAP:
                        return instr
                    value = _FOLD_MAP[instr.op](instr.left.value, instr.right.value)
                    result_type = "bool" if instr.op in COMPARISON_OPS | LOGICAL_OPS else instr.left.type
                    return IRAssign(instr.target, IRConst(type=result_type, value=value))
                return instr
            else:
                return instr

        for instr in program.top_level:
            opt_top_lvl.append(fold(instr))

        program.top_level = opt_top_lvl

        for fn in program.functions:
            opt_body = []
            for instr in fn.body: 
                opt_body.append(fold(instr))
            fn.body = opt_body
        return program

