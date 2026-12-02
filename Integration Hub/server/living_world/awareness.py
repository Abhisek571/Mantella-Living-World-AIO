"""What an NPC knows, as levels from 1 to 5 per area (their village, their hold, Skyrim, Tamriel) and per topic.

Knowledge (the add-on) tags its facts with an area or topic and a depth, and sends a fact only to NPCs whose level
there is at least that depth, so a farmer is not handed ancient dragon lore and a court wizard still is.

Where the levels come from, cheapest first:
  user     set on the NPC page (sliders, Fill everything); kept in the user's Mantella folder
           (data/Skyrim/living_world_awareness.json, next to living_world_characters.json) and never overwritten by
           anything automatic
  auto     worked out from what is already known about the NPC (a Knowledge profile: job, standing, education,
           travel, era, race, and the game's groups): a template picked from lookup tables, then nudged. Recomputed on
           the fly (levels_for); saved only when a caller asks for it
  default  nothing known: the 'default' template

npc_key is the NPC page's own key, "name|race" in lower case (ui_overrides.npc_key), the same in every save.
Reads never raise: a missing or broken file reads as nothing saved."""
import json
import logging
import os
import threading

from . import lw_state
from .ui_overrides import user_folder

logger = logging.getLogger('Mantella')

PATH = os.path.join(user_folder(), 'data', 'Skyrim', 'living_world_awareness.json')
AREAS = ('village', 'hold', 'skyrim', 'tamriel')
TOPICS = ('politics', 'magic', 'daedra', 'ancient', 'underworld', 'wilds')
MIN_LEVEL, MAX_LEVEL = 1, 5
SOURCES = ('user', 'auto')
DEFAULT_TEMPLATE = 'default'

LEVEL_MEANINGS = {1: 'barely aware, only what everyone says', 2: 'knows what ordinary folk know',
                  3: 'well informed', 4: 'knows it in depth', 5: 'expert or first-hand, lore almost nobody has'}


def _levels(areas: tuple, topics: tuple) -> dict:
    return {'areas': dict(zip(AREAS, areas)), 'topics': dict(zip(TOPICS, topics))}


#                                 village hold skyrim tamriel   politics magic daedra ancient underworld wilds
TEMPLATES: dict[str, dict] = {
    'default':       _levels((4, 3, 2, 1), (2, 1, 1, 1, 1, 2)),
    'farmer':        _levels((5, 3, 2, 1), (2, 1, 1, 1, 1, 3)),
    'labourer':      _levels((5, 3, 2, 1), (2, 1, 1, 1, 2, 2)),
    'guard':         _levels((5, 4, 2, 1), (3, 1, 1, 1, 3, 2)),
    'soldier':       _levels((3, 3, 4, 2), (4, 1, 1, 1, 2, 3)),
    'merchant':      _levels((5, 4, 3, 2), (3, 1, 1, 1, 2, 2)),
    'innkeeper':     _levels((5, 4, 3, 2), (3, 1, 1, 1, 3, 2)),
    'bard':          _levels((4, 4, 4, 3), (3, 2, 2, 3, 2, 2)),
    'priest':        _levels((4, 3, 3, 2), (2, 2, 4, 3, 1, 1)),
    'mage':          _levels((3, 3, 3, 2), (2, 4, 3, 3, 1, 2)),
    'court mage':    _levels((4, 4, 4, 3), (4, 5, 4, 4, 1, 2)),
    'scholar':       _levels((3, 3, 4, 4), (3, 4, 3, 5, 1, 2)),
    'noble':         _levels((4, 5, 4, 3), (4, 2, 1, 2, 2, 1)),
    'jarl':          _levels((5, 5, 4, 3), (5, 2, 2, 2, 2, 2)),
    'thief':         _levels((5, 4, 3, 2), (2, 1, 1, 1, 5, 2)),
    'hunter':        _levels((4, 4, 3, 1), (1, 1, 1, 1, 2, 5)),
    'child':         _levels((3, 2, 1, 1), (1, 1, 1, 1, 1, 2)),
    'vampire':       _levels((3, 3, 3, 2), (2, 3, 4, 3, 4, 3)),
    'ancient being': _levels((3, 4, 5, 5), (3, 5, 5, 5, 3, 4)),
}

