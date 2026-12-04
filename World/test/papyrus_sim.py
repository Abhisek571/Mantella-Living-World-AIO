"""Runs World's Papyrus scripts offline: each one is turned into Python as it stands and works on a small made-up game (people who
carry gold, the saved values, the clock, the player's answers). Only what the scripts under test use is there; anything else
fails loudly."""
import ast
import json
import math
import re
import textwrap
from pathlib import Path

TYPES = {'int': int, 'float': float, 'bool': bool, 'string': str}
BLOCKS = {'If': 'if', 'ElseIf': 'elif', 'While': 'while'}


def text_of(value):
    if isinstance(value, bool):
        return 'True' if value else 'False'
    return f'{value:.6f}' if isinstance(value, float) else str(value)


def add(left, right):
    return text_of(left) + text_of(right) if isinstance(left, str) or isinstance(right, str) else left + right


def same(left, right):
    return left.lower() == right.lower() if isinstance(left, str) and isinstance(right, str) else left == right


def cast(value, kind):
    if kind in TYPES:
        return text_of(value) if kind == 'string' else TYPES[kind](value or 0)
    return value


class Papyrus(ast.NodeTransformer):
    """Python's operators where they differ from Papyrus: text with numbers, text without case, "x as type" (written x ** AS_type)."""

    def visit_BinOp(self, node):
        self.generic_visit(node)
        if isinstance(node.op, ast.Add):
            return call('add', node.left, node.right)
        if isinstance(node.op, ast.Pow):
            return call('cast', node.left, ast.Constant(node.right.id[3:]))
        return node

    def visit_AugAssign(self, node):
        value = ast.BinOp(ast.Name(node.target.id, ast.Load()), node.op, node.value)
        return ast.Assign([node.target], self.visit(value))

    def visit_Compare(self, node):
        self.generic_visit(node)
        if isinstance(node.ops[0], (ast.Eq, ast.NotEq)):
            equal = call('same_text', node.left, node.comparators[0])
            return equal if isinstance(node.ops[0], ast.Eq) else ast.UnaryOp(ast.Not(), equal)
        return node


def call(name, *args):
    return ast.Call(ast.Name(name, ast.Load()), list(args), [])


def expression(code):
    """One line's code; text in quotes is left alone."""
    parts = re.split(r'("(?:\\.|[^"\\])*")', code)
    for i in range(0, len(parts), 2):
        part = parts[i].replace('&&', ' and ').replace('||', ' or ')
        part = re.sub(r'!(?!=)', ' not ', part)
        part = re.sub(r'\bas (\w+)', r'** AS_\1', part)
        part = re.sub(r'\bnew \w+\[(\w+)\]', r'[None] * \1', part)
        part = re.sub(r'\btrue\b', 'True', part)
        part = re.sub(r'\bfalse\b', 'False', part)
        parts[i] = re.sub(r'\bfrom\b', 'from_', part)
    return ''.join(parts).strip()


def parameters(listed):
    names = [p.strip().split(None, 1)[1] for p in listed.split(',') if p.strip()]
    return ', '.join(expression(n) for n in names)


def translate(source):
    source = re.sub(r'(?s)^(Scriptname[^\n]*\n)\{.*?\}', r'\1', source.replace('\r', ''))
    source = re.sub(r'\\\n\s*', ' ', source)
    head, body, depth, script_vars = [], [], 0, []
    for raw in source.split('\n'):
        line = re.sub(r'^((?:"(?:\\.|[^"\\])*"|[^";])*);.*$', r'\1', raw).strip()
        if not line or line.startswith('Scriptname'):
            continue
        start = re.match(r'(?:[\w\[\]]+ )?(?:Function|Event) (\w+)\((.*)\)(?: global)?$', line)
        variable = re.match(r'(?:int|float|bool|string|Actor)(?:\[\])? (?:Property )?(\w+) = (.*?)(?: AutoReadOnly)?$', line)
        word = re.match(r'\w*', line)[0]
        if start:
            body.append(f'def {start[1]}({parameters(start[2])}):\n    global {", ".join(script_vars) or "_"}')
            depth = 1
        elif depth == 0 and variable:
            script_vars.append(variable[1])
            head.append(f'{variable[1]} = {expression(variable[2])}')
        elif word in ('EndFunction', 'EndEvent'):
            depth = 0
        elif word in ('EndIf', 'EndWhile'):
            depth -= 1
        elif word in BLOCKS:
            inner = depth - (word == 'ElseIf')
            body.append('    ' * inner + f'{BLOCKS[word]} {expression(line[len(word):])}:')
            depth = inner + 1
        elif word == 'Else':
            body.append('    ' * (depth - 1) + 'else:')
        elif word == 'Return':
            body.append('    ' * depth + f'return {expression(line[6:])}')
        else:
            line = re.sub(r'^[A-Za-z_]\w*(?:\[\])? (\w+)$', r'\1 = None', line)  # declared without a value
            declared = re.match(r'[A-Za-z_]\w*(?:\[\])? (\w+ = .*)$', line)
            body.append('    ' * depth + expression(declared[1] if declared else line))
    return '\n'.join(head + body)


