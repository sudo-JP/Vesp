"""
Run a .vsp file (or all in output/) through the full VESP pipeline:
  .vsp -> lex -> parse -> IR -> C -> gcc -> execute

Usage:
  python run_demo.py                    # run all .vsp files in output/
  python run_demo.py output/x.vsp      # run one specific file
  python run_demo.py clean              # delete everything in output/
"""
from __future__ import annotations

import io
import shutil
import subprocess
import sys
from contextlib import redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPRINT_DIR = HERE.parent.parent
OUT_DIR = HERE / "output"

sys.path.insert(0, str(SPRINT_DIR))
from vesp.lexer.lexer import VespLexer          
from vesp.parser.grammar import VespParser       
from vesp.ir.lowering import lower_to_ir         
from vesp.ir.optimizer import Optimizer          
from vesp.ir.codegen import generate_c           
from vesp.ir.ir import dump_ir                   
from vesp.ast.base import NodeVisitor            
from vesp.type_checker.type_checker import check_types  


class _Adapter:
    def __init__(self, vesp_lexer: VespLexer):
        self._lex = vesp_lexer
    def input(self, data: str):
        self._lex.input(data)
    def token(self):
        return self._lex.next_token()


def compile_and_run(vsp_path: Path) -> None:
    name = vsp_path.name
    print(f"\n{'='*60}")
    print(f"  {name}")
    print(f"{'='*60}")

    content = vsp_path.read_text(encoding="utf-8")
    print(f"\n  SOURCE:")
    for line in content.splitlines():
        print(f"    {line}")

    lex = VespLexer()
    lex.build()
    parser = VespParser()
    parser.build()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    stem = vsp_path.stem

    lex.input(content)
    token_lines = []
    while True:
        tok = lex.next_token()
        if not tok:
            break
        token_lines.append(str(tok))
    (OUT_DIR / f"{stem}.tokens.txt").write_text(
        "\n".join(token_lines) + ("\n" if token_lines else ""),
        encoding="utf-8",
    )

    ast = parser.parser.parse(content, lexer=_Adapter(lex))
    if ast is None:
        print("\n  ERROR: parser returned None (syntax error in .vsp)")
        return

    buf = io.StringIO()
    with redirect_stdout(buf):
        NodeVisitor().visit(ast)
    (OUT_DIR / f"{stem}.ast.txt").write_text(buf.getvalue(), encoding="utf-8")

    ir_program = lower_to_ir(ast)
    ir_program = Optimizer().optimize(ir_program)

    (OUT_DIR / f"{stem}.ir.txt").write_text(dump_ir(ir_program), encoding="utf-8")

    type_map = check_types(ir_program)
    (OUT_DIR / f"{stem}.types.txt").write_text(
        "\n".join(f"{name}: {typ}" for name, typ in type_map.items()) + "\n",
        encoding="utf-8",
    )

    c_code = generate_c(ir_program)
    c_file = OUT_DIR / f"{stem}.c"
    exe_file = OUT_DIR / f"{stem}.exe"
    c_file.write_text(c_code, encoding="utf-8")

    comp = subprocess.run(
        ["gcc", "-o", str(exe_file), str(c_file), "-lm"],
        capture_output=True, text=True
    )
    if comp.returncode != 0:
        print(f"\n  GCC ERROR:\n{comp.stderr}")
        return

    run = subprocess.run(
        [str(exe_file)],
        capture_output=True, text=True, timeout=10
    )
    print(f"\n  OUTPUT:")
    if run.stdout.strip():
        for line in run.stdout.strip().splitlines():
            print(f"    {line}")
    else:
        print("    (no output)")
    if run.stderr.strip():
        print(f"  STDERR: {run.stderr.strip()}")
    if run.returncode != 0:
        print(f"  EXIT CODE: {run.returncode}")
    print(f"\n  Saved: output/{stem}.tokens.txt")
    print(f"         output/{stem}.ast.txt")
    print(f"         output/{stem}.ir.txt")
    print(f"         output/{stem}.types.txt")
    print(f"         output/{stem}.c")


def clean():
    if OUT_DIR.exists():
        count = sum(1 for _ in OUT_DIR.iterdir())
        shutil.rmtree(OUT_DIR)
        OUT_DIR.mkdir()
        print(f"Cleared output/ ({count} files removed)")
    else:
        OUT_DIR.mkdir(parents=True)
        print("output/ created (was empty)")


def main():
    if len(sys.argv) > 1 and sys.argv[1].lower() == "clean":
        clean()
        return

    if len(sys.argv) > 1:
        targets = [Path(a) for a in sys.argv[1:]]
    else:
        if not OUT_DIR.exists():
            print(f"No output folder at {OUT_DIR}")
            return
        targets = sorted(OUT_DIR.glob("*.vsp"))

    if not targets:
        print("No .vsp files found.")
        return

    print(f"Running {len(targets)} file(s)...")
    for vsp in targets:
        try:
            compile_and_run(vsp)
        except Exception as e:
            print(f"\n  COMPILE ERROR: {type(e).__name__}: {e}")

    print(f"\n{'='*60}")
    print("  Done!")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
