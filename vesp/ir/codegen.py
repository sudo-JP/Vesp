from __future__ import annotations

import json
from typing import List, Optional, Set

from .ir import (
    IRProgram,
    IRFunction,
    IRInstruction,
    IRTemp,
    IRVar,
    IRConst,
    IRLabel,
    IRAssign,
    IRBinOp,
    IRUnaryOp,
    IRCall,
    IRGoto,
    IRIfGoto,
    IRIfFalseGoto,
    IRReturn,
    IRArrayAlloc,
    IRArrayLoad,
    IRArrayStore,
    IRComment,
    Operand,
)

_BINOP_FUNC = { #binary operator functions
    "+":      "vesp_add",
    "-":      "vesp_sub",
    "*":      "vesp_mul",
    "/":      "vesp_div",
    "%":      "vesp_mod",
    "<":      "vesp_lt",
    "<=":     "vesp_le",
    ">":      "vesp_gt",
    ">=":     "vesp_ge",
    "is":     "vesp_eq",
    "is not": "vesp_ne",
    "and":    "vesp_and",
    "or":     "vesp_or",
}

_UNARYOP_FUNC = { #unary operator functions
    "-":   "vesp_neg",
    "not": "vesp_not",
}

_RUNTIME = r""" 
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef enum { VAL_INT, VAL_FLOAT, VAL_STR, VAL_BOOL, VAL_NOTHING } ValType;

typedef struct {
    ValType type;
    union {
        long long ival;
        double    fval;
        char     *sval;
        int       bval;
    };
} VespVal;

typedef struct {
    long long size;
    ValType elem_type;
    VespVal *data;
} VespArray;

static VespVal vesp_int(long long v)   { VespVal r; r.type = VAL_INT;     r.ival = v; return r; } // int
static VespVal vesp_float(double v)    { VespVal r; r.type = VAL_FLOAT;   r.fval = v; return r; } // float
static VespVal vesp_bool(int v)        { VespVal r; r.type = VAL_BOOL;    r.bval = !!v; return r; } // bool
static VespVal vesp_nothing_val(void)  { VespVal r; r.type = VAL_NOTHING; r.ival = 0; return r; } // nothing

static VespVal vesp_str(const char *v) { // str
    VespVal r;
    r.type = VAL_STR;
    r.sval = v ? strdup(v) : strdup("");
    return r;
}

static long long vesp_as_int(VespVal v) { // int
    switch (v.type) {
        case VAL_INT:   return v.ival;
        case VAL_FLOAT: return (long long)v.fval;
        case VAL_BOOL:  return (long long)v.bval;
        default:        return 0;
    }
}

static double vesp_as_float(VespVal v) { // float
    switch (v.type) {
        case VAL_FLOAT: return v.fval;
        case VAL_INT:   return (double)v.ival;
        case VAL_BOOL:  return (double)v.bval;
        default:        return 0.0;
    }
}

static VespVal vesp_default_value(ValType type) { // array default
    switch (type) {
        case VAL_INT:     return vesp_int(0);
        case VAL_FLOAT:   return vesp_float(0.0);
        case VAL_STR:     return vesp_str("");
        case VAL_BOOL:    return vesp_bool(0);
        case VAL_NOTHING: return vesp_nothing_val();
    }
    return vesp_nothing_val();
}

static VespArray vesp_new_array(long long size, ValType elem_type) { // array alloc
    VespArray arr;
    long long i;

    if (size < 0) {
        fprintf(stderr, "Error: array size cannot be negative\n");
        exit(1);
    }

    arr.size = size;
    arr.elem_type = elem_type;
    arr.data = size > 0 ? (VespVal *)malloc(sizeof(VespVal) * (size_t)size) : NULL;

    for (i = 0; i < size; ++i) {
        arr.data[i] = vesp_default_value(elem_type);
    }

    return arr;
}

static long long vesp_array_index(VespArray arr, VespVal index) { // 1-based index
    long long i = vesp_as_int(index);

    if (i < 1 || i > arr.size) {
        fprintf(stderr, "Error: array index out of bounds\n");
        exit(1);
    }

    return i - 1;
}

static char *vesp_to_str(VespVal v) { // str
    char buf[64];
    switch (v.type) {
        case VAL_INT:     snprintf(buf, sizeof buf, "%lld", v.ival); return strdup(buf);
        case VAL_FLOAT:   snprintf(buf, sizeof buf, "%g",   v.fval); return strdup(buf);
        case VAL_BOOL:    return strdup(v.bval ? "true" : "false");
        case VAL_STR:     return strdup(v.sval ? v.sval : "");
        case VAL_NOTHING: return strdup("nothing");
    }
    return strdup("");
}

static int vesp_cond(VespVal v) { // cond
    switch (v.type) {
        case VAL_INT:     return v.ival != 0;
        case VAL_FLOAT:   return v.fval != 0.0;
        case VAL_BOOL:    return v.bval;
        case VAL_STR:     return v.sval && v.sval[0];
        case VAL_NOTHING: return 0;
    }
    return 0;
}

static void vesp_display(VespVal v) { // display
    switch (v.type) {
        case VAL_INT:     printf("%lld\n", v.ival);                    break;
        case VAL_FLOAT:   printf("%g\n",   v.fval);                    break;
        case VAL_BOOL:    printf("%s\n", v.bval ? "true" : "false");   break;
        case VAL_STR:     printf("%s\n", v.sval ? v.sval : "");        break;
        case VAL_NOTHING: printf("nothing\n");                         break;
    }
}

static VespVal vesp_add(VespVal a, VespVal b) { // add
    if (a.type == VAL_STR || b.type == VAL_STR) {
        char *sa = vesp_to_str(a), *sb = vesp_to_str(b);
        char *r  = (char *)malloc(strlen(sa) + strlen(sb) + 1);
        strcpy(r, sa); strcat(r, sb);
        free(sa); free(sb);
        VespVal v; v.type = VAL_STR; v.sval = r; return v;
    }
    if (a.type == VAL_FLOAT || b.type == VAL_FLOAT)
        return vesp_float(vesp_as_float(a) + vesp_as_float(b));
    return vesp_int(a.ival + b.ival);
}

static VespVal vesp_sub(VespVal a, VespVal b) { // sub
    if (a.type == VAL_FLOAT || b.type == VAL_FLOAT)
        return vesp_float(vesp_as_float(a) - vesp_as_float(b));
    return vesp_int(a.ival - b.ival);
}

static VespVal vesp_mul(VespVal a, VespVal b) { // mul
    if (a.type == VAL_FLOAT || b.type == VAL_FLOAT)
        return vesp_float(vesp_as_float(a) * vesp_as_float(b));
    return vesp_int(a.ival * b.ival);
}

static VespVal vesp_div(VespVal a, VespVal b) { // div
    if (a.type == VAL_FLOAT || b.type == VAL_FLOAT) {
        double d = vesp_as_float(b);
        if (d == 0.0) { fprintf(stderr, "Error: division by zero\n"); exit(1); }
        return vesp_float(vesp_as_float(a) / d);
    }
    if (b.ival == 0) { fprintf(stderr, "Error: division by zero\n"); exit(1); }
    return vesp_int(a.ival / b.ival);
}

static VespVal vesp_mod(VespVal a, VespVal b) { // mod
    long long av = (a.type == VAL_FLOAT) ? (long long)a.fval : a.ival;
    long long bv = (b.type == VAL_FLOAT) ? (long long)b.fval : b.ival;
    if (bv == 0) { fprintf(stderr, "Error: modulo by zero\n"); exit(1); }
    return vesp_int(av % bv);
}

static VespVal vesp_lt(VespVal a, VespVal b) { return vesp_bool(vesp_as_float(a) <  vesp_as_float(b)); } // lt
static VespVal vesp_le(VespVal a, VespVal b) { return vesp_bool(vesp_as_float(a) <= vesp_as_float(b)); } // le
static VespVal vesp_gt(VespVal a, VespVal b) { return vesp_bool(vesp_as_float(a) >  vesp_as_float(b)); } // gt
static VespVal vesp_ge(VespVal a, VespVal b) { return vesp_bool(vesp_as_float(a) >= vesp_as_float(b)); } // ge

static VespVal vesp_eq(VespVal a, VespVal b) {
    if (a.type != b.type) return vesp_bool(0);
    switch (a.type) {
        case VAL_INT:     return vesp_bool(a.ival == b.ival);
        case VAL_FLOAT:   return vesp_bool(a.fval == b.fval);
        case VAL_BOOL:    return vesp_bool(a.bval == b.bval);
        case VAL_STR:     return vesp_bool(strcmp(a.sval ? a.sval : "",
                                                  b.sval ? b.sval : "") == 0);
        case VAL_NOTHING: return vesp_bool(1);
    }
    return vesp_bool(0);
}

static VespVal vesp_ne(VespVal a, VespVal b) { // ne
    return vesp_bool(!vesp_cond(vesp_eq(a, b)));
}

static VespVal vesp_and(VespVal a, VespVal b) { return vesp_bool(vesp_cond(a) && vesp_cond(b)); } // and
static VespVal vesp_or(VespVal a, VespVal b)  { return vesp_bool(vesp_cond(a) || vesp_cond(b)); } // or

static VespVal vesp_neg(VespVal a) {
    if (a.type == VAL_FLOAT) return vesp_float(-a.fval);
    return vesp_int(-a.ival);
}

static VespVal vesp_not(VespVal a) { return vesp_bool(!vesp_cond(a)); } // not
""".lstrip()


