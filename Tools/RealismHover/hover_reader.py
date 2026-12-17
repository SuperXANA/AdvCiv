"""Read just the five marked hover helpers, using mock Civ4 services.

This is a tiny interpreter for the statements used by this hover, not C++.
It has no compiler, eval, exec, member reflection, file or network primitives.
Unknown syntax fails the regression. Type checking, macros, ABI, colors and
Civ4 text rendering still require the game. See run_tests.py for the mocks.
"""
import operator
import re

MARK = "// XANA: 12-16-2026 Realism diplomatic hover (ChatGPT)"
TOKEN = re.compile(r'\s*(L?"[^"]*"|\w+(?:::\w+)*|->|==|!=|<=|>=|&&|\|\||\S)')
PRECEDENCE = {'||': 1, '&&': 2, '==': 3, '!=': 3, '<': 4, '>': 4,
              '<=': 4, '>=': 4, '+': 5}
BINARY = {'==': operator.eq, '!=': operator.ne, '>': operator.gt,
          '<': operator.lt, '>=': operator.ge, '<=': operator.le, '+': operator.add}


class Reader:
    """Parse a small, closed set of C++ expressions and statements into tuples."""
    def __init__(self, src):
        self.tokens = TOKEN.findall(src)[::-1]

    def take(self, word=None):
        if word is not None and self.tokens[-1] != word:
            raise SyntaxError((word, self.tokens[-8:][::-1]))
        return self.tokens.pop()

    def accept(self, word):
        if self.tokens[-1] != word:
            return False
        self.take()
        return True

    def paren(self):
        self.take('(')
        e = self.expr()
        self.take(')')
        return e

    def expr(self, minimum=0):
        t = self.take()
        if t == '!':
            e = ('!', self.expr(6))
        elif t == '(':
            e = self.expr()
            self.take(')')
        elif t.endswith('"'):
            e = ('literal', t.split('"')[1])
        elif t.isdigit():
            e = ('literal', int(t))
        else:
            e = ('name', t)
        while True:
            if self.accept('('):
                args = []
                if not self.accept(')'):
                    args.append(self.expr())
                    while self.accept(','):
                        args.append(self.expr())
                    self.take(')')
                e = ('call', e, args)
            elif self.accept('.') or self.accept('->'):
                e = ('member', e, self.take())
            elif self.accept('['):
                e = ('index', e, self.expr())
                self.take(']')
            elif PRECEDENCE.get(self.tokens[-1], -1) >= minimum:
                op = self.take()
                e = (op, e, self.expr(PRECEDENCE[op] + 1))
            elif minimum == 0 and self.accept('?'):
                yes = self.expr()
                self.take(':')
                e = ('?', e, yes, self.expr())
            else:
                return e

    def statement(self):
        if self.accept('{'):
            body = []
            while not self.accept('}'):
                body.append(self.statement())
            return ('block', body)
        if self.accept('if'):
            cond = self.paren()
            yes = self.statement()
            no = self.statement() if self.accept('else') else ('block', [])
            return ('if', cond, yes, no)
        if self.accept('switch'):
            cond = self.paren()
            self.take('{')
            cases = {}
            while not self.accept('}'):
                key = self.take() if self.accept('case') else self.take('default')
                self.take(':')
                body = []
                while self.tokens[-1] not in ('case', 'default', '}'):
                    body.append(self.statement())
                if body[-1][0] not in ('return', 'break'):
                    raise SyntaxError('Fallthrough not supported')
                cases[key] = ('block', body)
            return ('switch', cond, cases)
        if self.accept('return'):
            s = ('return', self.expr() if self.tokens[-1] != ';' else ('literal', None))
        elif self.accept('break'):
            s = ('break',)
        elif self.tokens[-2] == '=':
            name = self.take()
            self.take('=')
            s = ('assign', name, self.expr())
        else:
            s = ('do', self.expr())
        self.take(';')
        return s


