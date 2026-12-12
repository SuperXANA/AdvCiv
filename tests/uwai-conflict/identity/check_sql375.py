"""Check fixture SQL against the vendored 3.7.5 Lemon parser without building C.

This is a syntax test for the traced subset only. The host engine runs the SQL.
A token can shift onto the stack, reduce a grammar rule, accept or fail. The
offsets and fallback tokens come directly from sqlite/parse.c.
"""

from pathlib import Path
import re
import sqlite3
import unittest
from unittest.mock import patch


OPERATORS = dict(zip(
    "; ( ) , . ? = == != <> > < >= <= + - * / % || & | ~ << >>".split(),
    "SEMI LP RP COMMA DOT VARIABLE EQ EQ NE NE GT LT GE LE PLUS MINUS STAR "
    "SLASH REM CONCAT BITAND BITOR BITNOT LSHIFT RSHIFT".split()))
LEX = re.compile(r"""(?P<skip>\s+|--[^\n]*|/\*[\s\S]*?\*/)|
    (?P<STRING>'(?:''|[^'])*')|(?P<ID>"(?:""|[^"])*"|\[[^\]]*\])|
    (?P<BLOB>[xX]'(?:[0-9a-fA-F]{2})*')|
    (?P<FLOAT>(?:[0-9]+\.[0-9]*|\.[0-9]+)(?:[eE][+-]?[0-9]+)?|[0-9]+[eE][+-]?[0-9]+)|
    (?P<INTEGER>[0-9]+)|
    (?P<VARIABLE>\?[0-9]*|[:@\$][a-zA-Z0-9_]+)|
    (?P<word>[a-zA-Z_][a-zA-Z0-9_]*)|
    (?P<op><>|<=|>=|==|!=|\|\||<<|>>|[;,().=<>+*/%&|~-])""", re.X)
NONKEYS = set(OPERATORS.values()) | set("ANY STRING INTEGER FLOAT BLOB REGISTER".split())
ALIASES = {"COLUMN": "COLUMNKW", "AUTOINCREMENT": "AUTOINCR", "TEMPORARY": "TEMP",
           **dict.fromkeys("LEFT RIGHT FULL OUTER INNER CROSS NATURAL".split(), "JOIN_KW"),
           **dict.fromkeys("LIKE GLOB REGEXP".split(), "LIKE_KW"),
           **dict.fromkeys("CURRENT_TIME CURRENT_DATE CURRENT_TIMESTAMP".split(), "CTIME_KW")}


def tokens(sql, ids):
    pos, kind = 0, None
    while pos < len(sql):
        m = LEX.match(sql, pos)
        if not m:
            raise ValueError(f"unsupported token near {sql[pos:pos+25]!r}")
        pos, raw = m.end(), m.group()
        if m.lastgroup == "skip":
            continue
        kind = m.lastgroup
        if kind == "word":
            key = raw.upper()
            kind = ALIASES.get(key, key if key in ids and key not in NONKEYS else "ID")
        elif kind == "op":
            kind = OPERATORS[raw]
        yield ids[kind], raw
    if kind != "SEMI":
        yield ids["SEMI"], ";"
    yield 0, "end of input"


def grammar(path):
    src = re.sub(r"/\*.*?\*/", "", Path(path).read_text(encoding="latin1"), flags=re.S)

    def array(name):
        return src.split(name + "[] = {", 1)[1].split("};", 1)[0]

    def ints(name):
        return list(map(int, re.findall(r"-?\d+", array(name))))

    states, rules = (int(re.search(r"#define " + k + r" +(\d+)", src)[1])
                     for k in ("YYNSTATE", "YYNRULE"))
    names = re.findall(r'"([^"]+)"', array("yyTokenName"))
    ids = {name: idx for idx, name in enumerate(names[:names.index("error")])}
    action, lookahead = ints("yy_action"), ints("yy_lookahead")
    shift, reduce = ints("yy_shift_ofst"), ints("yy_reduce_ofst")
    default, fallback, info = ints("yy_default"), ints("yyFallback"), ints("yyRuleInfo")
    if len(info) != 2 * rules or len(default) != states or (states, rules) != (630, 329):
        raise ValueError("unexpected parser tables")

    def lookup(offset, symbol):
        i = offset + symbol
        if 0 <= i < len(action) and lookahead[i] == symbol:
            return action[i]
        return None

    def step(state, token):
        if state >= len(shift) or shift[state] == -74:
            return default[state]
        value = lookup(shift[state], token)
        if value is None and token:
            if token < len(fallback) and fallback[token]:
                return step(state, fallback[token])
            value = lookup(shift[state], ids["ANY"])
        return default[state] if value is None else value

    def check(sql):
        stack = [0]
        for token, raw in tokens(sql, ids):
            while True:
                n = step(stack[-1], token)
                if n < states:
                    stack.append(n)
                    break
                if n >= states + rules:
                    raise ValueError(f"3.7.5 grammar rejected token {raw!r}")
                i = 2 * (n - states)
                lhs, count = info[i:i+2]
                if count:
                    del stack[-count:]
                goto = lookup(reduce[stack[-1]], lhs)
                if goto == states + rules + 1 and token == 0:
                    return
                if goto is None or goto >= states:
                    raise ValueError("unexpected reduce action")
                stack.append(goto)
        raise ValueError("incomplete SQL")

    return check


def main():
    here = Path(__file__).resolve().parent
    sqlite = here.parents[2] / "CvGameCoreDLL/sqlite"
    if not re.search(r'#define SQLITE_VERSION_NUMBER +3007005\b',
                     (sqlite / "sqlite3.h").read_text(encoding="latin1")):
        raise ValueError("expected the pinned SQLite 3.7.5 sources")
    check = grammar(sqlite / "parse.c")
    for unsupported in ("SELECT", "WITH x AS (SELECT 1) SELECT * FROM x",
                        "INSERT INTO t VALUES(1),(2)", "UPDATE t SET a=1 RETURNING a"):
        try:
            check(unsupported)
        except ValueError:
            continue
        raise ValueError(f"unexpected acceptance of {unsupported!r}")
    statements = set()
    connect = sqlite3.connect

    def traced(*args, **kwargs):
        db = connect(*args, **kwargs)
        db.set_trace_callback(statements.add)
        return db

    with patch.object(sqlite3, "connect", traced):
        suite = unittest.defaultTestLoader.discover(str(here))
        if not unittest.TextTestRunner().run(suite).wasSuccessful():
            raise SystemExit(1)
    if not any("UPDATE rc_wars" in sql for sql in statements):
        raise ValueError("missing migration SQL trace")
    for sql in sorted(statements):
        try:
            check(sql)
        except ValueError as err:
            raise ValueError(f"{err}: {sql}") from err
    print(f"Host SQLite {sqlite3.sqlite_version}. The 3.7.5 grammar accepted "
          f"{len(statements)} distinct traced statements.")


if __name__ == "__main__":
    main()
