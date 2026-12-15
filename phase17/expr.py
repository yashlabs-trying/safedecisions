"""Restricted typed expression AST for learned rules.

The representation is deliberately tiny and total: constructors, evaluator, renderer to
the existing SafeDecisions Graph IR expression grammar, and structural utilities. No
Python code generation or ``eval`` of generated text is used anywhere.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Dict, Iterable, Tuple

Expr = tuple

BOOL_OPS = {"not", "and", "or", "imp", "eq", "ne", "lt", "le", "gt", "ge"}
ARITH_OPS = {"neg", "add", "sub", "mul", "div", "mod"}


def Const(v: Any) -> Expr:
    return ("const", v)


def Var(name: str) -> Expr:
    return ("var", name)


def Param(name: str) -> Expr:
    return ("param", name)


def If(c: Expr, a: Expr, b: Expr) -> Expr:
    return ("if", c, a, b)


def Op(name: str, *args: Expr) -> Expr:
    return (name, *args)


def const(v: Any) -> Expr:
    return ("const", v)


def is_const(e: Expr, v: Any = ...) -> bool:
    if not e or e[0] != "const":
        return False
    return True if v is ... else e[1] == v


def evaluate(e: Expr, env: Dict[str, Any]) -> Any:
    tag = e[0]
    if tag == "const":
        return e[1]
    if tag == "var":
        return env[e[1]]
    if tag == "param":
        return env["?" + e[1]]
    if tag == "not":
        return not bool(evaluate(e[1], env))
    if tag == "neg":
        return -evaluate(e[1], env)
    if tag == "if":
        return evaluate(e[2], env) if bool(evaluate(e[1], env)) else evaluate(e[3], env)
    a = evaluate(e[1], env)
    b = evaluate(e[2], env)
    if tag == "and":
        return bool(a) and bool(b)
    if tag == "or":
        return bool(a) or bool(b)
    if tag == "imp":
        return (not bool(a)) or bool(b)
    if tag == "eq":
        return a == b
    if tag == "ne":
        return a != b
    if tag == "lt":
        return a < b
    if tag == "le":
        return a <= b
    if tag == "gt":
        return a > b
    if tag == "ge":
        return a >= b
    if tag == "add":
        return a + b
    if tag == "sub":
        return a - b
    if tag == "mul":
        return a * b
    if tag == "div":
        if b == 0:
            raise ZeroDivisionError("expression division by zero")
        return a // b if isinstance(a, int) and isinstance(b, int) and not isinstance(a, bool) and not isinstance(b, bool) else a / b
    if tag == "mod":
        if b == 0:
            raise ZeroDivisionError("expression modulo by zero")
        return a % b
    raise ValueError(f"unknown expression tag {tag!r}")


def render(e: Expr) -> str:
    tag = e[0]
    if tag == "const":
        v = e[1]
        if isinstance(v, bool):
            return "true" if v else "false"
        if isinstance(v, float):
            return repr(v)
        return str(v)
    if tag == "var":
        return e[1]
    if tag == "param":
        return "?" + e[1]
    if tag == "not":
        return "!(" + render(e[1]) + ")"
    if tag == "neg":
        return "-(" + render(e[1]) + ")"
    if tag == "if":
        return f"(if {render(e[1])} then {render(e[2])} else {render(e[3])})"
    symbols = {
        "and": "&&",
        "or": "||",
        "imp": "=>",
        "eq": "==",
        "ne": "!=",
        "lt": "<",
        "le": "<=",
        "gt": ">",
        "ge": ">=",
        "add": "+",
        "sub": "-",
        "mul": "*",
        "div": "/",
        "mod": "%",
    }
    if tag in symbols:
        return "(" + render(e[1]) + " " + symbols[tag] + " " + render(e[2]) + ")"
    raise ValueError(f"unknown expression tag {tag!r}")


def size(e: Expr) -> int:
    if e[0] in ("const", "var", "param"):
        return 1
    if e[0] in ("not", "neg"):
        return 1 + size(e[1])
    if e[0] == "if":
        return 1 + size(e[1]) + size(e[2]) + size(e[3])
    return 1 + sum(size(x) for x in e[1:])


def variables(e: Expr) -> set:
    if e[0] == "var":
        return {e[1]}
    if e[0] in ("const", "param"):
        return set()
    if e[0] in ("not", "neg"):
        return variables(e[1])
    if e[0] == "if":
        return variables(e[1]) | variables(e[2]) | variables(e[3])
    out = set()
    for x in e[1:]:
        out |= variables(x)
    return out


def canonical(e: Expr) -> str:
    return render(e)


def children(e: Expr) -> Iterable[Expr]:
    tag = e[0]
    if tag in ("const", "var", "param"):
        return ()
    if tag in ("not", "neg"):
        return (e[1],)
    if tag == "if":
        return (e[1], e[2], e[3])
    return (e[1], e[2])


def substitute_vars(e: Expr, mapping: Dict[str, Expr]) -> Expr:
    tag = e[0]
    if tag == "var":
        return mapping.get(e[1], e)
    if tag in ("const", "param"):
        return e
    if tag in ("not", "neg"):
        return (tag, substitute_vars(e[1], mapping))
    if tag == "if":
        return ("if", substitute_vars(e[1], mapping), substitute_vars(e[2], mapping), substitute_vars(e[3], mapping))
    return (tag, *[substitute_vars(x, mapping) for x in e[1:]])


def rename_vars(e: Expr, mapping: Dict[str, str]) -> Expr:
    return substitute_vars(e, {k: ("var", v) for k, v in mapping.items()})


def structural_signature(e: Expr) -> str:
    """Signature with variable identities abstracted to positional placeholders."""
    names = sorted(variables(e))
    index = {n: f"${i}" for i, n in enumerate(names)}
    def walk(x: Expr) -> Expr:
        tag = x[0]
        if tag == "var":
            return ("var", index[x[1]])
        if tag in ("const", "param"):
            return x
        if tag in ("not", "neg"):
            return (tag, walk(x[1]))
        if tag == "if":
            return ("if", walk(x[1]), walk(x[2]), walk(x[3]))
        return (tag, *[walk(y) for y in x[1:]])
    return render(walk(e)) + "|" + ",".join(names)


@dataclass(frozen=True)
class CompiledPy:
    arity: Tuple[str, ...]
    fn: Any

    def __call__(self, env: Dict[str, Any]) -> Any:
        return self.fn(env)


def compile_py(e: Expr) -> CompiledPy:
    """Compile AST into closures without executing text or generated code."""
    tag = e[0]
    if tag == "const":
        v = e[1]
        return CompiledPy((), lambda env, v=v: v)
    if tag == "var":
        n = e[1]
        return CompiledPy((n,), lambda env, n=n: env[n])
    if tag == "param":
        n = "?" + e[1]
        return CompiledPy((n,), lambda env, n=n: env[n])
    if tag == "not":
        a = compile_py(e[1])
        return CompiledPy(a.arity, lambda env, a=a: not bool(a(env)))
    if tag == "neg":
        a = compile_py(e[1])
        return CompiledPy(a.arity, lambda env, a=a: -a(env))
    if tag == "if":
        c, t, f = compile_py(e[1]), compile_py(e[2]), compile_py(e[3])
        ar = tuple(sorted(set(c.arity) | set(t.arity) | set(f.arity)))
        return CompiledPy(ar, lambda env, c=c, t=t, f=f: t(env) if bool(c(env)) else f(env))
    a, b = compile_py(e[1]), compile_py(e[2])
    ar = tuple(sorted(set(a.arity) | set(b.arity)))
    if tag == "and":
        return CompiledPy(ar, lambda env, a=a, b=b: bool(a(env)) and bool(b(env)))
    if tag == "or":
        return CompiledPy(ar, lambda env, a=a, b=b: bool(a(env)) or bool(b(env)))
    if tag == "imp":
        return CompiledPy(ar, lambda env, a=a, b=b: (not bool(a(env))) or bool(b(env)))
    if tag == "eq":
        return CompiledPy(ar, lambda env, a=a, b=b: a(env) == b(env))
    if tag == "ne":
        return CompiledPy(ar, lambda env, a=a, b=b: a(env) != b(env))
    if tag == "lt":
        return CompiledPy(ar, lambda env, a=a, b=b: a(env) < b(env))
    if tag == "le":
        return CompiledPy(ar, lambda env, a=a, b=b: a(env) <= b(env))
    if tag == "gt":
        return CompiledPy(ar, lambda env, a=a, b=b: a(env) > b(env))
    if tag == "ge":
        return CompiledPy(ar, lambda env, a=a, b=b: a(env) >= b(env))
    if tag == "add":
        return CompiledPy(ar, lambda env, a=a, b=b: a(env) + b(env))
    if tag == "sub":
        return CompiledPy(ar, lambda env, a=a, b=b: a(env) - b(env))
    if tag == "mul":
        return CompiledPy(ar, lambda env, a=a, b=b: a(env) * b(env))
    if tag == "div":
        def _div(env, a=a, b=b):
            x, y = a(env), b(env)
            if y == 0:
                raise ZeroDivisionError("expression division by zero")
            return x // y if isinstance(x, int) and isinstance(y, int) and not isinstance(x, bool) and not isinstance(y, bool) else x / y
        return CompiledPy(ar, _div)
    if tag == "mod":
        def _mod(env, a=a, b=b):
            x, y = a(env), b(env)
            if y == 0:
                raise ZeroDivisionError("expression modulo by zero")
            return x % y
        return CompiledPy(ar, _mod)
    raise ValueError(f"unknown expression tag {tag!r}")