def value(node, env):
    kind, a, *rest = node
    if kind == 'literal':
        return a
    if kind == 'name':
        return env[a]
    left = value(a, env)
    if kind == '!':
        return not left
    b = rest[0]
    if kind == 'call':
        return left(*(value(arg, env) for arg in b))
    if kind == 'member':
        if isinstance(left, str):
            return {'GetCString': lambda: left, 'empty': lambda: not left,
                    'compare': lambda start, size, text: left[start:start+size] != text}[b]
        return left[b]
    if kind == 'index':
        return left[value(b, env)]
    if kind == '?':
        return value(b if left else rest[1], env)
    if kind == '&&':
        return left and value(b, env)
    if kind == '||':
        return left or value(b, env)
    return BINARY[kind](left, value(b, env))


def execute(stmt, env):
    # A one-tuple represents a return, including a void return.
    kind, *args = stmt
    if kind == 'block':
        for child in args[0]:
            result = execute(child, env)
            if result is not None:
                return result
    elif kind == 'if':
        return execute(args[1] if value(args[0], env) else args[2], env)
    elif kind == 'switch':
        cases = {env[k]: v for k, v in args[1].items() if k != 'default'}
        return execute(cases.get(value(args[0], env), args[1]['default']), env)
    elif kind == 'assign':
        env[args[0]] = value(args[1], env)
    elif kind == 'do':
        value(args[0], env)
    elif kind == 'return':
        return (value(args[0], env),)
    elif kind != 'break':
        raise SyntaxError(kind)


class Hover:
    def __init__(self, source):
        if source.count(MARK) != 4:
            raise ValueError('Expected two bracketed Realism edits')
        _, body, before, hook, _ = source.split(MARK)
        if hook.strip() != 'appendRealismHover(szBuffer, kPlayer, eTargetPlayer, kGame.isDebugMode());':
            raise ValueError('Unexpected hover call')
        if 'getAttitudeString(' not in before or 'szBuffer.append(szBreakdown);' not in before:
            raise ValueError('Expected ordinary attitude breakdown before hover')
        self.keys = set(re.findall(r'"(TXT_KEY_REALISM_\w+)"', body))
        body = re.sub(r'/\*.*?\*/|//[^\n]*', '', body, flags=re.S)
        self.arrays = {}
        def array(match):
            self.arrays[match[1]] = re.findall(r'"(\w+)"', match[2])
            return ''
        body = re.sub(r'static char const\* const (\w+)\[\]\s*=\s*\{([^}]+)\};', array, body)
        body = re.sub(r'BOOST_STATIC_ASSERT\([^;]+;', '', body)
        body = body.replace('SETCOLR L"%s" ENDCOLR', '"%s"')
        body = body.replace('static_cast<AttitudeTypes>', '')
        body = re.sub(r'\b\w+ const&?\s+(\w+)\s*=(?!=)', r'\1 =', body)
        r = Reader(body)
        r.take('namespace')
        r.take('{')
        self.functions = {}
        while not r.accept('}'):
            if r.take() not in ('CvWString', 'void'):
                raise SyntaxError('Unexpected helper type')
            name = r.take()
            r.take('(')
            params = []
            while not r.accept(')'):
                t = r.take()
                if r.tokens[-1] in (',', ')'):
                    params.append(t)
                    r.accept(',')
            self.functions[name] = params, r.statement()
        if r.tokens or len(self.functions) != 5:
            raise SyntaxError('Expected exactly five complete helpers')

    def run(self, env, player, debug):
        env.update(self.arrays)
        def call(name, *args):
            params, body = self.functions[name]
            if len(params) != len(args):
                raise ValueError((name, params, args))
            local = env.copy()
            local.update(zip(params, args))
            result = execute(body, local)
            return result[0] if result else None
        for name in self.functions:
            env[name] = (lambda *args, name=name: call(name, *args))
        pieces = []
        call('appendRealismHover', {'append': pieces.append}, player, 1, debug)
        return ''.join(pieces).lstrip('\n')
