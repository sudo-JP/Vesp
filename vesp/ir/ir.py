from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import List, Optional, Sequence, Union


# Base IR classes

class IRNode:
    """Base class for all IR nodes."""

    def render(self, indent: int = 0) -> str:
        raise NotImplementedError

    def __str__(self) -> str:
        return self.render()


class IROperand(IRNode):
    """Base class for IR operands (temps, vars, constants)."""


class IRInstruction(IRNode):
    """Base class for IR instructions."""


# Operands

@dataclass(frozen=True)
class IRTemp(IROperand):
    """Compiler-generated temporary, e.g. t1, t2, ..."""
    name: str

    def render(self, indent: int = 0) -> str:
        return self.name


@dataclass(frozen=True)
class IRVar(IROperand):
    """Source-level variable name, preserved in IR."""
    name: str

    def render(self, indent: int = 0) -> str:
        return self.name


@dataclass(frozen=True)
class IRConst(IROperand):
    """
    Typed constant in IR.

    Supported types:
      - int
      - float
      - str
      - bool
      - nothing
    """
    type: str
    value: object

    def render(self, indent: int = 0) -> str:
        if self.type == "nothing":
            return "nothing"

        if self.type == "bool":
            if isinstance(self.value, bool):
                return "true" if self.value else "false"
            return "true" if str(self.value).strip().lower() == "true" else "false"

        if self.type == "str":
            if self.value is None:
                return '""'
            if isinstance(self.value, str):
                # Preserve already-quoted string literals from the lexer/parser.
                if len(self.value) >= 2 and self.value[0] == '"' and self.value[-1] == '"':
                    return self.value
                return json.dumps(self.value)
            return json.dumps(str(self.value))

        return str(self.value)


Operand = Union[IRTemp, IRVar, IRConst]
Dest = Union[IRTemp, IRVar]


# Instructions

@dataclass(frozen=True)
class IRLabel(IRInstruction):
    """Label definition."""
    name: str

    def render(self, indent: int = 0) -> str:
        return f"{' ' * indent}{self.name}:"


@dataclass(frozen=True)
class IRAssign(IRInstruction):
    """Simple move/assignment: x = y"""
    target: Dest
    value: Operand
    coord: Optional[int] = None
    
    def render(self, indent: int = 0) -> str:
        return f"{' ' * indent}{self.target} = {self.value}"


@dataclass(frozen=True)
class IRBinOp(IRInstruction):
    """Three-address binary operation: t1 = a + b"""
    target: Dest
    op: str
    left: Operand
    right: Operand
    coord: Optional[int] = None

    def render(self, indent: int = 0) -> str:
        return f"{' ' * indent}{self.target} = {self.left} {self.op} {self.right}"


@dataclass(frozen=True)
class IRUnaryOp(IRInstruction):
    """Three-address unary operation: t1 = -x / t1 = not x"""
    target: Dest
    op: str
    value: Operand
    coord: Optional[int] = None

    def render(self, indent: int = 0) -> str:
        if self.op == "-":
            expr = f"-{self.value}"
        else:
            expr = f"{self.op} {self.value}"
        return f"{' ' * indent}{self.target} = {expr}"


@dataclass(frozen=True)
class IRCall(IRInstruction):
    """
    Function call.

    Examples:
      t1 = call add(a, b)
      call display(x)
    """
    name: str
    args: List[Operand] = field(default_factory=list)
    target: Optional[Dest] = None
    coord: Optional[int] = None

    def render(self, indent: int = 0) -> str:
        arg_text = ", ".join(str(arg) for arg in self.args)
        if self.target is None:
            return f"{' ' * indent}call {self.name}({arg_text})"
        return f"{' ' * indent}{self.target} = call {self.name}({arg_text})"


@dataclass(frozen=True)
class IRArrayAlloc(IRInstruction):
    """Allocate a fixed-size typed array: arr = new int[size]"""
    target: Dest
    elem_type: str
    size: Operand
    coord: Optional[int] = None

    def render(self, indent: int = 0) -> str:
        return f"{' ' * indent}{self.target} = new {self.elem_type}[{self.size}]"


@dataclass(frozen=True)
class IRArrayLoad(IRInstruction):
    """Read one element: t1 = arr[i]"""
    target: Dest
    array: IRVar
    index: Operand
    coord: Optional[int] = None

    def render(self, indent: int = 0) -> str:
        return f"{' ' * indent}{self.target} = {self.array}[{self.index}]"


@dataclass(frozen=True)
class IRArrayStore(IRInstruction):
    """Write one element: arr[i] = value"""
    array: IRVar
    index: Operand
    value: Operand
    coord: Optional[int] = None

    def render(self, indent: int = 0) -> str:
        return f"{' ' * indent}{self.array}[{self.index}] = {self.value}"


@dataclass(frozen=True)
class IRGoto(IRInstruction):
    """Unconditional jump."""
    label: str

    def render(self, indent: int = 0) -> str:
        return f"{' ' * indent}goto {self.label}"