class Person:
    def __init__(self, game, name, form_id, gold=0, teammate=False, child=False):
        self.game, self.name, self.form_id, self.gold = game, name, form_id, gold
        self.teammate, self.child, self.dead, self.loaded, self.distance, self.rank = teammate, child, False, True, 100.0, -2

    def GetDisplayName(self): return self.name
    def GetFormID(self): return self.form_id
    def GetItemCount(self, form): return self.gold
    def AddItem(self, form, count=1, silent=False): self.gold += count
    def RemoveItem(self, form, count=1, silent=False, to=None): self.gold -= count
    def IsPlayerTeammate(self): return self.teammate
    def IsChild(self): return self.child
    def IsDead(self): return self.dead
    def IsInCombat(self): return False
    def IsBleedingOut(self): return False
    def Is3DLoaded(self): return self.loaded
    def GetDistance(self, other): return self.distance
    def GetFactionRank(self, faction): return self.rank


class Storage:
    """StorageUtil: values per form (None: the save itself), keys without case."""

    def __init__(self):
        self.data = {}

    def _get(self, kind, form, key, missing):
        return self.data.get((kind, form, key.lower()), missing)

    def GetIntValue(self, f, k, missing=0): return self._get('i', f, k, missing)
    def GetFloatValue(self, f, k, missing=0.0): return self._get('f', f, k, missing)
    def GetStringValue(self, f, k, missing=''): return self._get('s', f, k, missing)
    def GetFormValue(self, f, k, missing=None): return self._get('o', f, k, missing)
    def SetIntValue(self, f, k, v): self.data['i', f, k.lower()] = int(v)
    def SetFloatValue(self, f, k, v): self.data['f', f, k.lower()] = float(v)
    def SetStringValue(self, f, k, v): self.data['s', f, k.lower()] = v
    def SetFormValue(self, f, k, v): self.data['o', f, k.lower()] = v
    def UnsetIntValue(self, f, k): self.data.pop(('i', f, k.lower()), None)
    def UnsetFloatValue(self, f, k): self.data.pop(('f', f, k.lower()), None)
    def UnsetStringValue(self, f, k): self.data.pop(('s', f, k.lower()), None)

    def AdjustIntValue(self, f, k, by):
        self.SetIntValue(f, k, self.GetIntValue(f, k) + by)
        return self.GetIntValue(f, k)

    def ClearAllObjPrefix(self, form, prefix):
        for key in [k for k in self.data if k[1] is form and k[2].startswith(prefix.lower())]:
            del self.data[key]

    def _list(self, kind, f, k): return self.data.setdefault((kind, f, k.lower()), [])

    def _add(self, kind, f, k, v, duplicate=True):
        rows = self._list(kind, f, k)
        if not duplicate and v in rows:
            return -1
        rows.append(v)
        return len(rows) - 1

    def _remove(self, kind, f, k, v, every=False):
        rows = self._list(kind, f, k)
        while v in rows:
            rows.remove(v)

    def __getattr__(self, name):
        """The list functions: IntListAdd, FormListGet, StringListCount and so on."""
        found = re.fullmatch(r'(Int|Form|String)List(\w+)', name)
        if not found:
            raise AttributeError(name)
        kind = 'list' + found[1]
        return {'Add': lambda f, k, v, d=True: self._add(kind, f, k, v, d),
                'Remove': lambda f, k, v, e=False: self._remove(kind, f, k, v, e),
                'RemoveAt': lambda f, k, i: self._list(kind, f, k).pop(i),
                'Get': lambda f, k, i: self._list(kind, f, k)[i],
                'Find': lambda f, k, v: self._list(kind, f, k).index(v) if v in self._list(kind, f, k) else -1,
                'Count': lambda f, k: len(self._list(kind, f, k)),
                'Clear': lambda f, k: self._list(kind, f, k).clear()}[found[2]]


