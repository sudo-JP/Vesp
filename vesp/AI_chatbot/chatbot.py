import tkinter as tk
from tkinter import scrolledtext
import os
import re
import json
import threading
import time
import urllib.request
import urllib.error

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

def load_api_key():
    env_path = os.path.join(SCRIPT_DIR, ".env")
    with open(env_path, "r") as f:
        for line in f:
            if line.startswith("GEMINI_API_KEY="):
                return line.strip().split("=", 1)[1]
    raise RuntimeError("GEMINI_API_KEY not found in .env")

VESP_REFERENCE = r"""
You are a VESP code generator. VESP is a custom programming language with a specific
compiler pipeline. You MUST output ONLY valid VESP source code that compiles without
errors. No markdown, no explanations, no backticks — raw VESP only.

================================================================================
  VESP LANGUAGE SPECIFICATION  (complete & authoritative)
================================================================================

1. LEXICAL STRUCTURE
--------------------

KEYWORDS (case-insensitive — "Set", "SET", "set" are all identical):
  set, to, display, while, do, if, then, else, function, take, return,
  int, float, str, bool, nothing, true, false, is, and, or, not,
  new, array, type

LITERALS:
  INT_LIT    : sequence of digits, e.g.  0  42  1000
  FLOAT_LIT  : digits.digits, e.g.  3.14  0.5  100.0
  STRING_LIT : double-quoted, supports backslash escapes: "hello"  "line\n"
  BOOL_LIT   : true | false
  NULL_LIT   : nothing

IDENTIFIERS:
  Start with a letter [a-zA-Z], followed by [a-zA-Z_0-9]*
  Must NOT clash with a keyword (keywords take priority).

OPERATORS:
  Arithmetic : +  -  *  /  %
  Comparison : <  <=  >  >=  is  (equality)  is not  (inequality)
  Logical    : and  or  not
  Unary      : -  (negation)   not  (boolean negation)

DELIMITERS: (  )  [  ]  ,  :  ..

COMMENTS:
  Full-line:  comment: this entire line is ignored  (case-insensitive prefix)
  Inline:     set x to 5 note: this part is stripped  (not inside strings)

INDENTATION:
  - Blocks are delimited by indentation (Python-style).
  - Exactly 4 spaces per indent level. Tabs are converted to 4 spaces.
  - Indentation MUST be a multiple of 4.

NEWLINES:
  Every statement ends with a newline. Semicolons are ignored/stripped.

OPERATOR PRECEDENCE (lowest to highest):
  1. or
  2. and
  3. not             (right-associative, unary)
  4. < <= > >= is is_not   (non-associative)
  5. + -             (left-associative)
  6. * / %           (left-associative)
  7. unary -         (right-associative)
  Parentheses ( ) override precedence.

2. TYPE SYSTEM
--------------

SCALAR TYPES:  int, float, str, bool
VOID TYPE:     nothing  (used as function return type when no value is returned)
ARRAY TYPES:   int[], float[], str[], bool[]

TYPE INFERENCE:
  Variable types are inferred from their assigned value. No explicit type
  annotation on variables — the compiler figures it out.

TYPE RULES FOR BINARY OPERATORS:
  Arithmetic (+, -, *, /, %):
    int    op int    -> int
    float  op float  -> float
    int    op float  -> float   (auto-promotion)
    float  op int    -> float   (auto-promotion)

  String concatenation (+):
    str + str -> str
    str + int -> str   (auto-converts int to string at RUNTIME in the C code)
    str + float -> str
    str + bool -> str
    int + str -> str   (auto-converts at RUNTIME)
    ** CRITICAL: The + operator between str and non-str types DOES work at
       runtime (the C codegen handles it), BUT the Python-level optimizer
       will CRASH if it tries to constant-fold "str + int" at compile time.
       THEREFORE: when concatenating a string with a non-string, ALWAYS store
       the non-string value in a variable first, so the optimizer does NOT
       try to fold it. **

    WRONG (will crash the optimizer):
      display "The number is " + 5

    CORRECT (variable prevents constant folding):
      set x to 5
      display "The number is " + x

    WRONG:
      display 10 + " is the answer"

    CORRECT:
      set x to 10
      display x + " is the answer"

  Comparison (< <= > >= ):
    Only on int, float (ordered types). Result: bool.

  Equality (is, is not):
    int is int -> bool
    float is float -> bool
    str is str -> bool
    bool is bool -> bool
    nothing is nothing -> bool
    Mismatched types: always false at runtime.

  Logical (and, or):
    bool and bool -> bool
    bool or bool -> bool

  Unary:
    -int   -> int
    -float -> float
    not bool -> bool

3. STATEMENTS
-------------

ASSIGNMENT:
  set <name> to <expression>

  Examples:
    set x to 10
    set name to "hello"
    set flag to true
    set pi to 3.14
    set result to add(3, 4)

DISPLAY (print to stdout with newline):
  display <expression>

  Examples:
    display x
    display "hello world"
    display x + y

RETURN (inside functions only):
  return <expression>

  Examples:
    return x + y
    return true
    return nothing

EXPRESSION STATEMENT (bare expression, typically a function call):
  <expression>

  Examples:
    greet("World")
    doSomething()

4. CONTROL FLOW
---------------

IF / ELSE IF / ELSE (multi-line, indented block):
  if <condition> then
      <body>
  else if <condition> then
      <body>
  else
      <body>

  - "then" is REQUIRED after if/else-if conditions.
  - "else" does NOT have "then".
  - Body is indented 4 spaces.
  - else-if and else are optional.

IF (one-line form):
  if <condition> then <simple_statement>

  Example:
    if x > 0 then display x

WHILE LOOP (multi-line):
  while <condition> do
      <body>

  - "do" is REQUIRED after the condition.
  - Body is indented 4 spaces.

WHILE (one-line form):
  while <condition> do <simple_statement>

  Example:
    while b is 0 do set b to 67

5. FUNCTIONS
------------

DEFINITION (two accepted syntax forms):
  Form 1: Function <name> take(<params>) return <type>
  Form 2: function take <name>(<params>) return <type>

  Parameters: name: type, name: type, ...
  Parameter types: int, float, str, bool, int[], float[], str[], bool[]
  Return type: int, float, str, bool, nothing

  Examples:
    Function add take(a: int, b: int) return int
        return a + b

    Function greet take(name: str) return nothing
        display "Hello " + name

    function take sumArr(a: int[], n: int) return int
        set total to 0
        set i to 1
        while i <= n do
            set total to total + a[i]
            set i to i + 1
        return total

  No-parameter function:
    Function noargs take() return nothing
        display "no args"

CALLING:
  <name>(<args>)

  Examples:
    display add(3, 4)
    greet("World")
    set result to isPrime(7)

  Functions must be DEFINED BEFORE they are called (forward declarations
  are generated, but the definition must appear in the source before
  any top-level call).

6. ARRAYS
---------

DECLARATION (1-indexed, start MUST be 1):
  set <name>[1..<size>] to new <type> array

  Examples:
    set arr[1..5] to new int array
    set arr[1..3] to new str array
    set n to 10
    set data[1..n] to new float array

ELEMENT ASSIGNMENT:
  set <name>[<index>] to <expression>

  Examples:
    set arr[1] to 10
    set arr[2] to "hello"

ELEMENT ACCESS:
  <name>[<index>]

  Examples:
    display arr[1]
    set x to arr[1] + arr[2]

ARRAY PARAMETERS: Use type[] syntax.
  function take printArr(a: str[], n: int) return nothing
      set i to 1
      while i <= n do
          display a[i]
          set i to i + 1

BOUNDS: Arrays are 1-indexed. Accessing index < 1 or > size causes a
runtime error ("array index out of bounds").

7. COMPLETE WORKING EXAMPLES
-----------------------------

EXAMPLE 1 — Simple addition function:
  function take add(a: int, b: int) return int
      return a + b
  display add(3, 4)

EXAMPLE 2 — Operators:
  set a to 10 + 5
  set b to 20 - 3
  set c to 4 * 2
  set d to 9 / 3
  set e to 10 % 3
  set f to a < b
  set g to a <= b
  set h to a > b
  set i to a >= b
  set j to a is b
  set k to a is not b
  set l to true and false
  set m to true or false
  set n to not true

EXAMPLE 3 — Mixed types and control flow:
  set a to 3.14
  set b to 0
  set c to not false
  if a is 3.14 then
      display a
  else if a is 420.0 then
      display b
  else
      display c
  while b is 0 do set b to 67
  function noargs take() return nothing
      display "no args"
  noargs()

EXAMPLE 4 — Prime checker with string concatenation:
  Function isPrime take(num: int) return bool
      If num <= 1 then
          Return false
      Set i to 2
      While i < num do
          If num % i is 0 then
              Return false
          Set i to i + 1
      Return true
  Function findPrime take(n: int) return nothing
      Set index to 1
      While index < n + 1 do
          If isPrime(index) is true then
              Display "Number " + index + " is prime"
          Else
              Display "Number " + index + " is not prime"
          Set index to index + 1
  findPrime(5)

EXAMPLE 5 — Array sum:
  function take sumArr(a: int[], n: int) return int
      set total to 0
      set i to 1
      while i <= n do
          set total to total + a[i]
          set i to i + 1
      return total
  set n to 4
  set arr[1..n] to new int array
  set arr[1] to 10
  set arr[2] to 20
  set arr[3] to 30
  set arr[4] to 40
  display sumArr(arr, n)

EXAMPLE 6 — String array:
  set arr[1..3] to new str array
  set arr[1] to "hello"
  set arr[2] to " "
  set arr[3] to "world"
  display arr[1] + arr[2] + arr[3]

EXAMPLE 7 — Array branching:
  set arr[1..3] to new int array
  set arr[1] to 10
  set arr[2] to 20
  set arr[3] to 30
  if arr[2] > arr[1] then
      display arr[2]
  else
      display arr[1]

EXAMPLE 8 — Nested indentation:
  set x to true
  set y to true
  set z to true
  if x then
      set a to 7
      if y then
          set b to 27
          if z then
              set c to 67
      set d to 4
  set e to 5

EXAMPLE 9 — Comments:
  comment: this entire line is ignored
  set x to 1
  Comment: case insensitive comment
  set y to 2 note: inline comment here
  set z to "note: this stays in the string"
  COMMENT: another case test
  display x

================================================================================
  CRITICAL RULES FOR CODE GENERATION
================================================================================

1. Output ONLY raw VESP code. No markdown fences. No explanations. No backticks.
2. Use exactly 4 spaces for each indent level.
3. End the program with a newline.
4. NEVER concatenate a string literal directly with a numeric/bool literal using +.
   Always store the non-string value in a variable first. The compiler optimizer
   will crash on constant expressions like "text" + 5 or 42 + "text".
5. Functions must be defined before they are called at the top level.
6. Array indices start at 1, and declarations must start with 1.. (e.g. arr[1..n]).
7. Use "is" for equality, "is not" for inequality (not == or !=).
8. Use "then" after if/else-if conditions, "do" after while conditions.
9. Parameter types MUST be specified in function definitions (name: type).
10. Return types MUST be specified: return int, return bool, return nothing, etc.
"""