@dataclass(frozen=True)
class IRIfGoto(IRInstruction):
    """Branch if condition operand is truthy."""
    cond: Operand
    label: str

    def render(self, indent: int = 0) -> str:
        return f"{' ' * indent}if {self.cond} goto {self.label}"


@dataclass(frozen=True)
class IRIfFalseGoto(IRInstruction):
    """Branch if condition operand is falsy."""
    cond: Operand
    label: str

    def render(self, indent: int = 0) -> str:
        return f"{' ' * indent}ifFalse {self.cond} goto {self.label}"


@dataclass(frozen=True)
class IRReturn(IRInstruction):
    """Return from current function."""
    value: Optional[Operand] = None
    coord: Optional[int] = None

    def render(self, indent: int = 0) -> str:
        if self.value is None:
            return f"{' ' * indent}return"
        return f"{' ' * indent}return {self.value}"


@dataclass(frozen=True)
class IRComment(IRInstruction):
    """Optional human-readable comment in printed IR."""
    text: str

    def render(self, indent: int = 0) -> str:
        return f"{' ' * indent}# {self.text}"


# High-level containers

@dataclass
class IRFunction(IRNode):
    """
    High-level IR function container.

    Functions remain high-level containers, but their bodies contain
    explicit three-address instructions, labels, and jumps.
    """
    name: str
    params: List[tuple[str, str]] = field(default_factory=list)
    return_type: Optional[str] = None
    body: List[IRInstruction] = field(default_factory=list)

    def append(self, instr: IRInstruction) -> None:
        self.body.append(instr)

    def extend(self, instrs: Sequence[IRInstruction]) -> None:
        self.body.extend(instrs)

    def render(self, indent: int = 0) -> str:
        lead = " " * indent
        params_text = ", ".join(name for name, _ in self.params)

        header = f"{lead}func {self.name}({params_text})"
        if self.return_type is not None:
            header += f" -> {self.return_type}"

        lines = [header]

        if not self.body:
            lines.append(f"{lead}  # <empty>")
        else:
            for instr in self.body:
                lines.append(instr.render(indent + 2))

        lines.append(f"{lead}endfunc")
        return "\n".join(lines)


@dataclass
class IRProgram(IRNode):
    """
    Whole-program IR.

    - functions: named function definitions from the source
    - top_level: instructions for top-level statements/expressions

    top_level is useful because your current AST Program node can contain
    both function definitions and top-level executable statements.
    """
    functions: List[IRFunction] = field(default_factory=list)
    top_level: List[IRInstruction] = field(default_factory=list)

    def add_function(self, fn: IRFunction) -> None:
        self.functions.append(fn)

    def append_top(self, instr: IRInstruction) -> None:
        self.top_level.append(instr)

    def extend_top(self, instrs: Sequence[IRInstruction]) -> None:
        self.top_level.extend(instrs)

    def is_empty(self) -> bool:
        return not self.functions and not self.top_level

    def render(self, indent: int = 0) -> str:
        lead = " " * indent
        sections: List[str] = []

        for fn in self.functions:
            sections.append(fn.render(indent))

        if self.top_level:
            lines = [f"{lead}top:"]
            for instr in self.top_level:
                lines.append(instr.render(indent + 2))
            lines.append(f"{lead}endtop")
            sections.append("\n".join(lines))

        if not sections:
            return f"{lead}program <empty>"

        return "\n\n".join(sections)


# Utility helpers

def dump_ir(program: IRProgram) -> str:
    """Return a human-readable textual dump of the whole IR program."""
    return program.render() + "\n"


def ensure_operand(value: Union[Operand, str, int, float, bool, None]) -> Operand:
    """
    Small convenience helper for future lowering/codegen work.

    Converts plain Python values into IR operands:
      - str   -> IRVar(name)
      - int   -> IRConst("int", value)
      - float -> IRConst("float", value)
      - bool  -> IRConst("bool", value)
      - None  -> IRConst("nothing", None)

    Existing IROperands are returned unchanged.
    """
    if isinstance(value, (IRTemp, IRVar, IRConst)):
        return value

    # bool must be checked before int because bool is a subclass of int in Python.
    if isinstance(value, bool):
        return IRConst("bool", value)

    if isinstance(value, int):
        return IRConst("int", value)

    if isinstance(value, float):
        return IRConst("float", value)

    if value is None:
        return IRConst("nothing", None)

    if isinstance(value, str):
        return IRVar(value)

    raise TypeError(f"Cannot convert {type(value).__name__} into an IR operand")


__all__ = [
    # Base
    "IRNode",
    "IROperand",
    "IRInstruction",

    # Operands
    "IRTemp",
    "IRVar",
    "IRConst",
    "Operand",
    "Dest",

    # Instructions
    "IRLabel",
    "IRAssign",
    "IRBinOp",
    "IRUnaryOp",
    "IRCall",
    "IRGoto",
    "IRIfGoto",
    "IRIfFalseGoto",
    "IRReturn",
    "IRComment",
    "IRArrayAlloc",
    "IRArrayLoad",
    "IRArrayStore",

    # Containers
    "IRFunction",
    "IRProgram",

    # Helpers
    "dump_ir",
    "ensure_operand",
]