class C_Code_Gen:
    def __init__(self, program: IRProgram) -> None:
        self._prog = program

    @staticmethod
    def _is_array_type(type_name: Optional[str]) -> bool:
        return isinstance(type_name, str) and type_name.endswith("[]")

    @staticmethod
    def _array_enum(type_name: str) -> str:
        if type_name == "int":
            return "VAL_INT"
        if type_name == "float":
            return "VAL_FLOAT"
        if type_name == "str":
            return "VAL_STR"
        if type_name == "bool":
            return "VAL_BOOL"
        if type_name == "nothing":
            return "VAL_NOTHING"
        raise ValueError(f"Unknown array element type: {type_name}")

    @staticmethod
    def _param_name(param) -> str:
        if isinstance(param, tuple):
            return param[0]
        return param

    @classmethod
    def _param_decl(cls, param) -> str:
        if isinstance(param, tuple):
            name, param_type = param
            if cls._is_array_type(param_type):
                return f"VespArray {name}"
            return f"VespVal {name}"
        return f"VespVal {param}"

    @classmethod
    def _param_str(cls, params: list) -> str: #if no params, add void
        return ", ".join(cls._param_decl(p) for p in params) if params else "void"

    @classmethod
    def _array_params(cls, params: list) -> Set[str]:
        names: Set[str] = set()
        for param in params:
            if isinstance(param, tuple) and cls._is_array_type(param[1]):
                names.add(param[0])
        return names

    def generate(self) -> str: #create the entire C code
        parts: List[str] = [_RUNTIME]

        forward_check = self._forward_declarations()
        if forward_check: #add to parts if forward check is not empty
            parts.append(forward_check)

        for func in self._prog.functions:
            parts.append(self._gen_function(func)) #add to parts if function is not empty

        parts.append(self._gen_main())

        return "\n".join(parts) + "\n"

    def _forward_declarations(self) -> str: #create the forward declarations for the functions
        lines = [ #for each function add the forward declaration
            f"VespVal {f.name}({self._param_str(f.params)});"
            for f in self._prog.functions
        ]
        return "\n".join(lines) + "\n" if lines else "" #if lines are not empty return the declarations

    def _emit_body(self, lines: List[str], body: List[IRInstruction],
                   exclude: Optional[Set[str]] = None,
                   known_arrays: Optional[Set[str]] = None) -> None:
        exclude = set() if exclude is None else set(exclude)
        array_names = set(self._collect_arrays(body))
        if known_arrays:
            array_names |= set(known_arrays)

        for name in sorted(array_names - exclude):
            lines.append(f"  VespArray {name} = {{0, VAL_NOTHING, NULL}};")
        for name in self._collect_locals(body, exclude | array_names):
            lines.append(f"  VespVal {name} = vesp_nothing_val();")
        for instr in body:
            lines.append(self._gen_instr(instr))

    @staticmethod
    def _collect_arrays(body: List[IRInstruction]) -> List[str]:
        names: Set[str] = set()
        for instr in body:
            if isinstance(instr, IRArrayAlloc):
                names.add(instr.target.name)
        return sorted(names)

    @staticmethod
    def _collect_locals(body: List[IRInstruction],
                        exclude: Optional[Set[str]] = None) -> List[str]:
        #collect the local variables for the function
        names: Set[str] = set()
        for instr in body:
            for op in C_Code_Gen._operands(instr): #collect the names of the variables for the function
                if isinstance(op, (IRTemp, IRVar)):
                    names.add(op.name)
        if exclude:
            names -= exclude
        return sorted(names)

    @staticmethod
    def _operands(instr: IRInstruction) -> List[object]:
        if isinstance(instr, IRAssign):
            return [instr.target, instr.value]
        if isinstance(instr, IRBinOp):
            return [instr.target, instr.left, instr.right]
        if isinstance(instr, IRUnaryOp):
            return [instr.target, instr.value]
        if isinstance(instr, IRCall):
            return ([instr.target] if instr.target else []) + list(instr.args)
        if isinstance(instr, IRArrayAlloc):
            return [instr.size]
        if isinstance(instr, IRArrayLoad):
            return [instr.target, instr.index]
        if isinstance(instr, IRArrayStore):
            return [instr.index, instr.value]
        if isinstance(instr, (IRIfFalseGoto, IRIfGoto)):
            return [instr.cond]
        if isinstance(instr, IRReturn) and instr.value:
            return [instr.value]
        return []

    def _gen_operand(self, op: Operand) -> str: #operand for the C code
        if isinstance(op, (IRTemp, IRVar)):
            return op.name
        if isinstance(op, IRConst):
            return self._gen_const(op)
        raise ValueError(f"Unknown operand: {type(op).__name__}")

    @staticmethod
    def _gen_const(c: IRConst) -> str: #constant for the C code
        if c.type == "int":
            return f"vesp_int({c.value}LL)"
        if c.type == "float":
            return f"vesp_float({repr(c.value)})"
        if c.type == "str":
            return f"vesp_str({json.dumps(c.value or '')})"
        if c.type == "bool":
            flag = int(c.value if isinstance(c.value, bool)
                       else str(c.value).strip().lower() == "true")
            return f"vesp_bool({flag})"
        if c.type == "nothing":
            return "vesp_nothing_val()"
        raise ValueError(f"Unknown const type: {c.type}")

    def _gen_instr(self, instr: IRInstruction) -> str: #instruction for the C code
        if isinstance(instr, IRLabel):
            return f"  {instr.name}: ;"

        if isinstance(instr, IRAssign):
            return f"  {instr.target.name} = {self._gen_operand(instr.value)};"

        if isinstance(instr, IRBinOp):
            func = _BINOP_FUNC.get(instr.op.lower())
            if func is None:
                raise ValueError(f"Unknown binary operator: {instr.op}")
            return f"  {instr.target.name} = {func}({self._gen_operand(instr.left)}, {self._gen_operand(instr.right)});"

        if isinstance(instr, IRUnaryOp):
            func = _UNARYOP_FUNC.get(instr.op.lower())
            if func is None:
                raise ValueError(f"Unknown unary operator: {instr.op}")
            return f"  {instr.target.name} = {func}({self._gen_operand(instr.value)});"

        if isinstance(instr, IRCall):
            args = ", ".join(self._gen_operand(a) for a in instr.args)
            if instr.name == "display":
                return f"  vesp_display({args});"
            if instr.target:
                return f"  {instr.target.name} = {instr.name}({args});"
            return f"  {instr.name}({args});"

        if isinstance(instr, IRArrayAlloc):
            return (
                f"  {instr.target.name} = "
                f"vesp_new_array(vesp_as_int({self._gen_operand(instr.size)}), "
                f"{self._array_enum(instr.elem_type)});"
            )

        if isinstance(instr, IRArrayLoad):
            return (
                f"  {instr.target.name} = "
                f"{instr.array.name}.data[vesp_array_index("
                f"{instr.array.name}, {self._gen_operand(instr.index)})];"
            )

        if isinstance(instr, IRArrayStore):
            return (
                f"  {instr.array.name}.data[vesp_array_index("
                f"{instr.array.name}, {self._gen_operand(instr.index)})] = "
                f"{self._gen_operand(instr.value)};"
            )

        if isinstance(instr, IRGoto):
            return f"  goto {instr.label};"

        if isinstance(instr, (IRIfFalseGoto, IRIfGoto)):
            neg = "!" if isinstance(instr, IRIfFalseGoto) else ""
            return f"  if ({neg}vesp_cond({self._gen_operand(instr.cond)})) goto {instr.label};"

        if isinstance(instr, IRReturn):
            if instr.value is None:
                return "  return vesp_nothing_val();"
            return f"  return {self._gen_operand(instr.value)};"

        if isinstance(instr, IRComment):
            return f"  /* {instr.text} */"

        raise ValueError(f"Unknown IR instruction: {type(instr).__name__}")

    def _gen_function(self, func: IRFunction) -> str: #function for the C code
        lines = [f"VespVal {func.name}({self._param_str(func.params)}) {{"]
        param_names = {self._param_name(param) for param in func.params}
        self._emit_body(
            lines,
            func.body,
            exclude=param_names,
            known_arrays=self._array_params(func.params),
        )
        lines.append("  return vesp_nothing_val();")
        lines.append("}")
        lines.append("")
        return "\n".join(lines)

    def _gen_main(self) -> str: #main function for the C code
        lines = ["int main(void) {"]
        self._emit_body(lines, self._prog.top_level)
        lines.append("  return 0;")
        lines.append("}")
        return "\n".join(lines)


def generate_c(program: IRProgram) -> str: #generate the C code
    return C_Code_Gen(program).generate()