MODELS = [
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-2.0-flash-lite",
    "gemini-2.0-flash",
]


def call_gemini(api_key, prompt, status_cb=None):
    body = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}]
    }).encode("utf-8")

    last_error = None
    for model in MODELS:
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent?key={api_key}"
        )
        req = urllib.request.Request(
            url, data=body,
            headers={"Content-Type": "application/json"},
            method="POST"
        )
        try:
            if status_cb:
                status_cb(f"Trying {model}...\n")
            with urllib.request.urlopen(req, timeout=90) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            return data["candidates"][0]["content"]["parts"][0]["text"]
        except urllib.error.HTTPError as e:
            err_body = ""
            try:
                err_body = e.read().decode("utf-8", errors="replace")
            except Exception:
                pass
            last_error = f"HTTP {e.code}: {err_body or e}"
            if e.code == 429:
                if status_cb:
                    status_cb(f"{model} quota exhausted, trying next...\n")
                continue
            else:
                raise RuntimeError(last_error) from None
        except Exception as e:
            last_error = str(e)
            if status_cb:
                status_cb(f"{model} failed: {e}, trying next...\n")
            continue

    raise RuntimeError(f"All models exhausted. Last error: {last_error}")


BG        = "#1e1e2e"
BG_DARK   = "#11111b"
SURFACE   = "#181825"
OVERLAY   = "#313244"
TEXT      = "#cdd6f4"
SUBTEXT   = "#a6adc8"
BLUE      = "#89b4fa"
GREEN     = "#a6e3a1"
YELLOW    = "#f9e2af"
RED       = "#f38ba8"
TEAL      = "#94e2d5"
LAVENDER  = "#b4befe"
BORDER    = "#45475a"
FONT      = "Segoe UI"
MONO      = "Consolas"