RATE_SCHEMA_TEXT = (
    '{"template": one of ' + ', '.join(f'"{name}"' for name in TEMPLATES) + ', '
    '"areas": {' + ', '.join(f'"{area}": 1-5' for area in AREAS) + '}, '
    '"topics": {' + ', '.join(f'"{topic}": 1-5' for topic in TOPICS) + '}}. '
    'Areas: their own village or town, their hold and its capital, Skyrim as a whole, the rest of Tamriel. '
    'Topics: politics (rulers, war, the Thalmor), magic, daedra (Daedric Princes, cults, vampires), ancient (dragons, '
    'the Dragonborn, old Nord and Dwemer lore, Elder Scrolls), underworld (thieves, assassins, smuggling), wilds '
    '(beasts, the land, hunting). Levels: ' + '; '.join(f'{n} {text}' for n, text in LEVEL_MEANINGS.items()))

# --- deriving levels from a profile: template, then nudges, then floors, then caps -----------------------------------

# a Knowledge profession (or the game's job word) -> template
PROFESSION_TEMPLATES = {
    'commoner': 'default', 'farmer': 'farmer', 'miner': 'labourer', 'laborer': 'labourer', 'labourer': 'labourer',
    'servant': 'labourer', 'beggar': 'labourer', 'sailor': 'labourer', 'guard': 'guard', 'soldier': 'soldier',
    'mercenary': 'soldier', 'legionnaire': 'soldier', 'stormcloak': 'soldier', 'merchant': 'merchant',
    'caravan': 'merchant', 'trader': 'merchant', 'shopkeeper': 'merchant', 'blacksmith': 'merchant',
    'alchemist': 'merchant', 'courier': 'merchant', 'carriage_driver': 'merchant', 'innkeeper': 'innkeeper',
    'bard': 'bard', 'priest': 'priest', 'monk': 'priest', 'greybeard': 'priest', 'cultist': 'priest',
    'mage': 'mage', 'wizard': 'mage', 'necromancer': 'mage', 'court_wizard': 'court mage', 'scholar': 'scholar',
    'court': 'noble', 'noble': 'noble', 'steward': 'noble', 'housecarl': 'noble', 'thane': 'noble', 'jarl': 'jarl',
    'thief': 'thief', 'fence': 'thief', 'assassin': 'thief', 'bandit': 'thief', 'hunter': 'hunter',
    'adventurer': 'hunter', 'child': 'child', 'vampire': 'vampire',
}
# races that are old beyond any mortal life
RACE_TEMPLATES = {race: 'ancient being' for race in ('dragon', 'daedra', 'dremora', 'daedric', 'demon', 'snow elf',
                                                     'ayleid', 'chronographer')}
ERA_TEMPLATES = {'ancient': 'ancient being'}
STANDING_TEMPLATES = {('court', 'ruler'): 'jarl', ('noble', 'ruler'): 'jarl', ('jarl', 'ruler'): 'jarl',
                      ('vampire', 'ruler'): 'ancient being', ('vampire', 'high'): 'ancient being'}

TRAVEL_NUDGES = {'regional': {'areas': {'hold': 1, 'skyrim': 1}},
                 'province': {'areas': {'skyrim': 2, 'tamriel': 1}}}
EDUCATION_NUDGES = {1: {'topics': {'politics': -1, 'magic': -1, 'ancient': -1}},
                    4: {'topics': {'magic': 1, 'ancient': 1}},
                    5: {'topics': {'magic': 1, 'ancient': 2}, 'areas': {'tamriel': 1}}}
STANDING_NUDGES = {'low': {'topics': {'underworld': 1}},
                   'high': {'topics': {'politics': 1}, 'areas': {'hold': 1}},
                   'ruler': {'topics': {'politics': 2}, 'areas': {'hold': 1, 'skyrim': 1}}}
OBSERVATION_NUDGES = {4: {'areas': {'village': 1, 'hold': 1}, 'topics': {'underworld': 1}}}
ERA_NUDGES = {'ancient': {'topics': {'politics': -2}}}  # asleep or away while today's Skyrim happened
# born outside Skyrim: knows their homeland and the roads to it
RACE_NUDGES = {race: {'areas': {'tamriel': 1}} for race in (
    'altmer', 'high elf', 'dunmer', 'dark elf', 'bosmer', 'wood elf', 'khajiit', 'argonian', 'imperial', 'breton',
    'redguard')}
