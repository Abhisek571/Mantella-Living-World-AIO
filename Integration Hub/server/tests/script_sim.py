"""More of the game for World's papyrus_sim.py, for tests that run the Hub's and Followers' scripts: arrays, empty If
blocks, JsonUtil with its copy in memory, and the plugins that are loaded. Not a test itself."""
import re
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'World' / 'test'))
import papyrus_sim  # noqa: E402

EMPTY = {'int': 0, 'float': 0.0, 'bool': False, 'string': ''}
_expression, _translate = papyrus_sim.expression, papyrus_sim.translate


class Array(list):
    """A Papyrus array: Length, and Find (-1 for not found)."""
    Length = property(len)

    def Find(self, value): return self.index(value) if value in self else -1


def expression(code):
    return _expression(re.sub(r'\bnew (\w+)\[(\w+)\]', r'new_array("\1", \2)', code))


def translate(source):
    """An If branch that holds only a comment needs a "pass" in Python."""
    lines = _translate(source).split('\n')
    out = []
    for line, following in zip(lines, lines[1:] + ['']):
        out.append(line)
        depth = len(line) - len(line.lstrip())
        if line.endswith(':') and len(following) - len(following.lstrip()) <= depth:
            out.append(' ' * (depth + 4) + 'pass')
    return '\n'.join(out)


papyrus_sim.expression, papyrus_sim.translate = expression, translate


class JsonFiles:
    """JsonUtil: disk holds {file: {key: value}}. The first read of a file takes a copy, and every later read and write is
    on that copy until it is unloaded, whatever somebody else writes to the disk."""

    def __init__(self):
        self.disk, self.copies, self.pending = {}, {}, set()

    def copy(self, file):
        return self.copies.setdefault(file, dict(self.disk.get(file, {})))

    def _set(self, file, key, value):
        self.copy(file)[key] = value
        self.pending.add(file)

    def _unset(self, file, key):
        self.copy(file).pop(key, None)
        self.pending.add(file)

    def Load(self, file): return bool(self.copy(file))
    def IsPendingSave(self, file): return file in self.pending

    def Save(self, file, minify=False):
        self.disk[file] = dict(self.copy(file))
        self.pending.discard(file)
        return True

    def Unload(self, file, save=True, minify=False):
        if save and file in self.pending:
            self.Save(file)
        self.copies.pop(file, None)
        self.pending.discard(file)
        return True

    def GetIntValue(self, file, key, missing=0): return int(self.copy(file).get(key, missing))
    def GetStringValue(self, file, key, missing=''): return self.copy(file).get(key, missing)
    def HasIntValue(self, file, key): return key in self.copy(file)
    SetIntValue = SetFloatValue = SetStringValue = _set
    UnsetIntValue = UnsetStringValue = _unset


class Global:
    """A GlobalVariable."""

    def __init__(self, value): self.value = value
    def GetValue(self): return float(self.value)
    def GetValueInt(self): return int(self.value)
    def SetValueInt(self, value): self.value = value


def functions(script, names):
    """Only these functions of a script file, for scripts too large to run whole."""
    source = script.read_text(encoding='utf-8')
    bodies = [re.search(rf'(?ms)^(?:\w+(?:\[\])? )?Function {name}\(.*?^EndFunction', source)[0] for name in names]
    return 'Scriptname ' + script.stem + '\n' + '\n\n'.join(bodies) + '\n'


def start(sources, plugins, **fakes):
    """A made-up game with these scripts ({name: source text}) and plugins ({file name: {FormID: form}}) loaded; it can
    be changed while the test runs. game.files is JsonUtil."""
    files = JsonFiles()
    started = {}
    game_script = papyrus_sim.Namespace(
        GetPlayer=lambda: started['game'].player, GetModCount=lambda: len(plugins), GetLightModCount=lambda: 0,
        GetModByName=lambda name: 1 if name in plugins else 255, GetLightModByName=lambda name: 65535,
        GetFormFromFile=lambda form, plugin: plugins.get(plugin, {}).get(form), QueryStat=lambda name: 0)
    text = papyrus_sim.Namespace(
        GetLength=len, GetNthChar=lambda s, at: s[at], Split=lambda s, by: Array(s.split(by)),
        Substring=lambda s, at, n=0: s[at:at + n] if n else s[at:], Find=lambda s, what, at=0: s.lower().find(what.lower(), at))
    utility = papyrus_sim.Namespace(GetCurrentGameTime=lambda: started['game'].day, RandomInt=lambda low, high: low)
    bits = papyrus_sim.Namespace(LogicalAnd=lambda a, b: a & b, RightShift=lambda a, by: a >> by, Sin=lambda a: 0.0, Cos=lambda a: 1.0)
    with tempfile.TemporaryDirectory() as folder:
        for name, source in sources.items():
            Path(folder, name + '.psc').write_text(source, encoding='utf-8')
        game = papyrus_sim.Game(folder, list(sources), **{
            'JsonUtil': files, 'Game': game_script, 'Utility': utility, 'StringUtil': text, 'Math': bits,
            'new_array': lambda kind, size: Array([EMPTY.get(kind)] * size), **fakes})
    started['game'], game.files = game, files
    game.storage.HasIntValue = lambda form, key: ('i', form, key.lower()) in game.storage.data
    return game