class VespChat:
    def __init__(self, root):
        self.root = root
        self.root.title("VESP Code Generator")
        self.root.geometry("720x620")
        self.root.configure(bg=BG_DARK)
        self.root.resizable(True, True)
        self.root.minsize(520, 400)

        self.api_key = load_api_key()

        header = tk.Frame(root, bg=BG, padx=20, pady=14)
        header.pack(fill=tk.X)

        title = tk.Label(
            header, text="VESP", font=(FONT, 22, "bold"),
            bg=BG, fg=LAVENDER
        )
        title.pack(side=tk.LEFT)

        title_sub = tk.Label(
            header, text="  Code Generator", font=(FONT, 22),
            bg=BG, fg=TEXT
        )
        title_sub.pack(side=tk.LEFT)

        sep = tk.Frame(root, bg=BORDER, height=1)
        sep.pack(fill=tk.X)

        subtitle = tk.Label(
            root, text="Describe the program you want to build",
            font=(FONT, 10), bg=BG_DARK, fg=SUBTEXT, pady=8
        )
        subtitle.pack()

        log_frame = tk.Frame(root, bg=BORDER, padx=1, pady=1)
        log_frame.pack(padx=16, fill=tk.BOTH, expand=True)

        self.chat_log = scrolledtext.ScrolledText(
            log_frame, wrap=tk.WORD, state=tk.DISABLED,
            font=(MONO, 10), bg=SURFACE, fg=TEXT,
            insertbackground=TEXT, relief=tk.FLAT,
            padx=14, pady=14, spacing3=2,
            borderwidth=0, highlightthickness=0
        )
        self.chat_log.pack(fill=tk.BOTH, expand=True)
        self.chat_log.tag_configure("user", foreground=BLUE, font=(MONO, 10, "bold"))
        self.chat_log.tag_configure("bot", foreground=GREEN)
        self.chat_log.tag_configure("info", foreground=YELLOW)
        self.chat_log.tag_configure("error", foreground=RED, font=(MONO, 10, "bold"))
        self.chat_log.tag_configure("divider", foreground=BORDER)

        bottom = tk.Frame(root, bg=BG_DARK, pady=10)
        bottom.pack(fill=tk.X, padx=16)

        entry_frame = tk.Frame(bottom, bg=OVERLAY, padx=2, pady=2)
        entry_frame.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 10))

        self.entry = tk.Entry(
            entry_frame, font=(FONT, 11), bg=OVERLAY, fg=TEXT,
            insertbackground=TEXT, relief=tk.FLAT,
            borderwidth=0, highlightthickness=0
        )
        self.entry.pack(fill=tk.X, ipady=8, padx=8)
        self.entry.bind("<Return>", lambda e: self.send())
        self.entry.focus_set()

        self.send_btn = tk.Button(
            bottom, text="Generate", font=(FONT, 10, "bold"),
            bg=LAVENDER, fg=BG_DARK, activebackground=BLUE,
            activeforeground=BG_DARK, relief=tk.FLAT,
            padx=20, pady=8, cursor="hand2", command=self.send
        )
        self.send_btn.pack(side=tk.RIGHT)

        status_bar = tk.Frame(root, bg=BG, height=24)
        status_bar.pack(fill=tk.X, side=tk.BOTTOM)
        self.status_label = tk.Label(
            status_bar, text="Ready", font=(FONT, 8),
            bg=BG, fg=SUBTEXT, padx=16, pady=2
        )
        self.status_label.pack(side=tk.LEFT)

        self.append_log("Welcome! Type a description and press Generate.\n", "info")
        self.append_log("-" * 56 + "\n", "divider")

    def _set_status(self, text):
        self.status_label.configure(text=text)

    def append_log(self, text, tag=None):
        self.chat_log.configure(state=tk.NORMAL)
        if text.startswith("\r"):
            last_nl = self.chat_log.search("\n", "end-1c", stopindex="1.0", backwards=True)
            if last_nl:
                self.chat_log.delete(last_nl + "+1c", tk.END)
            text = text[1:]
        self.chat_log.insert(tk.END, text, tag)
        self.chat_log.see(tk.END)
        self.chat_log.configure(state=tk.DISABLED)

    def send(self):
        prompt = self.entry.get().strip()
        if not prompt:
            return
        self.entry.delete(0, tk.END)
        self.append_log(f"> {prompt}\n\n", "user")
        self.send_btn.configure(state=tk.DISABLED)
        self.entry.configure(state=tk.DISABLED)
        self._set_status("Generating...")
        threading.Thread(target=self._generate, args=(prompt,), daemon=True).start()

    def _generate(self, prompt):
        try:
            self.root.after(0, lambda: self.append_log("Generating VESP code...\n", "info"))
            full_prompt = VESP_REFERENCE + "\nUser request: " + prompt

            def _status(msg):
                self.root.after(0, lambda m=msg: self.append_log(m, "info"))

            raw = call_gemini(self.api_key, full_prompt, status_cb=_status)
            code = raw.strip()
            code = re.sub(r"^```[a-zA-Z]*\n?", "", code)
            code = re.sub(r"\n?```$", "", code)
            code = code.strip() + "\n"

            safe_name = re.sub(r"[^a-zA-Z0-9]+", "_", prompt[:40]).strip("_").lower()
            filename = f"{safe_name}.vsp"
            out_dir = os.path.join(SCRIPT_DIR, "output")
            os.makedirs(out_dir, exist_ok=True)
            out_path = os.path.join(out_dir, filename)
            with open(out_path, "w") as f:
                f.write(code)

            def _update():
                self.append_log(f"{code}\n", "bot")
                self.append_log(f"Saved to output/{filename}\n", "info")
                self.append_log("-" * 56 + "\n", "divider")
                self.send_btn.configure(state=tk.NORMAL)
                self.entry.configure(state=tk.NORMAL)
                self.entry.focus_set()
                self._set_status(f"Saved: output/{filename}")

            self.root.after(0, _update)

        except Exception as exc:
            def _err():
                self.append_log(f"Error: {exc}\n\n", "error")
                self.append_log("-" * 56 + "\n", "divider")
                self.send_btn.configure(state=tk.NORMAL)
                self.entry.configure(state=tk.NORMAL)
                self._set_status("Error — try again")

            self.root.after(0, _err)


if __name__ == "__main__":
    root = tk.Tk()
    VespChat(root)
    root.mainloop()