# the game's groups (names as the Hub writes them, lower case): what membership teaches at least
GROUP_FLOORS = {
    'thieves guild': {'topics': {'underworld': 5}},
    'dark brotherhood': {'topics': {'underworld': 5, 'daedra': 3}},
    'morag tong': {'topics': {'underworld': 4}},
    'college of winterhold': {'topics': {'magic': 4, 'ancient': 3}},
    'greybeards': {'topics': {'ancient': 5}},
    'blades': {'topics': {'ancient': 4, 'politics': 3}},
    'thalmor': {'topics': {'politics': 4, 'magic': 3}, 'areas': {'tamriel': 4}},
    'legion': {'topics': {'politics': 3}, 'areas': {'skyrim': 3}},
    'imperial legion': {'topics': {'politics': 3}, 'areas': {'skyrim': 3}},
    'stormcloaks': {'topics': {'politics': 3}, 'areas': {'skyrim': 3}},
    'penitus oculatus': {'topics': {'politics': 3, 'underworld': 3}},
    'companions': {'topics': {'wilds': 3}},
    'the circle': {'topics': {'wilds': 4, 'daedra': 3}},
    'silver hand': {'topics': {'wilds': 3}},
    'forsworn': {'topics': {'wilds': 4}},
    'vigilants of stendarr': {'topics': {'daedra': 4}},
    'dawnguard': {'topics': {'daedra': 3}},
    'volkihar vampires': {'topics': {'daedra': 4, 'ancient': 3}},
    'bards college': {'topics': {'ancient': 3}},
}
# a template whose people never know much, whatever else says (applied last)
TEMPLATE_CAPS = {'child': {'areas': {'village': 3, 'hold': 2, 'skyrim': 1, 'tamriel': 1},
                           'topics': {topic: 2 for topic in TOPICS}}}

_lock = threading.Lock()
_cache: dict = {'path': None, 'stamp': None, 'data': None}


# --- levels as plain data -----------------------------------------------------------------------------------------------

def _level(value) -> int | None:
    if isinstance(value, bool):
        return None
    try:
        number = int(round(float(value)))
    except (TypeError, ValueError, OverflowError):
        return None
    return min(MAX_LEVEL, max(MIN_LEVEL, number))


def _template_name(value) -> str:
    wanted = ' '.join(str(value or '').split()).lower()
    return wanted if wanted in TEMPLATES else ''


def normalize(levels, source: str = 'user') -> dict:
    """{'template', 'areas', 'topics', 'source'} with every area and topic from 1 to 5: a level given, else the
    template's, else the default template's. Odd values never raise."""
    levels = levels if isinstance(levels, dict) else {}
    template = _template_name(levels.get('template'))
    base = TEMPLATES[template or DEFAULT_TEMPLATE]
    out = {'template': template or DEFAULT_TEMPLATE}
    for group, keys in (('areas', AREAS), ('topics', TOPICS)):
        given = levels.get(group) if isinstance(levels.get(group), dict) else {}
        out[group] = {name: _level(given.get(name)) or base[group][name] for name in keys}
    out['source'] = source if source in SOURCES else 'user'
    return out


def key(name, race='') -> str:
    """The NPC page's key for an NPC (ui_overrides.npc_key of their character row)."""
    return f"{str(name or '').strip().lower()}|{str(race or '').strip().lower()}"


# --- the file ----------------------------------------------------------------------------------------------------------

def _empty() -> dict:
    return {'version': 1, 'npcs': {}}


