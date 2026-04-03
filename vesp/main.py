from __future__ import annotations

from pathlib import Path
import io
from contextlib import redirect_stdout

from .type_checker.type_checker import check_types

from .lexer.lexer import VespLexer
from .parser.grammar import VespParser
from .ast.base import NodeVisitor
from .ir.lowering import lower_to_ir
from .ir.ir import dump_ir
from .ir.optimizer import Optimizer
from .ir.codegen import generate_c
import sys
import subprocess


class _PLYLexerAdapter:
    """Adapter so PLY yacc can pull tokens from our indentation-aware lexer."""

    def __init__(self, vesp_lexer: VespLexer) -> None:
        self._lex = vesp_lexer

    def input(self, data: str) -> None:
        self._lex.input(data)

    def token(self):
        return self._lex.next_token()


def _dump_tokens(lex: VespLexer, content: str) -> str:
    lex.input(content)
    lines = []
    while True:
        tok = lex.next_token()
        if not tok:
            break
        lines.append(str(tok))
    return "\n".join(lines) + ("\n" if lines else "")


def _dump_ast(node) -> str:
    buf = io.StringIO()
    with redirect_stdout(buf):
        NodeVisitor().visit(node)
    return buf.getvalue()


def main() -> None:
    """here = Path(__file__).resolve().parent
    sample_dir = here / "test" / "sample"
    out_dir = here / "test" / "out"
    out_dir.mkdir(parents=True, exist_ok=True)

    lex = VespLexer()
    lex.build()

    parser = VespParser()
    parser.build()

    for path in sorted(sample_dir.glob("*.vsp")):
        content = path.read_text(encoding="utf-8")

        try:
            # Token output
            (out_dir / f"{path.stem}.tokens.txt").write_text(
                _dump_tokens(lex, content),
                encoding="utf-8",
            )

            # Parse to AST
            ast = parser.parser.parse(content, lexer=_PLYLexerAdapter(lex))
            if ast is None:
                raise SyntaxError("parser returned None")

            (out_dir / f"{path.stem}.ast.txt").write_text(
                _dump_ast(ast),
                encoding="utf-8",
            )

            # Lower AST -> IR
            optimizer = Optimizer()
            ir_program = lower_to_ir(ast)
            ir_program = optimizer.optimize(ir_program)
            print(dump_ir(ir_program)) 

            type_map = check_types(ir_program)
            (out_dir / f"{path.stem}.types.txt").write_text(
                "\n".join(f"{name}: {type}" for name, type in type_map.items()),
                encoding="utf-8",
            )

            (out_dir / f"{path.stem}.ir.txt").write_text(
                dump_ir(ir_program),
                encoding="utf-8",
            )

            # Generate C code from IR
            (out_dir / f"{path.stem}.c").write_text(
                generate_c(ir_program),
                encoding="utf-8",
            )

        except Exception as e:
            (out_dir / f"{path.stem}.error.txt").write_text(
                f"{type(e).__name__}: {e}\n",
                encoding="utf-8",
            )

    print(f"Wrote outputs to: {out_dir}")"""
    optimize = False
    path_arg = None

    # Simple argument parsing
    args = sys.argv[1:]
    while args:
        arg = args.pop(0)
        if arg == "-O":
            optimize = True
        elif not path_arg:
            path_arg = arg
        else:
            raise SystemExit(f"Unexpected argument: {arg}")

    if not path_arg:
        raise SystemExit("Usage: python -m vesp.main [-O] <path>")

    path = Path(path_arg)
    src = path.read_text(encoding="utf-8")
    lex = VespLexer(); lex.build()
    p = VespParser(); p.build()
    ast = p.parser.parse(src, lexer=_PLYLexerAdapter(lex))
    if ast is None:
        raise SystemExit("Syntax error: parser returned None")
    ir = lower_to_ir(ast)
    if optimize:
        ir = Optimizer().optimize(ir)
    check_types(ir)
    c_code = generate_c(ir)
    out_path = path.with_suffix(".c")
    out_path.write_text(c_code, encoding="utf-8")
    exe_path = out_path.with_suffix(".exe")

    subprocess.run(
        ["gcc", str(out_path), "-o", str(exe_path), "-lm"],
        check=True
    )

    subprocess.run(
        [str(exe_path)],
        check=True
    )

if __name__ == "__main__":
    main()