class Files:
    """JsonUtil's path functions on files kept here as Python values."""

    def __init__(self):
        self.files = {}

    def _at(self, file, path):
        value = self.files.get(file)
        for name, index in re.findall(r'\.(\w+)|\[(\d+)\]', path):
            try:
                value = value[name] if name else value[int(index)]
            except (KeyError, IndexError, TypeError):
                return None
        return value

    def JsonExists(self, file): return file in self.files
    def Load(self, file): return True
    def Save(self, file): return True
    def Unload(self, file, save=True, minify=False): return True
    def GetPathStringValue(self, file, path, missing=''): return v if isinstance(v := self._at(file, path), str) else missing
    def GetPathIntValue(self, file, path, missing=0): return int(v) if isinstance(v := self._at(file, path), (int, float)) else missing
    def GetPathFloatValue(self, file, path, missing=0.0): return float(v) if isinstance(v := self._at(file, path), (int, float)) else missing
    def PathCount(self, file, path): return len(v) if isinstance(v := self._at(file, path), list) else -1
    def ClearPathIndex(self, file, path, index): self._at(file, path).pop(index)
    def SetRawPathValue(self, file, path, raw): self.files.setdefault(file, {})[path.strip('.')] = json.loads(raw)


class Namespace:
    def __init__(self, **members):
        self.__dict__.update(members)


class Game:
    """The made-up game with the given scripts loaded: game.Name is the script of that name."""

    def __init__(self, folder, scripts, **fakes):
        self.day, self.real, self.answers, self.boxes, self.notes, self.events = 100.0, 10.0, [], [], [], []
        self.storage, self.json, self.forms = Storage(), Files(), {}
        self.player = Person(self, 'Kai', 0x14, gold=5000)
        quiet = Namespace(IsRunning=lambda: False)
        world = {
            'StorageUtil': self.storage, 'JsonUtil': self.json, 'add': add, 'same_text': same, 'cast': cast, 'PlayerRef': self.player,
            'Math': Namespace(Floor=math.floor, Ceiling=math.ceil, Abs=abs, LogicalAnd=lambda a, b: a & b, LogicalOr=lambda a, b: a | b,
                              LeftShift=lambda a, by: a << by, RightShift=lambda a, by: a >> by),
            'Utility': Namespace(GetCurrentGameTime=lambda: self.day, GetCurrentRealTime=lambda: self.real, Wait=lambda s: None,
                                 IsInMenuMode=lambda: False),
            'Game': Namespace(GetPlayer=lambda: self.player, GetFormFromFile=lambda form, plugin: self.forms.get((form, plugin), quiet)),
            'Debug': Namespace(Notification=self.notes.append),
            'StringUtil': Namespace(GetLength=len, Substring=lambda s, at, n=0: s[at:at + n] if n else s[at:], GetNthChar=lambda s, at: s[at],
                                    Find=lambda s, what, at=0: s.lower().find(what.lower(), at)),
            'SkyMessage': Namespace(Show=self.show), 'RegisterForSingleUpdate': lambda s: None,
            'RegisterForSingleUpdateGameTime': lambda h: None, 'RegisterForModEvent': lambda event, name: None, **fakes}
        for name in scripts:
            module = dict(world)
            code = translate(Path(folder, name + '.psc').read_text(encoding='utf-8'))
            tree = ast.fix_missing_locations(Papyrus().visit(ast.parse(textwrap.dedent(code))))
            exec(compile(tree, name, 'exec'), module)
            self.forms[name] = script = Namespace()
            script.__dict__ = module
            setattr(self, name, script)
        for name in scripts:
            for other in scripts:
                getattr(self, name).__dict__[other] = getattr(self, other)

    def person(self, name, **values):
        return Person(self, name, 0x1000 + len(name) * 7 + sum(map(ord, name)), **values)

    def show(self, text, *buttons):
        """Presses the next prepared answer; a box nobody expected, or without that button, is an error."""
        self.boxes.append((text, buttons))
        answer = self.answers.pop(0)
        if answer not in buttons:
            raise AssertionError(f'no button {answer!r} in {buttons}: {text}')
        return answer