def _load(path: str) -> dict:
    """The whole file ({version, npcs: {key: levels}}), re-read when it changed. Never raises: a broken file is copied
    aside by lw_state.read_store_json and reads as empty."""
    with _lock:
        try:
            stamp = lw_state.file_stamp(path)
        except OSError:
            return _empty()
        if _cache['path'] == path and _cache['stamp'] == stamp:
            return _cache['data']
        data = lw_state.read_store_json(path)
        if lw_state.read_failed(path):
            return _cache['data'] if _cache['path'] == path and _cache['data'] is not None else _empty()
        npcs = data.get('npcs') if isinstance(data, dict) and isinstance(data.get('npcs'), dict) else {}
        clean = {str(k).strip().lower(): normalize(v, v.get('source'))
                 for k, v in npcs.items() if isinstance(v, dict) and str(k).strip()}
        data = {'version': 1, 'npcs': clean}
        _cache.update(path=path, stamp=stamp, data=data)
        return data


def _write(path: str, data: dict) -> None:
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    temp = lw_state.temp_path(path)
    with open(temp, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    lw_state.replace_file(temp, path)
    with _lock:
        _cache['stamp'] = None


def _find(npcs: dict, npc_key: str):
    """The saved entry for this key; else the only saved entry with the same name (the game and the character list can
    spell a race differently: "Dark Elf" and "Dunmer")."""
    wanted = str(npc_key or '').strip().lower()
    if wanted in npcs:
        return npcs[wanted]
    name = wanted.split('|', 1)[0]
    same = [v for k, v in npcs.items() if k.split('|', 1)[0] == name]
    return same[0] if name and len(same) == 1 else None


def get(npc_key: str) -> dict | None:
    """{'template', 'areas', 'topics', 'source'} saved for this NPC, or None when nothing is saved. Never raises."""
    try:
        found = _find(_load(PATH)['npcs'], npc_key)
        return json.loads(json.dumps(found)) if found else None
    except Exception as e:  # noqa: BLE001 - levels are optional, never break a prompt
        logger.warning(f"Living World: knowledge levels could not be read ({e})")
        return None


def save(npc_key: str, levels: dict, source: str = 'user') -> None:
    """Keeps this NPC's levels ({'template', 'areas', 'topics'}). An automatic save never replaces the user's own.
    Raises OSError when the file exists but could not be read (it is never saved over then) or cannot be written."""
    wanted = str(npc_key or '').strip().lower()
    if not wanted:
        return
    path = PATH
    data = _load(path)
    lw_state.guard_save(path)
    current = data['npcs'].get(wanted)
    if source != 'user' and current and current.get('source') == 'user':
        return
    npcs = dict(data['npcs'])
    npcs[wanted] = normalize(levels, source)
    _write(path, {'version': 1, 'npcs': npcs})


def remove(npc_key: str) -> bool:
    """Forgets this NPC's saved levels (they go back to automatic); True when something was removed."""
    wanted = str(npc_key or '').strip().lower()
    path = PATH
    data = _load(path)
    if wanted not in data['npcs']:
        return False
    lw_state.guard_save(path)
    _write(path, {'version': 1, 'npcs': {k: v for k, v in data['npcs'].items() if k != wanted}})
    return True


# --- derived levels ---------------------------------------------------------------------------------------------------

def _word(value) -> str:
    return ' '.join(value.split()).lower() if isinstance(value, str) else ''


def _number(value):
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def pick_template(profile: dict) -> str:
    """The template that fits a profile best: an ageless race or era first, then a job at a standing, then the job."""
    profession = _word(profile.get('profession')).replace(' ', '_')
    candidates = (RACE_TEMPLATES.get(_word(profile.get('race'))),
                  ERA_TEMPLATES.get(_word(profile.get('era'))),
                  STANDING_TEMPLATES.get((profession, _word(profile.get('standing')))),
                  PROFESSION_TEMPLATES.get(profession))
    return next((name for name in candidates if name), DEFAULT_TEMPLATE)


def _groups(profile: dict) -> set:
    found = []
    for field in ('groups', 'factions'):
        value = profile.get(field)
        found += list(value) if isinstance(value, (list, tuple, set)) else []
    return {_word(g) for g in found if _word(g)}


def _nudges(profile: dict) -> list:
    """Every change a profile asks for, as {'areas': {..}, 'topics': {..}} level deltas."""
    tables = ((TRAVEL_NUDGES, _word(profile.get('travel'))), (EDUCATION_NUDGES, _number(profile.get('education'))),
              (STANDING_NUDGES, _word(profile.get('standing'))),
              (OBSERVATION_NUDGES, _number(profile.get('observation'))), (ERA_NUDGES, _word(profile.get('era'))),
              (RACE_NUDGES, _word(profile.get('race'))))
    return [table[value] for table, value in tables if value in table]


def _apply(levels: dict, changes: dict, combine) -> None:
    for group in ('areas', 'topics'):
        for name, value in (changes.get(group) or {}).items():
            levels[group][name] = combine(levels[group][name], value)


def derive(profile) -> dict:
    """Levels worked out from a Knowledge profile (and its 'groups', the game's memberships), with no model call.
    Deterministic; never raises (the default template on bad input)."""
    try:
        profile = profile if isinstance(profile, dict) else {}
        template = pick_template(profile)
        levels = normalize({'template': template}, 'auto')
        for changes in _nudges(profile):
            _apply(levels, changes, lambda level, delta: level + delta)
        for group in sorted(_groups(profile)):
            _apply(levels, GROUP_FLOORS.get(group, {}), max)
        _apply(levels, TEMPLATE_CAPS.get(template, {}), min)
        return normalize(levels, 'auto')
    except Exception as e:  # noqa: BLE001
        logger.warning(f"Living World: knowledge levels not worked out ({e})")
        return normalize({}, 'auto')


# the game's words in the NPC file (vanilla job, then class) that are not a Knowledge profession already -> one that is
GAME_PROFESSIONS = {
    'guard captain': 'guard', 'apothecary': 'alchemist', 'fletcher': 'merchant', 'inn server': 'servant',
    'citizen': 'commoner', 'sorcerer': 'mage', 'spellsword': 'mage', 'battlemage': 'mage', 'conjurer': 'mage',
    'enchanter': 'mage', 'witch': 'mage', 'warrior': 'soldier', 'barbarian': 'soldier', 'knight': 'soldier',
    'pickpocket': 'thief', 'burglar': 'thief', 'nightblade': 'assassin', 'agent': 'thief', 'ranger': 'hunter',
    'scout': 'hunter', 'archer': 'hunter',
}
# NPC file flags that settle the job before any word does, strongest first
FLAG_PROFESSIONS = (('minor', 'child'), ('child', 'child'), ('guard', 'guard'))
EMPTY_VALUES = (None, '', [])


def _game_profession(value) -> str:
    """A job word from the game as a Knowledge profession ('' when it names none)."""
    word = _word(value)
    word = GAME_PROFESSIONS.get(word, word)
    return word if word and word.replace(' ', '_') in PROFESSION_TEMPLATES else ''


def _flag_set(npc: dict, field: str) -> bool:
    number = _number(npc.get(field))
    return bool(number and number > 0)


def npc_profile(npc) -> dict:
    """A Knowledge-style profile from the game's NPC file (lw_state.load_npc): profession from the child and guard
    flags, else the vanilla job word, else the class; race, hold and the game's groups. {} when nothing is usable."""
    if not isinstance(npc, dict):
        return {}
    flagged = [job for field, job in FLAG_PROFESSIONS if _flag_set(npc, field)]
    worded = [_game_profession(npc.get(field)) for field in ('work', 'class')]
    groups = npc.get('groups') if isinstance(npc.get('groups'), list) else []
    profile = {'profession': next((job for job in flagged + worded if job), ''), 'race': _word(npc.get('race')),
               'hold': _word(npc.get('hold')), 'groups': [g for g in groups if isinstance(g, str) and g.strip()]}
    return {k: v for k, v in profile.items() if v}


def levels_for(npc_key: str, profile=None, npc=None) -> dict:
    """The levels to use for an NPC: saved ones (the user's, or saved automatic ones), else derived from their profile
    (a Knowledge profile, filled in from the game's NPC file where it says nothing, so a modded NPC without a Knowledge
    profile still gets a template from their job, class and groups), else the default template ('source' then says
    'default'). Never raises."""
    saved = get(npc_key)
    if saved:
        return saved
    given = {k: v for k, v in profile.items() if v not in EMPTY_VALUES} if isinstance(profile, dict) else {}
    known = dict(npc_profile(npc), **given)
    if known:
        return derive(known)
    return dict(normalize({}, 'auto'), source='default')
