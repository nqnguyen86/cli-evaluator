# Learning Python by Reading the CLI Proxy Project

This walks through Python concepts using the actual files in `src/cli_proxy/`. Read each lesson alongside the file it cites.

---

## Lesson 1 — `provider.py`: the building blocks

```python
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True)
class ProviderTurnResult:
    session_id: str
    response_text: str
    duration_ms: int | None = None
    duration_api_ms: int | None = None
```

### 1.1 `from X import Y`

Python ships with thousands of modules. You pull only what you need:

- `from dataclasses import dataclass` — grabs the `dataclass` decorator from the standard library.
- `from pathlib import Path` — grabs the `Path` class for filesystem paths.
- `from typing import Protocol` — grabs `Protocol` for "structural typing" (we'll see it below).

### 1.2 `from __future__ import annotations`

A compatibility flag. It tells Python: "treat all type hints as strings — don't evaluate them at runtime." Lets you write `int | None` even on older Pythons. Put it at the top of every file. You can ignore the why for now.

### 1.3 Type hints

```python
session_id: str
duration_ms: int | None = None
```

The part after `:` is a **type hint**. It's documentation + tooling — Python does **not** enforce it at runtime. Reading them:

- `str` → a string.
- `int | None` → an integer **or** `None`. The `|` means "either type."
- `= None` → default value if caller doesn't supply one.

Compare to TypeScript's `string`, `number | null`.

### 1.4 Classes

A `class` is a blueprint for an object that holds data + behavior:

```python
class ProviderTurnResult:
    session_id: str
    ...
```

You'd construct one like: `ProviderTurnResult(session_id="abc", response_text="hi")`.

### 1.5 `@dataclass(frozen=True)` — a decorator

```python
@dataclass(frozen=True)
class ProviderTurnResult:
    session_id: str
    response_text: str
```

A **decorator** (`@something`) wraps a class or function to add behavior automatically. `@dataclass`:

- Auto-writes the constructor (`__init__`) so you can do `ProviderTurnResult(session_id=..., response_text=...)`.
- Auto-writes `__repr__` (printable form), `__eq__` (equality).
- `frozen=True` makes the object **immutable** — you can't change `obj.session_id` after creation.

Without `@dataclass`, you'd manually write:

```python
class ProviderTurnResult:
    def __init__(self, session_id, response_text, duration_ms=None, duration_api_ms=None):
        self.session_id = session_id
        self.response_text = response_text
        ...
```

The decorator does that for you. **This is one of Python's killer features for clean code.**

### 1.6 `Protocol` — duck typing with type checking

```python
class Provider(Protocol):
    name: str
    def build_command(self, user_input: str, session_id: str | None) -> list[str]: ...
    def parse_output(self, stdout: str) -> ProviderTurnResult: ...
```

A `Protocol` describes **shape**: "anything with a `name` attribute and these two methods is a Provider." No inheritance needed. `ClaudeProvider` doesn't say `class ClaudeProvider(Provider)` — it just *happens* to match the shape, and that's enough.

The `...` (literally three dots, called "Ellipsis") is the body — it means "no implementation, this is just a signature." Like an interface in Java/TypeScript.

### 1.7 Method signatures

```python
def build_command(self, user_input: str, session_id: str | None) -> list[str]:
```

- `def` → defines a function.
- `self` → first parameter of every method, refers to the instance (like `this` in JS).
- `-> list[str]` → return type: a list of strings.

---

## Lesson 2 — `claude_provider.py`: real implementation

```python
class ClaudeProvider:
    name = "claude"

    def build_command(self, user_input: str, session_id: str | None) -> list[str]:
        cmd = ["claude", "-p", user_input]
        if session_id is not None:
            cmd.extend(["--resume", session_id])
        cmd.extend(["--output-format", "json"])
        return cmd
```

### 2.1 Lists

`["claude", "-p", user_input]` is a **list** — ordered, mutable. JS array equivalent.

- `cmd.extend([...])` → append multiple items in place.
- `cmd.append("x")` → append one item.
- `cmd[0]` → first element.

### 2.2 `is not None` vs `!= None`

Always use `is None` / `is not None` for `None` checks. `is` checks **identity** (same object); there's only one `None`, so this is the idiomatic Python check.

### 2.3 String literals

`"claude"` and `'claude'` are equivalent. F-strings (you'll see soon) interpolate variables: `f"hello {name}"`.

---

## Lesson 3 — `parse_output`: errors and dicts

```python
def parse_output(self, stdout: str) -> ProviderTurnResult:
    try:
        data = json.loads(stdout)
    except json.JSONDecodeError as e:
        raise ValueError(f"claude output is not valid JSON: {e}") from e
    return ProviderTurnResult(
        session_id=data["session_id"],
        response_text=data["result"],
        duration_ms=data.get("duration_ms"),
        duration_api_ms=data.get("duration_api_ms"),
    )
```

### 3.1 `try` / `except`

```python
try:
    risky_thing()
except SomeError as e:
    handle(e)
```

If `risky_thing` raises `SomeError`, jump to the handler. `as e` binds the exception object to `e`.

### 3.2 `raise ... from e`

`raise X from e` re-raises a new error while keeping the original cause attached. When you see the traceback, you see both: "this failed because that failed."

### 3.3 Dicts

`json.loads(stdout)` returns a **dict** (Python's hashmap). Two ways to read:

- `data["session_id"]` → required; raises `KeyError` if missing.
- `data.get("duration_ms")` → optional; returns `None` if missing.

This distinction is intentional: `session_id` and `result` are required so we want a crash if missing; the timing fields are optional.

### 3.4 Keyword arguments

```python
ProviderTurnResult(
    session_id=data["session_id"],
    response_text=data["result"],
    ...
)
```

You can pass arguments by **name** (`session_id=...`) instead of position. This is much clearer for objects with many fields. Python encourages it.

---

## Lesson 4 — `repl.py`: functions, defaults, callables

```python
def run_repl(
    *,
    provider: Provider,
    initial_session_id: str | None,
    run_subprocess: RunnerFn | None = None,
    read_input: Callable[[str], str] | None = None,
    out: TextIO | None = None,
) -> None:
```

### 4.1 The lone `*`

`*,` means **everything after it must be passed by keyword**. So callers must write `run_repl(provider=p, initial_session_id=None)`, not `run_repl(p, None)`. Prevents bugs where someone swaps argument order.

### 4.2 Function as a parameter

`run_subprocess: RunnerFn | None = None` — yes, you can pass functions as values. Python functions are first-class objects. `RunnerFn` was defined as:

```python
RunnerFn = Callable[[list[str]], "subprocess.CompletedProcess[str]"]
```

Read it as: "a callable that takes `list[str]` and returns `CompletedProcess[str]`." Lets us **inject** a fake function during tests.

### 4.3 The pattern of optional dependencies

```python
runner: RunnerFn = run_subprocess or _default_runner
```

The `or` short-circuit: if `run_subprocess` is `None` (falsy), use `_default_runner`. Common Python idiom for "use this default if not provided."

### 4.4 The main loop

```python
while True:
    try:
        user_input = console.input("> ")
    except EOFError:
        return
```

- `while True:` → infinite loop.
- `return` → exits the function (and the loop).
- `continue` → skip to the next iteration.
- `EOFError` → raised when user presses Ctrl-D / Ctrl-Z.

### 4.5 Sets

```python
_EXIT_WORDS = {"exit", "quit"}
if stripped.lower() in _EXIT_WORDS:
```

`{...}` is a **set** — unordered, no duplicates, fast `in` check. The leading underscore on `_EXIT_WORDS` is convention for "module-private — don't import me from outside."

### 4.6 String methods

`stripped = user_input.strip()` — removes leading/trailing whitespace. `.lower()` lowercases. Methods chain naturally: `user_input.strip().lower()`.

### 4.7 f-strings

```python
console.print(f"[dim]Session:[/dim] [cyan]{session_id}[/cyan]")
```

Anything inside `{...}` is evaluated as Python and inserted. `f"x={x}"` is the modern way to format strings.

### 4.8 Building lists conditionally

```python
parts = []
if parsed.duration_api_ms is not None:
    parts.append(f"API: {parsed.duration_api_ms}ms")
...
console.print(f"[dim]{' | '.join(parts)}[/dim]")
```

`" | ".join(parts)` → glue list items with `" | "` between them. Output: `API: 100ms | Claude: 200ms | Proxy: 300ms`.

---

## Lesson 5 — `main.py`: entry points and argparse

```python
def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv if argv is not None else sys.argv[1:])
    provider = ClaudeProvider()
    ...
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

### 5.1 Ternary expression

`argv if argv is not None else sys.argv[1:]` — Python's one-line `if/else`. Reads left-to-right: "use `argv` if it's not None, otherwise `sys.argv[1:]`."

### 5.2 List slicing

`sys.argv[1:]` — everything from index 1 onward. `sys.argv[0]` is the script name; `[1:]` skips it to get just the user's args. Slicing syntax: `list[start:stop:step]`.

### 5.3 The `if __name__ == "__main__":` idiom

Every Python file has a `__name__` variable.

- When you run `python main.py` directly, `__name__ == "__main__"`.
- When the file is *imported* by another file, `__name__ == "cli_proxy.main"`.

So this block runs **only when executed as a script**, not when imported. Standard pattern.

### 5.4 `argparse`

Standard library for parsing CLI flags. `p.add_argument("--resume", default=None)` registers a `--resume` flag. After `p.parse_args()`, you read `args.resume`.

---

## Lesson 6 — Security fixes: regex, exception flow, version constraints

After a security review we added three things to the codebase. Each touches a Python concept worth knowing.

### 6.1 Regular expressions — `re` module

**File:** `src/cli_proxy/claude_provider.py`

```python
import re

_SESSION_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]*$")

# ...later:
if not isinstance(session_id, str) or not _SESSION_ID_RE.fullmatch(session_id):
    raise ValueError(f"invalid session_id format: {session_id!r}")
```

A few things going on:

**Raw string literals.** `r"..."` means "treat backslashes literally — don't interpret them as Python escape sequences." Always use `r"..."` for regex patterns; otherwise `\d` would mean nothing to Python and you'd have to write `"\\d"`.

**Compile once, use many times.** `re.compile(...)` builds the regex object at import time and stores it in `_SESSION_ID_RE`. Using `re.compile` is faster than `re.fullmatch(pattern, s)` if you call it repeatedly, and it documents the pattern in one place.

**Reading the pattern `^[A-Za-z0-9][A-Za-z0-9-]*$`:**
- `^` start, `$` end (anchors — `fullmatch` enforces these implicitly, but explicit is fine).
- `[A-Za-z0-9]` first character must be a letter or digit (rejects leading `-`, which would look like a flag).
- `[A-Za-z0-9-]*` zero or more letters, digits, or hyphens.

**`fullmatch` vs `match` vs `search`:**
- `fullmatch(s)` — pattern must match the **entire** string. ✅ Use this for validation.
- `match(s)` — pattern must match the **start** of the string.
- `search(s)` — pattern must match **somewhere** in the string.

Beginners reach for `match` and get bitten by the fact that `match("abc", "abcd")` succeeds. `fullmatch` is what you want for "is this string this shape."

**`isinstance(x, str)`** — runtime type check. `data["session_id"]` came from JSON; in theory it could be a number or `null`. `isinstance` makes sure we got a string before passing it to `fullmatch` (which would crash on a non-string).

**`{session_id!r}` in the f-string** — the `!r` modifier calls `repr()` on the value, so a malicious string with whitespace or quotes shows up unambiguously in the error message: `'abc; rm -rf /'` (with the quotes) instead of `abc; rm -rf /` (which would be confusing in a log).

### 6.2 Module-level constants

```python
_DEFAULT_TIMEOUT_S = 300


def _default_runner(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd, capture_output=True, text=True, timeout=_DEFAULT_TIMEOUT_S
    )
```

Two conventions:

- **`UPPER_SNAKE_CASE`** is Python convention for "this is a constant; don't reassign it." Python doesn't *enforce* immutability — you could reassign `_DEFAULT_TIMEOUT_S = 9999` from anywhere — but other Python programmers will see the name and treat it as fixed.
- **Leading underscore** (`_DEFAULT_TIMEOUT_S`, `_default_runner`) is convention for "module-private." Tools like `from module import *` skip these; humans know not to import them from outside.

Why hoist `300` into a constant? Two reasons: it's named (a future reader sees `_DEFAULT_TIMEOUT_S` and knows what 300 means without context), and if you ever want to make it configurable, there's one place to change.

### 6.3 `try`/`except` with `continue` inside a loop

**File:** `src/cli_proxy/repl.py`

```python
while True:
    # ... read input ...

    cmd = provider.build_command(stripped, session_id)
    t0 = time.perf_counter()
    try:
        result = runner(cmd)
    except subprocess.TimeoutExpired:
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        console.print(
            f"[bold red]\\[error][/bold red] {provider.name} timed out "
            f"after {elapsed_ms}ms"
        )
        if turn == 0 and session_id is None:
            return
        continue
    elapsed_ms = int((time.perf_counter() - t0) * 1000)
```

Key flow points:

- The `try` block contains **only** the line that can raise (`runner(cmd)`). Don't wrap more than necessary — narrower `try` blocks are clearer about which call you're guarding.
- `except subprocess.TimeoutExpired:` matches **only** that exception class. Other exceptions still bubble up — that's good; you don't want to swallow bugs.
- Inside the handler:
  - `return` exits `run_repl` entirely (and the program ends).
  - `continue` skips to the next iteration of `while True:` — i.e., prompt the user again.
- After the `except` clause finishes (without `return` or `continue`), control flows past it to `elapsed_ms = ...`. This is why we recompute `elapsed_ms` outside the `try` for the success path — the variable scope is the whole function, but it isn't *set* unless we get there.

**The "return on first turn, continue on later turns" pattern** is intentional. On turn 0 with no resume, a failure usually means the `claude` binary itself is broken or misconfigured — there's no point looping. After turn 0, we have a working session, so a single bad turn is probably transient.

### 6.4 Version constraints in `pyproject.toml`

**File:** `pyproject.toml`

```toml
requires-python = ">=3.12"
dependencies = [
    "boto3>=1.34,<2",
    "rich>=13,<15",
]
```

`pyproject.toml` is the modern standard for declaring a Python project — equivalent to `package.json` in the JS world.

**Specifier syntax:**
- `>=1.34` — "1.34 or anything newer." Open-ended. Risky long-term.
- `<2` — "less than version 2." Caps at the next major version.
- `>=1.34,<2` — combine them: "1.34 ≤ version < 2.0". This is the **right** default.

Why cap? Most Python projects follow [SemVer](https://semver.org/): a major-version bump (`1.x → 2.x`) is allowed to break things. By writing `<2`, you tell pip "if `boto3` 2.0 ever ships and breaks me, don't install it without my consent." Without the cap, a clean install months from now could grab `boto3==2.5` and fail to import.

**`requires-python = ">=3.12"`** — this codebase needs Python 3.12 or newer. We bumped it because Python 3.12 fixed a security issue (CVE-2024-1874, the BatBadBut class) related to running `.bat`/`.cmd` files via `subprocess`. On Windows the `claude` binary is actually `claude.cmd`, so this fix matters for us.

You can check your installed version: `python --version`.

---

## What to try next

Pick one:

1. **Run it and break it.** Walk through `pytest`, then modify a test to fail and see the error.
2. **Decorators deep dive.** What `@dataclass` actually does under the hood, and how to write your own.
3. **Type system tour.** `Protocol`, `Optional`, generics, `TypeAlias`, with `provider.py` as the spine.
4. **The `subprocess` and `json` modules.** The two stdlib pieces this project leans on hardest.
5. **Testing with `pytest` + `MagicMock`.** Walk through `tests/test_repl.py` to see how dependency injection and mock side-effects let you test a REPL without spawning real processes.
