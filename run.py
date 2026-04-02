"""
Single entry point for all VESP compiler operations.

Usage:
  python run.py compile <file.vsp>          Compile and run a .vsp file
  python run.py compile -O <file.vsp>       Compile with optimizer enabled
  python run.py test                        Run all test suites
  python run.py test type_checker           Run only type checker tests
  python run.py test arrays                 Run only array tests
  python run.py test comprehensive          Run only comprehensive tests
  python run.py chat                        Launch the AI chatbot GUI
  python run.py demo                        Compile & run all AI-generated .vsp files
  python run.py demo clean                  Clear the AI chatbot output folder
"""

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

TEST_SUITES = {
    "type_checker":  "vesp/test/test_type_checker.py",
    "arrays":        "vesp/test/test_arrays.py",
    "comprehensive": "vesp/test/test_comprehensive.py",
    "ast":           "vesp/test/test.py",
}


def cmd_compile(args):
    subprocess.run(
        [sys.executable, "-m", "vesp.main"] + args,
        cwd=str(HERE),
    )


def cmd_test(args):
    if args:
        name = args[0]
        if name not in TEST_SUITES:
            print(f"Unknown test suite '{name}'. Available: {', '.join(TEST_SUITES)}")
            return
        target = TEST_SUITES[name]
    else:
        target = "vesp/test/"

    subprocess.run(
        [sys.executable, "-m", "pytest", target, "-v", "--tb=short"],
        cwd=str(HERE),
    )


def cmd_chat(_args):
    script = HERE / "vesp" / "AI_chatbot" / "chatbot.py"
    subprocess.run([sys.executable, str(script)], cwd=str(script.parent))


def cmd_demo(args):
    script = HERE / "vesp" / "AI_chatbot" / "run_demo.py"
    subprocess.run([sys.executable, str(script)] + args, cwd=str(script.parent))


COMMANDS = {
    "compile": cmd_compile,
    "test":    cmd_test,
    "chat":    cmd_chat,
    "demo":    cmd_demo,
}

USAGE = __doc__.strip()


def main():
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print(USAGE)
        return

    command = args[0]
    if command not in COMMANDS:
        print(f"Unknown command '{command}'.\n")
        print(USAGE)
        return

    COMMANDS[command](args[1:])


if __name__ == "__main__":
    main()
