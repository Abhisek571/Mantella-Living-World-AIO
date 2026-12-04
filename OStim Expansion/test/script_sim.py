"""Runs this repository's Papyrus scripts offline through World's papyrus_sim.py: adds what scripts with properties, arrays
and key-based files need. Used by the OStim Expansion and Touch tests. No game needed."""
import os, re, sys, tempfile

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(REPO, 'World', 'test'))
import papyrus_sim  # noqa: E402
from papyrus_sim import Namespace  # noqa: E402

EMPTY = {'int': '0', 'float': '0.0', 'bool': 'false', 'string': '""'}
NOT_TYPES = {'Return', 'EndIf', 'Else', 'Scriptname', 'If', 'While', 'ElseIf', 'Function', 'Event'}


class Array(list):
    """A Papyrus array: fixed size, searched without case."""
    @property
    def Length(self): return len(self)

    def Find(self, what):
        return next((i for i, value in enumerate(self) if papyrus_sim.same(value, what)), -1)


class Storage(papyrus_sim.Storage):
    def HasFloatValue(self, f, k): return ('f', f, k.lower()) in self.data
    def UnsetFormValue(self, f, k): self.data.pop(('o', f, k.lower()), None)


class Files(papyrus_sim.Files):
    """JsonUtil's key functions too."""
    def _key(self, file, key, missing): return self.files.get(file, {}).get(key.lower(), missing)
    def GetIntValue(self, file, key, missing=0): return self._key(file, key, missing)
    def GetFloatValue(self, file, key, missing=0.0): return self._key(file, key, missing)
    def GetStringValue(self, file, key, missing=''): return self._key(file, key, missing)
    def _set(self, file, key, value): self.files.setdefault(file, {})[key.lower()] = value
    SetIntValue = SetFloatValue = SetStringValue = _set
    def UnsetStringValue(self, file, key): self.files.get(file, {}).pop(key.lower(), None)


class Global:
    def __init__(self, value): self.value = value
    def GetValue(self): return float(self.value)
    def GetValueInt(self): return int(self.value)


def prepared(source):
    """The same script with the forms papyrus_sim does not read rewritten: empty declarations, properties, new arrays."""
    lines = []
    for line in source.replace('\r', '').split('\n'):
        line = re.sub(r'\) Global\b', ') global', line)
        line = re.sub(r'\bnew (\w+)\[(\d+)\]', lambda m: f'NewArray({EMPTY.get(m[1], "None")}, {m[2]})', line)
        bare = re.match(r'(\s*)(\w+)(\[\])? (?:Property )?(\w+)(?: Auto)?\s*(?:;.*)?$', line)
        if bare and bare[2] not in NOT_TYPES:
            line = f'{bare[1]}int {bare[4]} = ' + ('None' if bare[3] else EMPTY.get(bare[2], 'None'))
        lines.append(line)
    return '\n'.join(lines)


def load(folder, names, **fakes):
    """A papyrus_sim.Game with the scripts loaded. forms[(id, plugin)] answers Game.GetFormFromFile (None when missing)."""
    storage, files, forms = Storage(), Files(), {}
    world = {'StorageUtil': storage, 'JsonUtil': files, 'NewArray': lambda value, size: Array([value] * size),
             'PapyrusUtil': Namespace(PushObjRef=lambda refs, ref: Array([*refs, ref]), ActorArray=lambda size, fill=None: Array([fill] * size),
                                      ResizeActorArray=lambda rows, size, fill=None: Array((rows + [fill] * size)[:size]),
                                      StringSplit=lambda text, mark=',': Array(text.split(mark))),
             'RegisterForMenu': lambda menu: None, 'RegisterForCrosshairRef': lambda: None,
             'Game': Namespace(GetPlayer=lambda: game.player, GetFormFromFile=lambda form, plugin: forms.get((form, plugin)),
                               IsPluginInstalled=lambda plugin: False, GetModByName=lambda plugin: 255,
                               GetLightModByName=lambda plugin: 65535), **fakes}
    with tempfile.TemporaryDirectory() as copies:
        for name in names:
            with open(os.path.join(folder, name + '.psc'), encoding='utf-8') as f:
                text = prepared(f.read())
            with open(os.path.join(copies, name + '.psc'), 'w', encoding='utf-8') as f:
                f.write(text)
        game = papyrus_sim.Game(copies, names, **world)
    for name in names:
        script = getattr(game, name)
        script.__dict__.update(self=script, Self=script)
    game.storage, game.json, game.forms = storage, files, forms
    return game
