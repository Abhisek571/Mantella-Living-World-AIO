"""Facts, factions and flags for each NPC, set on the Characters page and kept in the user's Mantella folder
(data/Skyrim/living_world_characters.json, next to their override presets; never part of the mod).

Facts go to the model as each NPC's Background, after their bio (the per-save facts history, facts_history.py, keeps
them dated):
    locked   race and sex: read from the game the first time, then only changed by hand
    live     partner (married to / dating), home, follower, role, member of: read from the game every talk (the npc file
             MLW_Channel writes, with Relationships' M.A.R.A.S fields). Marriage, home, follower and membership belong
             to the game (GAME_OWNED): a value typed over one of them is what the NPC believes, it never changes the
             game, and the page shows it as a mismatch
    custom   free "key: value" lines the user types
    values   what they care about and will not do (when empty, a short one is written from the bio, per save)
    religion set by the user; a temple or priest faction the game reports wins
Stances (loves / likes / neutral / dislikes / hates) toward factions are filled in from the factions where the game makes
them clear (a Stormcloak hates the Legion and the Thalmor, a guard sides with whoever holds their hold, ordinary Nords
and village folk dislike the Thalmor); the user can change one and pin it.

Flags are obeyed, not just shown: Intimacy: always willing and Always close open the intimate and close gates;
Intimacy: never shuts the intimate gate whatever else says yes (absolute commands, the Intimacy setting); neither
ticked is Default (intimacy_choice). Ignores Absolute Commands keeps commands off them (command.py); Trades without
asking is kept for the trading feature (trades_without_asking). A child is never close or intimate: every child check
runs after these and wins. The game side reads the flags from npc_flags.json and the Intimacy setting from
intimacy_settings.json, both channel files next to the npc files."""
import datetime
import json
import logging
import os
import re
import threading

from . import action_filter, lw_state, settings, sheet_talk
from .ui_overrides import user_folder

PATH = os.path.join(user_folder(), 'data', 'Skyrim', 'living_world_characters.json')
FLAGS_FILE = 'npc_flags.json'          # channel file the game reads (MLW_Channel.NpcFlag)
INTIMACY_FILE = 'intimacy_settings.json'  # channel file both sides write (MLW_Channel, MLW_MCM)

DEFAULTS_PATH = os.path.join('data', 'living_world', 'sheet_defaults.json')  # shipped with the mod, read-only

LOCKED = (('race', 'Race'), ('sex', 'Sex'), ('age_group', 'Age'))
AGE_GROUPS = ('young', 'adult', 'old')
LOCKED_CHOICES = {'age_group': AGE_GROUPS}  # locked facts that only take one of these values
# the character sheet: fixed facts the user types or a talk settles; the user can lock one so a talk never changes it
SHEET_SLOTS = ('religion', 'war_side', 'values', 'met', 'wrong', 'family', 'partner_talk', 'standing_talk', 'likes', 'dislikes')
TALK_SLOTS = {'partner_talk': 'partner', 'standing_talk': 'standing'}  # kept under the entry's 'talk' dict
SLOT_LIMITS = {'religion': 300, 'values': 300, 'family': 1000}  # characters; any other slot 150
DEFAULT_LIMIT = 150
SOURCES = ('you', 'talk')  # who set a slot; 'default' marks a shipped default in entry_for's copy only
SET_ONCE = ('met',)  # a talk sets these once; only the user changes them after
LIVE = (('partner', 'Married to / dating'), ('home', 'Home'), ('follower', 'Follower'), ('role', 'Role'),
        ('member_of', 'Member of'), ('standing', 'Standing'), ('alive', 'Alive'))
GAME_OWNED = ('partner', 'home', 'follower', 'member_of', 'standing', 'alive')  # the game is the truth; typed text is only a belief
# the game's relationship rank with the player (the npc file's 'rank') as a word
RANK_WORDS = {4: 'lover', 3: 'ally', 2: 'confidant', 1: 'friend', 0: '', -1: 'rival', -2: 'foe', -3: 'enemy', -4: 'archnemesis'}
FLAGS = (
    ('bypass_intimacy', 'Intimacy: always willing',
     'Always willing with you, whatever the Intimacy setting says, like Always willing on the hotkey. Never for a child.'),
    ('always_close', 'Always close to the player', 'Counts as close (friend level) at all times. Never for a child.'),
    ('never_intimate', 'Intimacy: never',
     'Never offered anything intimate, whatever else says yes: lover, Always willing, the Intimacy setting, absolute commands.'),
    ('trades_without_asking', 'Trades without asking', 'Kept for trading: they trade with you without being talked into it.'),
    ('ignore_commands', 'Ignores Absolute Commands', 'Absolute commands never bind them, here and in the game.'),
)
FLAG_KEYS = tuple(k for k, _, _ in FLAGS)
LIST_SLOTS = ('likes', 'dislikes')  # comma-separated: a talk adds to them (joined_list)
LIST_CHARS = 150
STANCES = ('loves', 'likes', 'neutral', 'dislikes', 'hates')
# by index: the number in intimacy_settings.json and the MCM's global (0 Lovers only, 1 NPC decides; an old 2 is NPC
# decides too). NPC decides: every adult is offered the scene action and decides in the talk. Lovers only: the old
# Strict rule (a lover, dating or closer, an Arousal open group, Always willing).
INTIMACY_MODES = settings.INTIMACY_MODES
INTIMACY_LABELS = {'npc_decides': 'NPC decides', 'lovers_only': 'Lovers only'}

# the names MLW_Channel writes into an NPC's "factions" list (vanilla and DLC factions, by form id)
FACTIONS = ('Companions', 'The Circle', 'Thieves Guild', 'Dark Brotherhood', 'Stormcloaks', 'Imperial Legion',
            'College of Winterhold', 'Thalmor', 'Forsworn', 'Blades', 'Greybeards', 'Penitus Oculatus', 'Silver Hand',
            'Vigilants of Stendarr', 'Bards College', 'Temple of the Divines', 'Temple of Kynareth', 'Temple of Mara',
            'Temple of Dibella', 'Temple of Talos', 'Priests of Arkay', 'Dawnguard', 'Volkihar vampires', 'Morag Tong')
HOLDS = ('Whiterun', 'Haafingar', 'Eastmarch', 'Rift', 'Reach', 'Pale', 'Falkreath', 'Hjaalmarch', 'Winterhold')
# who holds each hold when the war starts; World's finale outcome hands every hold to the winner
START_SIDE = {'Eastmarch': 'Stormcloaks', 'Rift': 'Stormcloaks', 'Winterhold': 'Stormcloaks', 'Pale': 'Stormcloaks'}
FINALE = {'cw_finale_legion': 'Imperial Legion', 'cw_finale_stormcloak': 'Stormcloaks'}
# stances a member of the key faction clearly has; the strongest wins when two memberships disagree
RULES = {
    'Stormcloaks': {'Stormcloaks': 'loves', 'Imperial Legion': 'hates', 'Thalmor': 'hates'},
    'Imperial Legion': {'Imperial Legion': 'loves', 'Stormcloaks': 'hates'},
    'Temple of Talos': {'Thalmor': 'hates'},
    'Thalmor': {'Thalmor': 'loves', 'Stormcloaks': 'hates', 'Blades': 'hates', 'Temple of Talos': 'hates'},
    'Blades': {'Blades': 'loves', 'Thalmor': 'hates'},
    'Penitus Oculatus': {'Dark Brotherhood': 'hates'},
    'Dark Brotherhood': {'Penitus Oculatus': 'hates'},
    'Companions': {'Silver Hand': 'hates'},
    'The Circle': {'Silver Hand': 'hates'},
    'Silver Hand': {'Companions': 'hates', 'The Circle': 'hates'},
    'Dawnguard': {'Volkihar vampires': 'hates'},
    'Volkihar vampires': {'Dawnguard': 'hates', 'Vigilants of Stendarr': 'hates'},
    'Vigilants of Stendarr': {'Volkihar vampires': 'hates'},
}
STRENGTH = {'hates': 2, 'loves': 2, 'dislikes': 1, 'likes': 1, 'neutral': 0}
# a religion the game makes clear from a faction
RELIGIONS = {'Temple of the Divines': 'the Nine Divines', 'Temple of Kynareth': 'Kynareth', 'Temple of Mara': 'Mara',
             'Temple of Dibella': 'Dibella', 'Temple of Talos': 'Talos', 'Priests of Arkay': 'Arkay',
             'Vigilants of Stendarr': 'Stendarr'}
# never "ordinary folk" for the Thalmor default: on the Thalmor's or the Empire's side
THALMOR_SIDE = {'Thalmor', 'Imperial Legion', 'Penitus Oculatus'}
CITIES = ('whiterun', 'solitude', 'windhelm', 'riften', 'markarth')

_lock = threading.RLock()
_cache: dict = {'path': None, 'stamp': None, 'data': None}
_defaults_cache: dict = {'path': None, 'stamp': None, 'data': {}}


# ---------------------------------------------------------------------------
# The file
# ---------------------------------------------------------------------------

def key(name, race='') -> str:
    return f"{(name or '').strip().lower()}|{(race or '').strip().lower()}"


def _empty() -> dict:
    return {'version': 1, 'npcs': {}}


def load(path=None) -> dict:
    """The whole file ({version, npcs: {name|race: entry}}); re-read when it changed on disk. Never raises. A file that
    exists but cannot be opened (a sync tool or an antivirus holding it) gives the last good read and is never cached
    or saved over (lw_state.read_store_json); a file that is not JSON is copied aside first, then starts empty."""
    path = path or PATH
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
        if not isinstance(data, dict) or not isinstance(data.get('npcs'), dict):
            data = _empty()
        data['npcs'] = {k: clean(v) for k, v in data['npcs'].items() if isinstance(k, str) and isinstance(v, dict)}
        _cache.update(path=path, stamp=stamp, data=data)
        return data


def _write(path, data) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    temp = lw_state.temp_path(path)
    with open(temp, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    lw_state.replace_file(temp, path)
    _cache['stamp'] = None


def _text(value, limit=300) -> str:
    return ' '.join(str(value).split())[:limit] if isinstance(value, (str, int, float)) and not isinstance(value, bool) else ''


def _lines(value, limit) -> str:
    return '\n'.join(l.strip() for l in value.splitlines() if l.strip())[:limit] if isinstance(value, str) else ''


def _dict(value) -> dict:
    return value if isinstance(value, dict) else {}


def slot_text(slot: str, value, limit=None) -> str:
    """A sheet slot's value as stored: family is a list of lines, the others one line; clipped to the slot's limit."""
    limit = limit or SLOT_LIMITS.get(slot, DEFAULT_LIMIT)
    return _lines(value, limit) if slot == 'family' else _text(value, limit)


def slot_value(entry: dict, slot: str) -> str:
    """The value a sheet slot holds in an entry ('' when none); partner_talk and standing_talk live under 'talk'."""
    if slot in TALK_SLOTS:
        return _dict(entry.get('talk')).get(TALK_SLOTS[slot]) or ''
    return entry.get(slot) or ''


def _locked_value(locked: dict, k: str) -> str:
    value = _text(locked.get(k), 60)
    choices = LOCKED_CHOICES.get(k)
    return value if not choices or value.lower() in choices else ''


def _sheet_parts(entry: dict) -> dict:
    """The sheet keys of a clean entry, each left out when empty. A value marked as a shipped default is never kept,
    so a copy from entry_for saved back stores only what the user or a talk set."""
    source = _dict(entry.get('source'))
    from_default = {slot for slot, origin in source.items() if origin == 'default'}
    values = {slot: slot_text(slot, slot_value(entry, slot)) for slot in SHEET_SLOTS if slot not in from_default}
    values = {slot: value for slot, value in values.items() if value}
    talk = {TALK_SLOTS[slot]: values.pop(slot) for slot in TALK_SLOTS if slot in values}
    locks = entry.get('locks') if isinstance(entry.get('locks'), list) else []
    was = {slot: slot_text(slot, value) for slot, value in _dict(entry.get('was')).items() if slot in SHEET_SLOTS}
    parts = {
        **values,
        'talk': talk,
        'locks': sorted({slot for slot in locks if slot in SHEET_SLOTS}),
        'was': {slot: value for slot, value in was.items() if value},
        'source': {slot: origin for slot, origin in source.items() if slot in SHEET_SLOTS and origin in SOURCES
                   and slot not in from_default},
        'at': {slot: when for slot, when in _dict(entry.get('at')).items()
               if slot in SHEET_SLOTS and slot not in from_default and parse_time(when) is not None},
    }
    return {k: v for k, v in parts.items() if v}


def clean(entry) -> dict:
    """An entry with only known parts and plain values (a hand edit can leave anything there)."""
    entry = entry if isinstance(entry, dict) else {}
    locked = _dict(entry.get('locked'))
    pinned = _dict(entry.get('pinned'))
    stances = {_text(f, 80): s for f, s in _dict(entry.get('stances')).items() if _text(f, 80) and s in STANCES}
    flags = _dict(entry.get('flags'))
    from_talk = entry.get('talk_stances') if isinstance(entry.get('talk_stances'), list) else []
    talk_stances = sorted({_text(f, 80) for f in from_talk} & set(stances))
    return {
        'name': _text(entry.get('name'), 120), 'race': _text(entry.get('race'), 60),
        'locked': {k: _locked_value(locked, k) for k, _ in LOCKED if _locked_value(locked, k)},
        'pinned': {k: _text(pinned.get(k)) for k, _ in LIVE if k in pinned and isinstance(pinned.get(k), str)},
        'stances': stances,
        'custom': _lines(entry.get('custom'), 2000),
        'flags': {k: True for k in FLAG_KEYS if flags.get(k) is True},
        **_sheet_parts(entry),
        **({'talk_stances': talk_stances} if talk_stances else {}),  # stances a talk set; every other one the user pinned
    }


def is_empty(entry: dict) -> bool:
    e = clean(entry)
    parts = ('locked', 'pinned', 'stances', 'custom', 'flags', 'talk', 'locks', 'was', 'source')
    return not (any(e.get(k) for k in parts) or any(e.get(slot) for slot in SHEET_SLOTS))


def utc_now() -> str:
    """The wall-clock time now, UTC, as an ISO text (when a sheet slot was typed or a talk changed it)."""
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')


def parse_time(text) -> datetime.datetime | None:
    """An ISO time text as an aware datetime (a time without a zone is UTC); None when it is not one."""
    if not isinstance(text, str) or not text.strip():
        return None
    try:
        when = datetime.datetime.fromisoformat(text.strip())
    except ValueError:
        return None
    return when if when.tzinfo else when.replace(tzinfo=datetime.timezone.utc)


def set_slot(entry: dict, slot: str, value: str, source: str, at: str | None = None) -> bool:
    """Sets one sheet slot in entry (changed in place), keeping the value it replaces under 'was' (one change kept) and
    who set it under 'source'; a typed value (source 'you') also gets when under 'at' (at, else now), so it wins over a
    save's older talk rows (entry_for_save). False, and nothing changed, when the slot or source is unknown, the slot is
    locked, the value is the same, or a talk tries to change a set-once slot (met) that already holds a value."""
    if slot not in SHEET_SLOTS or source not in SOURCES:
        return False
    if slot in (entry.get('locks') or []):
        return False
    new = slot_text(slot, value)
    current = slot_value(entry, slot)
    if new == current:
        return False
    if slot in SET_ONCE and current and source != 'you':
        return False
    if current:
        entry['was'] = dict(_dict(entry.get('was')), **{slot: current})
    _put_slot(entry, slot, new)
    entry['source'] = dict(_dict(entry.get('source')), **{slot: source})
    if source == 'you':
        stamp_typed(entry, slot, at)
    return True


def stamp_typed(entry: dict, slot: str, at: str | None = None) -> None:
    """Marks a sheet slot as typed by the user at at (else now), changed in place: it then wins over older talk rows."""
    entry['at'] = dict(_dict(entry.get('at')), **{slot: at or utc_now()})
    entry['source'] = dict(_dict(entry.get('source')), **{slot: 'you'})


def _put_slot(entry: dict, slot: str, value: str) -> None:
    """Stores a sheet slot's value in its place (top level, or under 'talk'); an empty value removes it."""
    holder, k = (entry.setdefault('talk', {}), TALK_SLOTS[slot]) if slot in TALK_SLOTS else (entry, slot)
    if value:
        holder[k] = value
    else:
        holder.pop(k, None)


def load_defaults(path=None) -> dict:
    """The shipped sheet defaults ({"name|race": {slot: value}}) from a file shaped {"version": 1, "npcs": {...}}; only
    sheet slots, each clipped to 150 characters. A missing or broken file gives {}. Re-read when it changed on disk.
    Never raises."""
    path = path or DEFAULTS_PATH
    try:
        stamp = lw_state.file_stamp(path)
    except OSError:
        return {}
    with _lock:
        if _defaults_cache['path'] == path and _defaults_cache['stamp'] == stamp:
            return _defaults_cache['data']
        data = _read_defaults(path)
        _defaults_cache.update(path=path, stamp=stamp, data=data)
        return data


def _read_defaults(path) -> dict:
    try:
        with open(path, 'rb') as f:
            raw = json.loads(lw_state.decode(f.read()))
    except (OSError, ValueError, UnicodeDecodeError):
        return {}
    npcs = _dict(raw.get('npcs')) if isinstance(raw, dict) else {}
    out = {}
    for npc_key, slots in npcs.items():
        values = {slot: slot_text(slot, value, DEFAULT_LIMIT) for slot, value in _dict(slots).items()
                  if slot in SHEET_SLOTS}
        values = {slot: value for slot, value in values.items() if value}
        if isinstance(npc_key, str) and values:
            out[npc_key.strip().lower()] = values
    return out


def with_defaults(entry: dict, name, race='') -> dict:
    """entry with the shipped defaults filled into the sheet slots it has no value for, each marked source 'default';
    a copy when anything is filled, else entry itself. The user's (or a talk's) value always wins."""
    defaults = load_defaults()
    found = defaults.get(key(name, race)) or defaults.get(key(entry.get('name') or name, entry.get('race') or race))
    missing = {slot: value for slot, value in (found or {}).items() if not slot_value(entry, slot)}
    if not missing:
        return entry
    filled = json.loads(json.dumps(entry))  # a copy: the cached entry and the saved file stay as they are
    for slot, value in missing.items():
        _put_slot(filled, slot, value)
    filled['source'] = dict(_dict(filled.get('source')), **{slot: 'default' for slot in missing})
    return filled


def save_entry(name, race, entry, path=None) -> bool:
    """Saves (or, when it holds nothing, removes) one NPC's entry and rewrites the game's flag file. True when written."""
    path = path or PATH
    name = (name or '').strip()
    if not name:
        return False
    with _lock:
        _cache['stamp'] = None  # read now: this thread's own read decides whether the file may be saved over
        data = json.loads(json.dumps(load(path)))  # a copy: the cache must not change before the write succeeds
        if lw_state.read_failed(path):
            return False  # the file could not be read: saving this copy over it would lose the other NPCs
        k = key(name, race)
        new = dict(clean(entry), name=name, race=(race or '').strip())
        if is_empty(new):
            if k not in data['npcs']:
                return False
            del data['npcs'][k]
        else:
            if data['npcs'].get(k) == new:
                return False
            data['npcs'][k] = new
        _write(path, data)
        write_game_flags(path)
        return True


def entry_for(name, race='', path=None, data=None) -> dict | None:
    """This NPC's entry: by name and race (in any letter case: "IMPERIAL", "Imperial"). By name alone only when no race
    is given and one entry has that name; a namesake of another race (an added NPC) never takes it. An entry saved
    without a race (Fill everything on a mod NPC the game has not shown yet) fits any race while it is the only one.
    Sheet slots it leaves empty are filled from the shipped defaults (with_defaults), in a copy. With no entry of the
    user's, an entry made of the shipped defaults alone when there are any for this name|race (is_user_entry tells
    the two apart), else None."""
    found = _find_entry(name, race, path, data)
    if found is None:
        found = clean({'name': name, 'race': race})
        filled = with_defaults(found, name, race)
        return filled if filled is not found else None
    return with_defaults(found, name, race)


def entry_for_save(name, race='', store=None, path=None, data=None, talk=None) -> dict | None:
    """This NPC's sheet as one save sees it: the shared entry (entry_for) with this save's talk rows (sheet_talk.py; those
    of talks the loaded save never had are set aside) laid over it, then the shipped defaults in the slots still empty. A locked slot keeps the shared value; a slot the
    user typed keeps it unless the talk row is newer. Talk-set stances go over every stance the user did not pin. A
    slot or stance from this save's talks is listed under 'save_talk' / 'save_stances' (the page marks those rows).
    Without a store, or with nothing for this NPC in it, the same as entry_for. talk: sheet_talk.load(store) already
    read (several NPCs in one talk)."""
    if store is None and talk is None:
        return entry_for(name, race, path, data)
    found = _find_entry(name, race, path, data)
    record = _talk_record(name, race, found, talk if talk is not None else sheet_talk.load(store))
    record = sheet_talk.seen_by(record, sheet_talk.branch(store)) if record is not None else {}
    if not record.get('slots') and not record.get('stances'):
        return entry_for(name, race, path, data)
    base = found if found is not None else clean({'name': name, 'race': race})
    return with_defaults(merged_entry(base, record), name, race)


def _talk_key(name, race, found: dict | None) -> str:
    """The key of an NPC's record in sheet_talk.json: their shared entry's when they have one (as save_entry keys it)."""
    if found is None:
        return key(name, race)
    return key(found.get('name') or name, found.get('race', ''))


def _talk_found(name, race, found: dict | None, talk: dict) -> tuple[str, dict | None]:
    """(key, record) of this NPC in a save's sheet_talk data: by their shared entry's key, else as _find_entry finds an
    entry (name and race in any case); (that first key, None) when there is none."""
    npcs = _dict(talk.get('npcs'))
    npc_key = _talk_key(name, race, found)
    if isinstance(npcs.get(npc_key), dict):
        return npc_key, npcs[npc_key]
    record = _find_entry(name, race, data={'npcs': npcs})
    if not isinstance(record, dict):
        return npc_key, None
    return next(k for k, v in npcs.items() if v is record), record


def _talk_record(name, race, found: dict | None, talk: dict) -> dict | None:
    """This NPC's record in a save's sheet_talk data, or None."""
    return _talk_found(name, race, found, talk)[1]


def _talk_wins(entry: dict, slot: str, talk_at) -> bool:
    """True when a talk row may show over the shared slot: never over a lock; over a typed value only when newer (a
    typed value without a time is older than any talk row); over anything else always."""
    if slot in (entry.get('locks') or []):
        return False
    current = slot_value(entry, slot)
    if _slot_source(entry, slot, current) != 'you':
        return True
    typed_at, talked_at = parse_time(_dict(entry.get('at')).get(slot)), parse_time(talk_at)
    return typed_at is None or (talked_at is not None and talked_at > typed_at)


def _user_pinned(entry: dict, faction: str) -> bool:
    """True when the user set this stance (in the shared entry and not one a talk set there)."""
    return faction in _dict(entry.get('stances')) and faction not in (entry.get('talk_stances') or [])


def merged_entry(entry: dict, record: dict) -> dict:
    """A copy of a shared entry with one save's talk record laid over it (entry_for_save's rules)."""
    merged = json.loads(json.dumps(entry))
    record = sheet_talk.clean_record(record)
    shown = []
    for slot, value in record['slots'].items():
        if slot not in SHEET_SLOTS or not _talk_wins(merged, slot, record['at'].get(slot)):
            continue
        _put_slot(merged, slot, slot_text(slot, value))
        merged['source'] = dict(_dict(merged.get('source')), **{slot: 'talk'})
        was = dict(_dict(merged.get('was')))
        was.pop(slot, None)
        merged['was'] = dict(was, **({slot: record['was'][slot]} if slot in record['was'] else {}))
        merged['at'] = dict(_dict(merged.get('at')), **{slot: record['at'].get(slot, '')})
        shown.append(slot)
    stances = {f: s for f, s in record['stances'].items() if s in STANCES and not _user_pinned(entry, f)}
    merged['stances'] = dict(_dict(merged.get('stances')), **stances)
    merged['talk_stances'] = sorted(set(merged.get('talk_stances') or []) | set(stances))
    merged['save_talk'], merged['save_stances'] = sorted(shown), stances
    return merged


def is_user_entry(entry: dict | None) -> bool:
    """True when the entry holds something the user (or a talk) set, not only shipped defaults: clean() leaves out
    every value marked source 'default', and a saved entry is never empty."""
    return entry is not None and not is_empty(entry)


def _find_entry(name, race='', path=None, data=None) -> dict | None:
    data = data if data is not None else load(path)
    npcs = data.get('npcs') or {}
    found = npcs.get(key(name, race))
    if found is not None:
        return found
    low = (name or '').strip().lower()
    same = [e for k, e in npcs.items() if k.split('|', 1)[0] == low]
    race_low = (race or '').strip().lower()
    if not race_low:
        return same[0] if len(same) == 1 else None
    by_race = next((e for e in same if (e.get('race') or '').strip().lower() == race_low), None)
    if by_race is not None:
        return by_race
    return same[0] if len(same) == 1 and not (same[0].get('race') or '').strip() else None


# ---------------------------------------------------------------------------
# What a talk settled (the summary's "lasting" part)
# ---------------------------------------------------------------------------

LASTING_TO_SLOT = {'partner': 'partner_talk', 'standing': 'standing_talk'}  # lasting name -> sheet slot when they differ
WAR_FACTIONS = {'Stormcloaks', 'Imperial Legion'}
# a lasting change the game already answers is refused: (members, live) -> True when refused
LASTING_REFUSED = {
    'partner': lambda members, live: bool(live.get('partner')),
    'standing': lambda members, live: bool(live.get('standing')),
    'religion': lambda members, live: any(m in RELIGIONS for m in members),
    'war_side': lambda members, live: bool(WAR_FACTIONS & set(members)),
}


def _lasting_members(entry: dict, live: dict) -> list[str]:
    """The factions the NPC is in: the user's pinned list, else the game's (live member_of)."""
    pinned = _dict(entry.get('pinned'))
    text = pinned['member_of'] if 'member_of' in pinned else str(live.get('member_of') or '')
    return [m.strip() for m in text.split(',') if m.strip()]


def _merge_supports(entry: dict, supports) -> bool:
    """A talk's feelings toward groups merged into the entry's stances (changed in place); a stance the user pinned
    stays. True when any stance changed."""
    stances = dict(_dict(entry.get('stances')))
    from_talk = set(entry.get('talk_stances') or [])
    changed = False
    for faction, stance in _dict(supports).items():
        faction = _text(faction, 80)
        if not faction or stance not in STANCES or (faction in stances and faction not in from_talk):
            continue
        from_talk.add(faction)
        if stances.get(faction) != stance:
            stances[faction] = stance
            changed = True
    entry['stances'], entry['talk_stances'] = stances, sorted(from_talk & set(stances))
    return changed


def _talk_supports(entry: dict, record: dict, supports, talk: dict) -> bool:
    """A talk's feelings toward groups into the save's record (changed in place): _merge_supports on the merged entry
    (a stance the user pinned stays), and each stance it changed kept in the record. True when any changed."""
    before = dict(_dict(entry.get('stances')))
    if not _merge_supports(entry, supports):
        return False
    for faction, stance in entry['stances'].items():
        if before.get(faction) != stance:
            sheet_talk.change(record, 'stances', faction, {'value': stance}, talk)
    return True


def _talk_slot(entry: dict, record: dict, slot: str, value: str, at: str, talk: dict) -> bool:
    """One talk change of a sheet slot into the save's record (changed in place), checked by set_slot on the merged
    entry (locks, set-once met, same value), which is changed too so later changes of the same talk see it."""
    current = slot_value(entry, slot)
    if not set_slot(entry, slot, value, 'talk'):
        return False
    sheet_talk.change(record, 'slots', slot, {'value': slot_value(entry, slot), 'was': current, 'at': at}, talk)
    return True


def _apply_one(entry: dict, record: dict, slot: str, value, members: list[str], live: dict, at: str, talk: dict) -> bool:
    """One lasting change into the save's record, with the talk it was made in. False when refused or nothing changed."""
    if slot in TALK_SLOTS or LASTING_REFUSED.get(slot, lambda m, l: False)(members, live):
        return False
    if slot == 'supports':
        return _talk_supports(entry, record, value, talk)
    if not isinstance(value, str) or not value.strip():
        return False  # a talk never blanks a slot
    if slot in LIST_SLOTS:
        value = joined_list(value, slot_value(entry, slot))
    return _talk_slot(entry, record, LASTING_TO_SLOT.get(slot, slot), value, at, talk)


def joined_list(new: str, known: str) -> str:
    """A talk's likes or dislikes before the ones already known, each once (in any letter case), as many whole ones as
    fit in LIST_CHARS: naming one more taste never wipes the others."""
    kept, seen = [], set()
    for part in (p.strip(' .') for p in f'{new},{known}'.replace(';', ',').split(',')):
        if part and part.lower() not in seen and len(', '.join([*kept, part])) <= LIST_CHARS:
            kept.append(part)
            seen.add(part.lower())
    return ', '.join(kept) or new


def apply_lasting(name: str, race: str, updates: dict, live: dict, store=None, path=None, now: str | None = None) -> list[str]:
    """What a talk settled about this NPC (the summary's "lasting" part, already parsed) into this save's talk rows
    (sheet_talk.json in store.root; the shared sheet is never written): partner and standing only while the game has
    none, religion not for a temple member, war side not for a Stormcloak or a Legionnaire, supports into the stances
    the user did not pin; every slot checked by set_slot as a talk against the sheet as this save sees it (locks and
    set-once kept), never the shipped defaults. Without a store (no save known) nothing is kept. One save of the file;
    a file that could not be read is not saved over. Each change carries the talk it was made in, so a save from before
    it does not show it (sheet_talk.seen_by). now: the wall-clock time kept with each change (utc_now). Returns
    the changed lasting slots."""
    name, live = (name or '').strip(), _dict(live)
    if not name or not _dict(updates) or store is None:
        return []
    with _lock:
        found = _find_entry(name, race, path)
        shared = clean(found if found is not None else {'name': name, 'race': race})
        talk = sheet_talk.load(store)
        npc_key, record = _talk_found(name, race, found, talk)
        record = sheet_talk.clean_record(record or {})
        entry = merged_entry(shared, sheet_talk.seen_by(record, sheet_talk.branch(store)))
        members = _lasting_members(shared, live)
        at, made_in = now or utc_now(), sheet_talk.talk_now(store)
        changed = [slot for slot, value in updates.items()
                   if _apply_one(entry, record, slot, value, members, live, at, made_in)]
        if not changed:
            return []
        record.update(name=shared.get('name') or name, race=shared.get('race', '') if found is not None else (race or '').strip())
        talk['npcs'][npc_key] = record
        try:
            sheet_talk.save(store, talk)
        except OSError:
            return []  # the file could not be read or written: nothing was kept
    return changed


def clear_talk_slots(name: str, race: str, store, slots: list[str], path=None) -> bool:
    """Removes these slots' talk rows of one NPC from a save's sheet_talk.json (the user blanked them on the page).
    True when anything was removed; False without a store, with nothing to remove, or when the file could not be read."""
    if store is None or not slots:
        return False
    with _lock:
        talk = sheet_talk.load(store)
        npc_key, record = _talk_found(name, race, _find_entry(name, race, path), talk)
        if record is None or not set(slots) & set(record.get('slots') or {}):
            return False
        record = sheet_talk.clean_record(record)
        sheet_talk.forget_slots(record, slots)
        talk['npcs'][npc_key] = record
        try:
            sheet_talk.save(store, talk)
        except OSError:
            return False
    return True


def _name_race(npc):
    get = (lambda k: npc.get(k)) if isinstance(npc, dict) else (lambda k: getattr(npc, k, None))
    return str(get('name') or ''), str(get('race') or '')


def flag(npc, flag_key, path=None) -> bool:
    """One flag of an NPC (a dict or a Mantella character, by name and race). Never raises."""
    try:
        name, race = _name_race(npc)
        entry = entry_for(name, race, path)
        return bool(entry and entry.get('flags', {}).get(flag_key))
    except Exception:
        return False


def trades_without_asking(npc, path=None) -> bool:
    """Trades without asking, for the trading feature: npc is a speaker dict, a Mantella character or a name."""
    return flag({'name': npc} if isinstance(npc, str) else npc, 'trades_without_asking', path)


def ignores_commands(npc, path=None) -> bool:
    return flag(npc, 'ignore_commands', path)


# ---------------------------------------------------------------------------
# Live values from the game
# ---------------------------------------------------------------------------

def _int(value, default=0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError, OverflowError):
        return default


def hold_text(hold: str) -> str:
    return 'the ' + hold if hold in ('Reach', 'Pale', 'Rift') else hold


MODULE_FIELDS = (('maras', 'Relationships'), ('nff', 'Followers'))  # npc file fields an optional module writes


def without_removed(npc: dict, installed=None) -> dict:
    """npc without the fields of a Living World module that is no longer installed (maras*: Relationships, nff*:
    Followers): the npc file keeps them after that module is removed, and they would stay true forever. installed:
    the module names (ui_tab.installed_modules); not given and no action folder to read them from: unchanged."""
    if not isinstance(npc, dict):
        return {}
    if installed is None:
        from . import ui_tab
        if not os.path.isdir('data/actions'):
            return npc  # not running inside Mantella: nothing to tell
        installed = ui_tab.installed_modules()
    gone = [prefix for prefix, owner in MODULE_FIELDS if owner not in installed]
    if not gone:
        return npc
    return {k: v for k, v in npc.items() if not any(k == p or k.startswith(p + '_') for p in gone)}


def player_kind(npc: dict, installed=None) -> str:
    """How this NPC stands with the player, by one rule: M.A.R.A.S when it is present (maras_on or its fields in the
    npc file), else the vanilla player marriage (spouse: PlayerMarriedFaction). NFF's elope (nff_eloped) is its own
    kind; a vanilla lover rank is 'lover'. married / engaged / eloped / dating / lover, or ''. Fields of a module no
    longer installed are not read (without_removed)."""
    npc = without_removed(npc or {}, installed)
    status = str(npc.get('maras_status') or '').strip().lower()
    maras = _int(npc.get('maras'))
    if _int(npc.get('nff_eloped')) > 0 and status != 'married' and maras not in (3, 4):
        return 'eloped'
    if _int(npc.get('maras_on')) > 0 or status or maras:
        if status == 'married' or maras in (3, 4):
            return 'married'
        if status == 'engaged' or maras == 2:
            return 'engaged'
        if status == 'dating':
            return 'dating'
        if status == 'lover':
            return 'lover'
    elif _int(npc.get('spouse')) > 0:
        return 'married'
    if _int(npc.get('rank')) >= 4:
        return 'lover'
    return ''


def kind_text(kind: str, player: str) -> str:
    return {'married': f"married to {player}", 'engaged': f"engaged to {player}", 'eloped': f"eloped with {player}",
            'dating': f"dating {player}", 'lover': f"{player}'s lover"}.get(kind, '')


def live_partner(npc: dict, player: str) -> str:
    """Married to / engaged to / dating the player (player_kind), as text."""
    return kind_text(player_kind(npc or {}), player)


def live_home(npc: dict) -> str:
    """The game's home line as the facts history words it (the town, never the hold used as a town)."""
    from . import facts_history
    return facts_history.home_text(npc)


def live_follower(npc: dict, player: str, installed=None) -> str:
    """In the party: the Hub's follower value, or Followers' nff (in Nether's Follower Framework's party, which the
    game's own follower checks do not always see; not read once Followers is removed)."""
    npc = without_removed(npc or {}, installed)
    if 'follower' not in npc and 'nff' not in npc:
        return ''
    inside = _int(npc.get('follower')) > 0 or _int(npc.get('nff')) > 0
    return f"yes, travels with {player}" if inside else f"no, not travelling with {player}"


def live_role(npc: dict, player: str) -> str:
    if _int(npc.get('housecarl')) > 0:
        return f"housecarl to {player}"
    work = str(npc.get('work') or '').strip()
    hold = str(npc.get('hold') or '').strip()
    if work:
        return work
    if _int(npc.get('guard')) > 0:
        return f"guard of {hold_text(hold)}" if hold else 'guard'
    return ''


def live_members(npc: dict) -> list[str]:
    """The factions the game wrote, plus the hold's guards for a guard."""
    found = [f for f in npc.get('factions') or [] if isinstance(f, str) and f.strip()]
    hold = str(npc.get('hold') or '').strip()
    if _int(npc.get('guard')) > 0 and hold:
        found.append(f"Guards of {hold_text(hold)}")
    out = []
    for f in found:
        if f not in out:
            out.append(f)
    return out


def live_standing(npc: dict) -> str:
    """The game's standing with the player as a word (RANK_WORDS); '' for rank 0, a missing rank or an unknown one."""
    return RANK_WORDS.get(_int((npc or {}).get('rank')), '')


def live_alive(npc: dict) -> str:
    """'dead' when the game wrote the NPC dead, else ''."""
    return 'dead' if _int((npc or {}).get('dead')) > 0 else ''


def live_values(npc: dict, player: str) -> dict:
    npc = npc or {}
    return {'partner': live_partner(npc, player), 'home': live_home(npc), 'follower': live_follower(npc, player),
            'role': live_role(npc, player), 'member_of': ', '.join(live_members(npc)), 'standing': live_standing(npc),
            'alive': live_alive(npc)}


def hold_side(hold: str, world: dict | None) -> str:
    events = (world or {}).get('events') if isinstance((world or {}).get('events'), list) else []
    for event in events:
        if isinstance(event, dict) and event.get('id') in FINALE:
            return FINALE[event['id']]
    return START_SIDE.get(hold, 'Imperial Legion') if hold in HOLDS else ''


def auto_stances(members: list[str], npc: dict | None = None, world: dict | None = None) -> dict:
    """Stances the factions make clear: each member faction is liked, then RULES (the strongest feeling wins), then a
    guard's side in the war (whoever holds their hold, after World's finale the winner)."""
    out: dict[str, str] = {}

    def put(faction, stance):
        if STRENGTH[stance] >= STRENGTH.get(out.get(faction, 'neutral'), 0):
            out[faction] = stance
    for m in members:
        put(m, 'likes')
    for m in members:
        for faction, stance in RULES.get(m, {}).items():
            put(faction, stance)
    npc = npc or {}
    side = ''
    if _int(npc.get('guard')) > 0 and not ({'Stormcloaks', 'Imperial Legion'} & set(members)):
        side = hold_side(str(npc.get('hold') or ''), world)
        if side:
            put(side, 'likes')
            put('Imperial Legion' if side == 'Stormcloaks' else 'Stormcloaks', 'dislikes')
    if 'Thalmor' not in out and ordinary_folk(npc, members, side):
        out['Thalmor'] = 'dislikes'  # the Talos ban; any membership's own stance came first and wins
    return out


def ordinary_folk(npc: dict, members: list[str], side: str = '') -> bool:
    """An ordinary Nord, or village folk (a commoner with no faction, living outside the five cities), who is not on the
    Thalmor's or the Empire's side (no such membership, no guard of an Imperial hold, no Altmer)."""
    npc = npc or {}
    race = str(npc.get('race') or '').strip().lower()
    if not race or 'altmer' in race or 'high elf' in race or THALMOR_SIDE & set(members) or side == 'Imperial Legion':
        return False
    if 'nord' in race:
        return True
    home = f"{npc.get('home') or ''} {npc.get('location') or ''}".lower()
    return not members and _int(npc.get('guard')) <= 0 and bool(home.strip()) and not any(c in home for c in CITIES)


def religion_for(members: list[str], entry: dict | None = None) -> str:
    """Religion: from a temple or priest faction the game reports, else the one the user set."""
    found = [RELIGIONS[m] for m in members or [] if m in RELIGIONS]
    if found:
        return f"follows {' and '.join(dict.fromkeys(found))}"
    return ((entry or {}).get('religion') or '').strip()


def war_side_for(members: list[str], npc: dict | None = None, entry: dict | None = None, world: dict | None = None) -> str:
    """Side in the civil war: a Stormcloak or Legion membership the game reports, else a guard's hold side, else the
    one typed."""
    found = [m for m in members or [] if m in WAR_FACTIONS]
    if found:
        return found[0]
    npc = npc or {}
    side = hold_side(str(npc.get('hold') or ''), world) if _int(npc.get('guard')) > 0 else ''
    return side or ((entry or {}).get('war_side') or '').strip()


def stances_for(entry: dict | None, npc: dict | None, world: dict | None = None, members: list[str] | None = None) -> dict:
    """The stances in use: the automatic ones, with the user's pinned ones on top."""
    if members is None:
        members = members_for(entry, npc)
    out = auto_stances(members, npc, world)
    out.update((entry or {}).get('stances') or {})
    return out


def members_for(entry: dict | None, npc: dict | None) -> list[str]:
    pinned = ((entry or {}).get('pinned') or {})
    if 'member_of' in pinned:
        return [m.strip() for m in pinned['member_of'].split(',') if m.strip()]
    return live_members(npc or {})


# ---------------------------------------------------------------------------
# The prompt
# ---------------------------------------------------------------------------

def custom_lines(text: str) -> list[str]:
    return [line.strip() for line in (text or '').splitlines() if line.strip()]


LIFE = (('home', 'Home'), ('role', 'Role'), ('follower', 'Follower'), ('member_of', 'Member of'))  # in the order shown
RELATIVE_NAME = re.compile(r'[,(:]')  # a family line names the relative before the first of these


def _row(label: str, value) -> list[str]:
    """One "- Label: value" line, or none for an empty value."""
    value = str(value or '').strip()
    return [f"- {label}: {value}"] if value else []


def stance_text(stances: dict) -> str:
    """Stances as "loves A; likes B, C; ..." (strongest liking first), '' when there are none."""
    parts = []
    for stance in STANCES:
        names = sorted(f for f, s in stances.items() if s == stance)
        if names:
            parts.append(f"{stance} {', '.join(names)}")
    return '; '.join(parts)


def _age(sheet: dict) -> str:
    """'child' when the game says so (it wins), else the age group typed."""
    if _int(sheet['npc'].get('minor')) > 0:
        return 'child'
    return (sheet['entry'].get('locked') or {}).get('age_group', '')


def identity_lines(sheet: dict) -> list[str]:
    """Race and sex (typed, else the game's while the NPC has an entry or a facts history), age, and Alive only when
    dead."""
    entry, npc = sheet['entry'], sheet['npc']
    lines = []
    for k, label in LOCKED:
        if k == 'age_group':
            lines += _row(label, _age(sheet))
            continue
        game = str(npc.get(k) or '').strip() if entry or sheet['known'] is not None else ''
        value = (entry.get('locked') or {}).get(k) or game
        lines += _row(label, value.capitalize() if k == 'race' and value.isupper() else value)
    return lines + _row('Alive', sheet['live']['alive'])


def belief_lines(sheet: dict) -> list[str]:
    entry, npc, members, world = sheet['entry'], sheet['npc'], sheet['members'], sheet['world']
    values = entry.get('values') or (sheet['known'] or {}).get('values')
    return (_row('Religion', religion_for(members, entry)) + _row('Side in the war', war_side_for(members, npc, entry, world))
            + _row('Feelings toward groups', stance_text(stances_for(entry, npc, world, members)))
            + _row('Cares about and will not do', values))


PREFERENCE_FACTS = ('fact_mlwt_', 'fact_mae_')  # the modules' preference facts in the npc file: Touch, OStim Expansion


def _installed_modules(sheet: dict):
    """The module names installed (given, else ui_tab.installed_modules); None outside Mantella (no check)."""
    if sheet.get('installed') is not None:
        return sheet['installed']
    if not os.path.isdir('data/actions'):
        return None
    from . import ui_tab
    return ui_tab.installed_modules()


def _sheet_day(sheet: dict) -> int | None:
    """The game day a sheet is read on: the talk's, else the game's day file."""
    return sheet['today'] if sheet.get('today') is not None else lw_state.load_today()


def module_preferences(sheet: dict) -> list[tuple[str, str, str]]:
    """(fact key, module, text) of each module preference fact in the npc file, in PREFERENCE_FACTS order; a module
    not installed gives none (lw_state.game_facts' owner check)."""
    installed = _installed_modules(sheet)
    out = []
    for prefix in PREFERENCE_FACTS:
        keys = sorted(k for k in sheet['npc'] if str(k).lower().startswith(prefix))
        for key in keys:
            out += [(key, lw_state.fact_owner(key) or '', r['text'])
                    for r in lw_state.game_facts({key: sheet['npc'][key]}, _sheet_day(sheet), installed, prefix)]
    return out


def _masked_lines(sheet: dict, lines: list[str]) -> list[str]:
    """lines with the player's name masked for an NPC who never learned it (sheet.mask_for with known_as)."""
    from . import sheet as player_sheet  # not at the top: sheet.py imports this module
    mask = player_sheet.mask_for(sheet['player'] or '', sheet['known_as'])
    return [mask(line) for line in lines] if mask else lines


# Every other fact a module writes in the npc file (fact_* keys) sits in one sheet slot, so nothing is sent twice: exact
# keys first, then prefixes; any other fact_ key goes to the custom group. Preferences have their own group (above) and
# Survival's right-now facts are sent fresh with each reply instead (right_now_fact).
MODULE_FACT_ROUTES = {
    'fact_saved': 'care', 'fact_fought': 'together', 'fact_customer': 'standing', 'fact_loan': 'debt', 'fact_lender': 'lender',
    'fact_debts': 'debt', 'fact_contracts': 'orders',
    'fact_affection': 'intimate', 'fact_affection_together': 'intimate',
    'fact_mlwf_together': 'together', 'fact_mlwf_grown': 'together', 'fact_mlwf_waited': 'together',
    'fact_mlwf_back': 'together', 'fact_mlwf_loyalty': 'orders', 'fact_mlwf_orders': 'orders', 'fact_mlwf_party': 'party', 'fact_mlwf_habits': 'habits'}
MODULE_FACT_PREFIXES = (('fact_maras_kin_', 'custom'),  # a relative's marriage to the player, not their own
                        ('fact_maras_', 'partner'), ('fact_surv_', 'habits'))
# World merged these into fact_saved and fact_fought and clears them on its next write; a copy left in an old file is
# already counted in the merged line, so it is skipped
RETIRED_FACTS = ('fact_healed', 'fact_defended', 'fact_friendly_fire', 'fact_dungeons', 'fact_kills', 'fact_strongest',
                 'fact_strongest_player')
# World's fact_saved ("With <player>: they saved you twice; heals 4 to you; hits 2 to you") is a life debt only when it
# counts a rescue; heals and friendly hits alone are help in fights
WORLD_SAVE = re.compile(r"\b(?:they|you) saved (?:you|them)\b", re.I)
MODULE_SLOTS = {'partner': ('player ties', 'Partner'), 'standing': ('player ties', 'Standing'),
                'intimate': ('player ties', 'Intimacy'), 'debt': ('player ties', 'Debt'),
                'life_debt': ('player ties', 'Life debt'), 'care': ('player ties', 'In fights'),
                'together': ('player ties', 'Together'), 'orders': ('life', 'Orders'), 'party': ('life', 'Party'),
                'habits': ('life', 'Habits'), 'lender': ('life', 'Loans'), 'custom': ('custom', 'From a mod')}  # slot -> (group, label)
UNLABELLED = ('orders', 'party', 'custom', 'lender')  # in the prompt the module's text alone: it says what it is
REPLACING = (('fact_saved', 'life_debt'), ('fact_affection_together', 'intimate'))  # counted by the game: win over the remembered line
MODULE_SLOT_CAPS = {'together': 2, 'habits': 3}  # a long-serving follower's sheet stays near its old size
MODULE_CHARS = 300  # a module line is cut to this
MODULE_TOKENS = 150  # all module lines of one sheet in a talk alone, highest priority first
MIN_GROUP_MODULE_TOKENS = 60  # in a group each NPC's module lines still get this many (the memory block's facts shrink too)


def right_now_fact(row: dict) -> bool:
    """A Survival fact about right now: undated and either priority 3 ("Player is freezing.") or lasting at most until
    today (SetNowFact: "Player is carrying no food."). Sent fresh with each reply (__init__.now_facts_line), never kept
    on the sheet."""
    return (str(row.get('key', '')).startswith('fact_surv_') and row['day'] < 0
            and (row['priority'] >= 3 or row.get('expires', -1) >= 0))


def _module_slot(row: dict) -> str | None:
    """The sheet slot of one module fact row (lw_state.game_facts), None when another place sends it or it is retired."""
    key = row['key']
    if key.startswith(PREFERENCE_FACTS) or key in RETIRED_FACTS or right_now_fact(row):
        return None
    if key == 'fact_saved' and WORLD_SAVE.search(row['text']):
        return 'life_debt'
    return MODULE_FACT_ROUTES.get(key) or next((slot for prefix, slot in MODULE_FACT_PREFIXES if key.startswith(prefix)),
                                               'custom')


def _dated(row: dict, today: int | None) -> str:
    """The module's text with how long ago its day was (World and OStim Expansion write their lines for that)."""
    if row['day'] < 0 or today is None:
        return row['text']
    from . import memory  # not at the top: memory.py uses this module
    return f"{row['text']} ({memory._ago(today - row['day'])})"


def _full(slot: str, taken: dict) -> bool:
    cap = MODULE_SLOT_CAPS.get(slot)
    return cap is not None and taken.get(slot, 0) >= cap


def _module_line(sheet: dict, slot: str, text: str) -> str:
    """One module line as sent: "- Label: text" (the text alone for UNLABELLED slots), the player's name masked for an
    NPC who never learned it (before the cut), cut to MODULE_CHARS."""
    from . import sheet as player_sheet  # not at the top: sheet.py imports this module
    mask = player_sheet.mask_for(sheet.get('player') or '', sheet.get('known_as')) or (lambda value: value)
    label = '' if slot in UNLABELLED else MODULE_SLOTS[slot][1]
    if not label:
        return player_sheet.clipped(f"- {mask(text)}", MODULE_CHARS)
    return player_sheet.clipped(f"- {label}: {player_sheet.masked_value(label, text, mask)}", MODULE_CHARS)


def _module_budget(sheet: dict) -> int:
    """MODULE_TOKENS shared by the NPCs in the talk, never under MIN_GROUP_MODULE_TOKENS (as memory.memory_text shares
    the facts budget)."""
    return max(MODULE_TOKENS // max(1, sheet.get('speakers') or 1), MIN_GROUP_MODULE_TOKENS)


# Who someone is, not what they did lately (Survival: the player is a vampire, "You are a (pure-blood) vampire", the
# player's werewolf change): first in their slot, so the Habits cap never drops them for a meal or a bed.
IDENTITY_FACTS = frozenset({'fact_surv_v_player', 'fact_surv_v_self', 'fact_surv_wolf'})


def _ranked(rows: list[dict]) -> list[dict]:
    """Identity facts first; then higher priority first; within a priority a dated fact before an undated one,
    newest first."""
    return sorted(rows, key=lambda r: (r.get('key') not in IDENTITY_FACTS, -r['priority'], r['day'] < 0, -r['day']))


def _module_facts(sheet: dict) -> list[dict]:
    from . import memory  # not at the top: memory.py uses this module
    today = _sheet_day(sheet)
    out, taken, used, budget = [], {}, 0, _module_budget(sheet)
    for row in _ranked(lw_state.game_facts(sheet['npc'], today, _installed_modules(sheet))):
        slot = _module_slot(row)
        if slot is None or _full(slot, taken):
            continue
        text = _dated(row, today)
        line = _module_line(sheet, slot, text)
        cost = memory.tokens(line) + 1
        if used + cost > budget:
            continue  # a long line should not stop shorter, less important ones
        taken[slot], used = taken.get(slot, 0) + 1, used + cost
        out.append({'key': row['key'], 'module': lw_state.fact_owner(row['key']) or 'a mod', 'slot': slot,
                    'text': text, 'line': line, 'replaces': (row['key'], slot) in REPLACING})
    return out


def module_facts(sheet: dict) -> list[dict]:
    """The modules' facts on this sheet, each {'key', 'module', 'slot', 'text' (for the page), 'line' (as sent),
    'replaces'}, in _ranked order: expired ones and those of a module not installed left out (lw_state.game_facts), at
    most MODULE_SLOT_CAPS per slot and _module_budget tokens of lines in all. Worked out once per sheet (today: the
    talk's day, else the game's day file)."""
    if 'module_facts' not in sheet:
        sheet['module_facts'] = _module_facts(sheet)
    return sheet['module_facts']


def module_fact_lines(npc: dict, player: str, today: int | None = None, installed=None) -> list[str]:
    """The module lines one NPC's sheet sends in a talk alone, unmasked (for the debug log)."""
    return [f['line'] for f in module_facts({'npc': npc or {}, 'player': player, 'today': today, 'installed': installed})]


def _of_group(sheet: dict, group: str) -> list[dict]:
    return [f for f in module_facts(sheet) if MODULE_SLOTS[f['slot']][0] == group]


def module_lines(sheet: dict, group: str) -> list[str]:
    """The modules' lines of one sheet group, as sent (_module_line)."""
    return [f['line'] for f in _of_group(sheet, group)]


def _module_ties(sheet: dict) -> dict:
    """{slot: [(line, replaces), ...]} of the modules' ties to the player, for sheet.player_lines."""
    ties = {}
    for f in _of_group(sheet, 'player ties'):
        ties.setdefault(f['slot'], []).append((f['line'], f['replaces']))
    return ties


def preference_lines(sheet: dict) -> list[str]:
    """Likes and dislikes (typed or from a talk), then what the modules learned (Touch, OStim Expansion; "Favourite
    positions with <player>"), the player's name masked for an NPC who never learned it."""
    return _masked_lines(sheet, _row('Likes', sheet['entry'].get('likes')) + _row('Dislikes', sheet['entry'].get('dislikes'))
                         + [f"- {text}" for _, _, text in module_preferences(sheet)])


def _beliefs(sheet: dict) -> dict:
    """What the NPC believes in place of a game-owned fact: the facts history's belief lines, else the pinned values."""
    known = sheet['known']
    if known is not None:
        return known.get('beliefs') or {}
    return sheet['entry'].get('pinned') or {}


def _belief_row(sheet: dict, k: str, label: str) -> list[str]:
    """The belief for k, labelled as the NPC's own view when it comes from the facts history (role is never a game
    truth, so it keeps its plain label)."""
    beliefs = _beliefs(sheet)
    if k not in beliefs:
        return []
    if sheet['known'] is not None and k != 'role':
        label = f"{label} (as {sheet['npc'].get('name')} sees it)"
    return _row(label, beliefs[k])


def _known_ties(sheet: dict) -> dict:
    """Partner and standing from the facts history: the game's (the partner links) win, then the NPC's belief, then
    what a talk said."""
    entry, known = sheet['entry'], sheet['known']
    partner = (list(known.get('partner') or []) or _belief_row(sheet, 'partner', 'Partner')
               or _row('Partner', slot_value(entry, 'partner_talk')))
    standing = (_row('Standing', sheet['live'].get('standing')) or _belief_row(sheet, 'standing', 'Standing')
                or _row('Standing', slot_value(entry, 'standing_talk')))
    return {'partner': partner, 'standing': standing}


def player_tie_lines(sheet: dict) -> list[str]:
    """Partner, standing and the ties kept in memory (sheet.player_lines); without a memory only the game's and typed
    ones. With a facts history, its partner links and standing are used. The modules' ties follow their slot's line."""
    from . import sheet as player_sheet  # not at the top: sheet.py imports this module
    given = _known_ties(sheet) if sheet['known'] is not None else None
    return player_sheet.player_lines(sheet['memory'], sheet['npc'], sheet['entry'], sheet['player'], given,
                                     sheet['known_as'], _module_ties(sheet))


def _relative_name(line: str) -> str:
    return RELATIVE_NAME.split(line, 1)[0].strip()


def _relative_text(line: str, dead: set) -> str:
    """A typed family line, with "(dead)" when the relative it names is in dead (lowercase names)."""
    name = _relative_name(line)
    if not name or '(dead)' in line:
        return line
    return f"{line} (dead)" if name.lower() in dead else line


def family_lines(sheet: dict) -> list[str]:
    """One Family row: the typed lines (a relative whose npc file says dead is marked), then the game's family ties
    not typed already; then the facts history's spouse and courting lines."""
    known = sheet['known'] or {}
    typed = custom_lines(sheet['entry'].get('family', ''))
    dead = dead_names([_relative_name(line) for line in typed])
    typed_names = {_relative_name(line).lower() for line in typed}
    tied = [t for t in known.get('family') or [] if t.split(' (', 1)[0].strip().lower() not in typed_names]
    parts = ['; '.join(_relative_text(line, dead) for line in typed), ', '.join(tied)]
    return _row('Family', '; '.join(p for p in parts if p)) + list(known.get('links') or [])


def life_lines(sheet: dict) -> list[str]:
    """Home, role, follower, member of: the NPC's belief in its place, else the game's ("travels with <player>": the
    player's name masked for an NPC who never learned it); then the modules' life lines (Followers' orders and party,
    habits)."""
    own = [line for k, label in LIFE for line in (_belief_row(sheet, k, label) or _row(label, sheet['live'].get(k, '')))]
    return _masked_lines(sheet, own) + module_lines(sheet, 'life')


VISITED_SHOWN = 8  # places named on the sheet; the game keeps the newest 40 in the NPC file


def places_visited(npc: dict, limit: int = VISITED_SHOWN) -> str:
    """The places the NPC has been to with the player (the NPC file's visited list, newest last) as text, newest
    first, each once, at most limit; '' when there are none."""
    visited = (npc or {}).get('visited')
    if not isinstance(visited, list):
        return ''
    names = [p.strip() for p in reversed(visited) if isinstance(p, str) and p.strip()]
    return ', '.join(list(dict.fromkeys(names))[:limit])


def knowledge_lines(sheet: dict) -> list[str]:
    """What the NPC was shown proof of in a custom event (sheet.knows_lines: Knows, Was shown). The places been with
    the player are not sent: Knowledge already sends them and filters its lore by the knowledge levels. The group
    keeps the page rows (SHEET_ROWS) in line with SHEET_GROUPS."""
    from . import sheet as player_sheet  # not at the top: sheet.py imports this module
    return _masked_lines(sheet, player_sheet.knows_lines(sheet['memory'])) if sheet['memory'] is not None else []


def own_lines(sheet: dict) -> list[str]:
    known = sheet['known']
    lines = (known.get('custom') or []) if known is not None else custom_lines(sheet['entry'].get('custom', ''))
    return [f"- {line}" for line in lines] + module_lines(sheet, 'custom')  # then a fact from a module the Hub does not know


SHEET_GROUPS = (identity_lines, belief_lines, preference_lines, player_tie_lines, family_lines, life_lines,
                knowledge_lines, own_lines)


def fact_lines(npc: dict, entry: dict | None, player: str, world: dict | None = None, memory: dict | None = None,
               known: dict | None = None, known_as: str | None = None, installed=None, today: int | None = None,
               speakers: int = 1) -> list[str]:
    """The character sheet of one NPC as fact lines, by group (SHEET_GROUPS order): identity, beliefs, preferences,
    ties to the player (memory: the NPC's memory dict; None gives no memory-based lines), family, life, custom lines.
    Empty rows are left out. known: what the save's facts history holds (facts_history.background_lines): 'live' (the
    current visible game values, in place of the live ones), 'beliefs', 'partner' and 'links' (link lines), 'family'
    (game family ties), 'custom' (the user's and the causes' lines, in place of the entry's), 'values'. known_as: how
    the NPC knows the player when they never learned the name (the remembered ties say it instead of the name).
    installed: the module names, for the modules' lines (None: read them, no check outside Mantella). today: the game
    day the talk started, for the modules' facts' expiry and dates (None: the game's day file). speakers: how many NPCs
    are in the talk; the modules' lines share their budget (_module_budget)."""
    sheet = {'npc': npc or {}, 'entry': entry or {}, 'player': player, 'world': world, 'memory': memory, 'known': known,
             'known_as': known_as, 'installed': installed, 'today': today, 'speakers': speakers}
    sheet['live'] = dict(live_values(sheet['npc'], player), **((known or {}).get('live') or {}))
    sheet['members'] = members_for(sheet['entry'], sheet['npc'])
    return [line for build in SHEET_GROUPS for line in build(sheet)]


def _memory_of(store, npc: dict) -> dict | None:
    """The NPC's memory, read only (None without a store)."""
    if store is None:
        return None
    from . import memory  # not at the top: memory.py uses this module
    return memory._peek(store, str(npc.get('name') or '').strip(), str(npc.get('ref_id') or ''))


def prompt_text(speakers: list[dict], player: str, world: dict | None = None, path=None, store=None) -> str:
    """The Facts block for the NPCs in the talk: each NPC with an entry (the user's, or shipped defaults alone), and
    anyone whose partner the game knows (a spouse is told so even without an entry). store: the memory store, for the
    ties to the player kept in memory and this save's talk rows (entry_for_save)."""
    data, talk = load(path), sheet_talk.load(store)
    blocks = []
    for npc in speakers or []:
        name = str(npc.get('name') or '').strip()
        if not name:
            continue
        entry = entry_for_save(name, npc.get('race', ''), store, data=data, talk=talk)
        if entry is None:
            lines = _row('Partner', live_partner(npc, player))
        else:
            lines = fact_lines(npc, entry, player, world, _memory_of(store, npc))
        if lines:
            blocks.append(f"Facts about {name} (always true; never contradict them, whatever the bio, memories or "
                          f"anyone in the talk says):\n" + '\n'.join(lines))
    return '\n\n'.join(blocks)


def add_to_parts(ordered: dict, text: str) -> dict:
    """The Facts go above the bios: at the start of Mantella's background part (after its header), else of its text."""
    if not text:
        return ordered
    for k in ('background', 'mantella', 'overview'):
        part = ordered.get(k)
        if isinstance(part, str) and part.strip():
            head, sep, rest = part.partition('\n')
            if head.startswith('# ') and sep:
                ordered[k] = f"{head}\n{text}\n\n{rest.lstrip()}"
            else:
                ordered[k] = f"{text}\n\n{part}"
            return ordered
    return ordered


def remember_locked(speakers: list[dict], path=None) -> int:
    """Race and sex read from the game once, for NPCs with an entry that has none yet. Returns how many were filled."""
    filled = 0
    data = load(path)
    for npc in speakers or []:
        name = str(npc.get('name') or '').strip()
        entry = entry_for(name, npc.get('race', ''), data=data) if name else None
        if not is_user_entry(entry):  # never make a user entry for an NPC that only has shipped defaults
            continue
        locked = dict(entry.get('locked') or {})
        new = {k: str(npc.get(k)).strip() for k, _ in LOCKED if not locked.get(k) and str(npc.get(k) or '').strip()}
        if new:
            locked.update(new)
            if save_entry(entry.get('name') or name, entry.get('race', ''), dict(entry, locked=locked), path):
                filled += 1
                data = load(path)
    return filled


# ---------------------------------------------------------------------------
# The action gates
# ---------------------------------------------------------------------------

def intimacy_mode(values: dict | None = None) -> str:
    """The Intimacy setting in force: the channel file both sides write (the MCM writes it too), else the setting.
    Older values: 0 or Strict is Lovers only, 1, 2, Relaxed or Any adult is NPC decides."""
    number = (lw_state._read(INTIMACY_FILE).get('int') or {}).get('intimacy_check')
    if isinstance(number, int) and not isinstance(number, bool) and 0 <= number <= 2:
        return INTIMACY_MODES[min(number, 1)]
    mode = (values or {}).get('intimacy_check')
    mode = settings.OLD_INTIMACY.get(mode, mode)
    return mode if mode in INTIMACY_MODES else settings.DEFAULTS['intimacy_check']


def intimacy_choice(npc: dict, data=None, path=None) -> str:
    """This NPC's own Intimacy choice: 'never' (the Characters page flag), 'willing' (the flag, or Always willing on the
    game's hotkey: allow_intimacy in their file) or 'default'. Never wins when both are set."""
    entry = entry_for(str((npc or {}).get('name') or ''), (npc or {}).get('race', ''), path, data) or {}
    flags = entry.get('flags') or {}
    if flags.get('never_intimate'):
        return 'never'
    if flags.get('bypass_intimacy') or _int((npc or {}).get('allow_intimacy')) == 1:
        return 'willing'
    return 'default'


def write_intimacy_mode(mode: str) -> bool:
    """Tells the game the Intimacy setting (it keeps it in the MCM's global). False when unknown or not written."""
    if mode not in INTIMACY_MODES:
        return False
    try:
        lw_state.write_json(INTIMACY_FILE, {'int': {'intimacy_check': INTIMACY_MODES.index(mode)}})
        return True
    except OSError:
        return False


def for_actions(speakers: list[dict], mode: str = 'lovers_only', path=None) -> list[dict]:
    """The speakers as the action filter sees them before absolute commands: the Intimacy setting (NPC decides: every
    adult) and the Intimacy: always willing and Always close flags. Children, and speakers the game has not confirmed as
    adults yet (no npc file, a broken one, no minor key: action_filter.adult), are left as they are. Copies."""
    data = load(path)
    out = []
    for s in speakers or []:
        s = dict(s)
        if action_filter.adult(s):
            entry = entry_for(str(s.get('name') or ''), s.get('race', ''), data=data) or {}
            flags = entry.get('flags') or {}
            if flags.get('always_close'):
                s['close'] = max(1, _int(s.get('close')))
            if flags.get('bypass_intimacy') or mode == 'npc_decides':
                s['intimate'] = 1
        out.append(s)
    return out


def final_limits(speakers: list[dict], path=None) -> list[dict]:
    """What nothing overrides, applied last: Never intimate shuts the intimate gate (also under a command), and a child
    is never close or intimate, nor is anyone the game has not confirmed as an adult (action_filter.adult). Copies."""
    data = load(path)
    out = []
    for s in speakers or []:
        s = dict(s)
        if not action_filter.adult(s):
            s['close'], s['intimate'] = 0, 0
        elif ((entry_for(str(s.get('name') or ''), s.get('race', ''), data=data) or {}).get('flags') or {}).get('never_intimate'):
            s['intimate'] = 0
        out.append(s)
    return out


def write_game_flags(path=None) -> None:
    """The flags for the game side (MLW_Channel.NpcFlag): "<name>|<flag>" = 1 in lowercase, as JsonUtil looks keys
    up; by name, the way the game knows them. Rewritten only when they changed. Never raises."""
    try:
        values = {}
        with _lock:
            _cache['stamp'] = None  # read now, on this thread: a read that fails here is never written out
            npcs = load(path).get('npcs') or {}
            lw_state.guard_save(path or PATH)  # never rewrite the game's flags from a read that failed
        for entry in npcs.values():
            name = (entry.get('name') or '').strip().lower()
            for k in FLAG_KEYS:
                if name and (entry.get('flags') or {}).get(k):
                    values[f"{name}|{k}"] = 1
        current = lw_state._read(FLAGS_FILE, retry=False).get('int')
        if current != values and (values or current):
            lw_state.write_json(FLAGS_FILE, {'int': values})
    except Exception as e:
        logging.getLogger('Mantella').warning(f"Living World: could not write the character flags for the game ({e})")


# ---------------------------------------------------------------------------
# The Characters page
# ---------------------------------------------------------------------------

def _npc_files(data_dir=None):
    """(flattened data, mtime, base id) of every npc file the game wrote; unreadable ones skipped."""
    folder = os.path.join(data_dir or lw_state.DATA_DIR, 'npc')
    try:
        files = os.listdir(folder)
    except OSError:
        return
    for f in files:
        if not f.endswith('.json'):
            continue
        try:
            with open(os.path.join(folder, f), 'rb') as fh:
                data = lw_state._flatten(json.loads(lw_state.decode(fh.read())))
            stamp = os.path.getmtime(os.path.join(folder, f))
        except (OSError, ValueError, AttributeError):
            continue
        yield data, stamp, f[:-5].upper()


def game_npc(name, race='', data_dir=None) -> dict:
    """The newest npc file the game wrote for this name (race first when several share it), flattened; {} if none."""
    low, race_low = (name or '').strip().lower(), (race or '').strip().lower()
    if not low:
        return {}
    found = []
    for data, stamp, base in _npc_files(data_dir):
        if str(data.get('name') or '').strip().lower() == low:
            data.setdefault('base_id', base)  # as lw_state.load_npc: their ties are found by it
            found.append((str(data.get('race') or '').strip().lower() == race_low, stamp, data))
    if not found:
        return {}
    found.sort(key=lambda t: (t[0], t[1]), reverse=True)
    return found[0][2]


def dead_names(names, data_dir=None) -> set:
    """The names (lowercase) among names whose newest npc file says dead; one pass over the npc folder."""
    wanted = {str(n).strip().lower() for n in names or [] if str(n).strip()}
    if not wanted:
        return set()
    newest: dict = {}
    for data, stamp, _ in _npc_files(data_dir):
        low = str(data.get('name') or '').strip().lower()
        if low in wanted and stamp >= newest.get(low, (-1.0, None))[0]:
            newest[low] = (stamp, data)
    return {low for low, (_, data) in newest.items() if live_alive(data)}


def stance_rows(entry: dict | None, npc: dict | None, world: dict | None = None) -> list[list]:
    """[faction, stance, pinned] for the stance table: the automatic ones and the pinned ones."""
    entry = entry or {}
    auto = auto_stances(members_for(entry, npc), npc, world)
    pinned = entry.get('stances') or {}
    names = list(auto) + [f for f in pinned if f not in auto]
    return [[f, pinned.get(f, auto.get(f, 'neutral')), f in pinned] for f in names]


def pinned_stances(rows, auto: dict) -> dict:
    """The stances to keep from the table: a row ticked Pin, or one whose stance is not the automatic one (the user
    changed or added it). Rows with no faction or an unknown stance are dropped."""
    out = {}
    for row in rows or []:
        if not isinstance(row, (list, tuple)) or len(row) < 2:
            continue
        faction, stance = _text(row[0], 80), str(row[1] or '').strip().lower()
        pin = row[2] if len(row) > 2 else False
        pin = pin is True or str(pin).strip().lower() in ('true', '1', 'yes', 'x')
        if faction and stance in STANCES and (pin or auto.get(faction) != stance):
            out[faction] = stance
    return out


def editor_entry(locked: dict, live: dict, pins: dict, stance_table, custom: str, flags: dict, npc: dict | None = None,
                 world: dict | None = None) -> dict:
    """An entry from the page's fields: live values are kept only where Pin is ticked."""
    pinned = {k: _text(live.get(k)) for k, _ in LIVE if pins.get(k)}
    members = [m.strip() for m in pinned['member_of'].split(',') if m.strip()] if 'member_of' in pinned else live_members(npc or {})
    return clean({'locked': locked, 'pinned': pinned,
                  'stances': pinned_stances(stance_table, auto_stances(members, npc, world)),
                  'custom': custom or '', 'flags': {k: bool(flags.get(k)) for k in FLAG_KEYS}})


# ---------------------------------------------------------------------------
# The Characters page: the sheet as rows
# ---------------------------------------------------------------------------

SHEET_GROUP_NAMES = ('identity', 'beliefs', 'preferences', 'player ties', 'family', 'life', 'knowledge',
                     'custom')  # SHEET_GROUPS order
MEMORY_ROWS = (('intimate', 'Intimacy'), ('debt', 'Debt'), ('life_debt', 'Life debt'))  # from memory only, read only


def _sheet_row(group: str, slot: str, label: str, value, source: str, locked: bool = False, editable: bool = False,
               was: str = '', this_save: bool = False) -> dict:
    """One page row; this_save: the value comes from this save's talks (entry_for_save), not the shared sheet."""
    return {'group': group, 'slot': slot, 'label': label, 'value': str(value or '').strip(), 'source': source,
            'locked': locked, 'editable': editable, 'was': was, 'this_save': this_save}


def _slot_source(entry: dict, slot: str, value: str) -> str:
    """Who set a slot's value as a row says it: you or talk; a shipped default has no owner (''), and a value saved
    before sources were kept was typed by the user."""
    if not value:
        return ''
    origin = _dict(entry.get('source')).get(slot)
    if origin == 'default':
        return ''
    return origin if origin in SOURCES else 'you'


def _slot_row(sheet: dict, group: str, slot: str, label: str) -> dict:
    """An editable row for a sheet slot, from what the entry holds."""
    entry = sheet['entry']
    value = slot_value(entry, slot)
    return _sheet_row(group, slot, label, value, _slot_source(entry, slot, value), slot in (entry.get('locks') or []),
                      True, _dict(entry.get('was')).get(slot, ''), bool(value) and slot in (entry.get('save_talk') or []))


def _game_row(sheet: dict, group: str, slot: str, label: str, value: str) -> dict:
    """A row the game decides: shown read-only, the slot's lock as it is."""
    return _sheet_row(group, slot, label, value, 'game', slot in (sheet['entry'].get('locks') or []))


def _identity_rows(sheet: dict) -> list[dict]:
    """Race and sex (typed, else the game's), age (child when the game says so), Alive only when dead."""
    entry, npc = sheet['entry'], sheet['npc']
    typed_facts = entry.get('locked') or {}
    rows = []
    for k, label in LOCKED:
        if k == 'age_group':
            continue
        game, typed = str(npc.get(k) or '').strip(), typed_facts.get(k, '')
        value = typed or game
        source = 'you' if typed and typed.lower() != game.lower() else ('game' if value else '')
        shown = value.capitalize() if k == 'race' and value.isupper() else value
        rows.append(_sheet_row('identity', k, label, shown, source, bool(typed), True))
    if _int(npc.get('minor')) > 0:
        rows.append(_sheet_row('identity', 'age_group', 'Age', 'child', 'game'))
    else:
        age = typed_facts.get('age_group', '')
        rows.append(_sheet_row('identity', 'age_group', 'Age', age, 'you' if age else '', bool(age), True))
    if sheet['live']['alive']:
        rows.append(_sheet_row('identity', 'alive', 'Alive', sheet['live']['alive'], 'game'))
    return rows


def _stance_source(entry: dict, value: str) -> str:
    """Feelings toward groups: yours when you pinned one, a talk's when only talks set them, else the game's."""
    pinned, from_talk = entry.get('stances') or {}, set(entry.get('talk_stances') or [])
    if any(f not in from_talk for f in pinned):
        return 'you'
    return 'talk' if pinned else ('game' if value else '')


def _belief_rows(sheet: dict) -> list[dict]:
    """Religion and side in the war (the game's when a faction makes them clear), feelings toward groups (edited in
    their table), and what they care about."""
    entry, npc, members, world = sheet['entry'], sheet['npc'], sheet['members'], sheet['world']
    game_religion = religion_for(members, None)
    game_side = war_side_for(members, npc, None, world)
    stances = stance_text(stances_for(entry, npc, world, members))
    rows = [_game_row(sheet, 'beliefs', 'religion', 'Religion', game_religion) if game_religion
            else _slot_row(sheet, 'beliefs', 'religion', 'Religion'),
            _game_row(sheet, 'beliefs', 'war_side', 'Side in the war', game_side) if game_side
            else _slot_row(sheet, 'beliefs', 'war_side', 'Side in the war')]
    if stances:
        source = _stance_source(entry, stances)
        rows.append(_sheet_row('beliefs', 'stances', 'Feelings toward groups', stances, source,
                               this_save=source == 'talk' and bool(entry.get('save_stances'))))
    return rows + [_slot_row(sheet, 'beliefs', 'values', 'Cares about and will not do')]


def _preference_rows(sheet: dict) -> list[dict]:
    """Likes and dislikes (editable), then each module's learned preferences (read-only, labelled by the module)."""
    return ([_slot_row(sheet, 'preferences', 'likes', 'Likes'), _slot_row(sheet, 'preferences', 'dislikes', 'Dislikes')]
            + [_sheet_row('preferences', key, module, text, 'game') for key, module, text in module_preferences(sheet)])


def _tie_row(sheet: dict, slot: str, label: str, game: str, pin_key: str) -> dict:
    """Partner or standing: the game's wins, then a belief pinned in Facts history (both read-only here), then the
    editable slot a talk or the user set."""
    if game:
        return _game_row(sheet, 'player ties', slot, label, game)
    pinned = str(_dict(sheet['entry'].get('pinned')).get(pin_key) or '').strip()
    if pinned:
        return _sheet_row('player ties', slot, label, pinned, 'you')
    return _slot_row(sheet, 'player ties', slot, label)


def _remembered_row(sheet: dict, slot: str, label: str, parts: list) -> dict:
    """Met or wrong: what was typed (or a talk set), else what memory says (still editable: the user may correct it)."""
    row = _slot_row(sheet, 'player ties', slot, label)
    if row['value'] or not parts:
        return row
    from . import sheet as player_sheet  # not at the top: sheet.py imports this module
    _, value, limit = parts[0]
    return dict(row, value=player_sheet.clipped(value, limit), source='memory')


def _player_tie_rows(sheet: dict) -> list[dict]:
    """Partner, standing, the ties kept in memory (read-only: intimacy, debts, life debt; a module line that replaces
    one takes its place), how they met, the wrong; each slot's module rows right after it, in the order the prompt
    sends them (sheet.SLOTS)."""
    from . import sheet as player_sheet  # not at the top: sheet.py imports this module
    npc, player = sheet['npc'], sheet['player']
    parts = player_sheet.slot_parts(sheet['memory'], npc, sheet['entry'], player)
    replaced = {f['slot'] for f in _of_group(sheet, 'player ties') if f['replaces']}
    own = {'partner': [_tie_row(sheet, 'partner_talk', 'Partner', live_partner(npc, player), 'partner')],
           'standing': [_tie_row(sheet, 'standing_talk', 'Standing', live_standing(npc), 'standing')],
           'met': [_remembered_row(sheet, 'met', 'Met', parts['met'])],
           'wrong': [_remembered_row(sheet, 'wrong', 'Wrong', parts['wrong'])]}
    own.update({slot: [_sheet_row('player ties', slot, label, player_sheet.clipped(value, limit), 'memory')
                       for _, value, limit in parts[slot]] for slot, label in MEMORY_ROWS if slot not in replaced})
    rows = []
    for slot in player_sheet.SLOTS:
        note = player_sheet.not_sent_note(slot)  # an Annoyances switch keeps this slot out of the prompt
        rows += [dict(row, not_sent=note) if note else row for row in own.get(slot, []) + _module_rows(sheet, 'player ties', slot)]
    return rows


def _module_rows(sheet: dict, group: str, slot: str | None = None) -> list[dict]:
    """The modules' lines of one group (and slot, when given) as read-only rows: the fact key as slot, the module as
    source."""
    return [_sheet_row(group, f['key'], MODULE_SLOTS[f['slot']][1], f['text'], f['module']) for f in _of_group(sheet, group)
            if slot is None or f['slot'] == slot]


def _family_rows(sheet: dict) -> list[dict]:
    return [_slot_row(sheet, 'family', 'family', 'Family')]


def _life_rows(sheet: dict) -> list[dict]:
    """Home, role, follower, member of: a pinned belief (yours) else the game's; only role is edited on the page."""
    pinned, rows = _dict(sheet['entry'].get('pinned')), []
    for k, label in LIFE:
        value, source = (pinned[k], 'you') if k in pinned else (sheet['live'].get(k, ''), 'game')
        if str(value or '').strip():
            rows.append(_sheet_row('life', k, label, value, source, editable=k == 'role'))
    return rows + _module_rows(sheet, 'life')


def _knowledge_rows(sheet: dict) -> list[dict]:
    """Places been to with the player: the game's, read-only; then what they were shown proof of (read-only)."""
    from . import sheet as player_sheet  # not at the top: sheet.py imports this module
    places = places_visited(sheet['npc'])
    rows = [_sheet_row('knowledge', 'visited', 'Has been to', places, 'game')] if places else []
    proofs = player_sheet.knows_parts(sheet['memory']) if sheet['memory'] is not None else []
    return rows + [_sheet_row('knowledge', 'knows', label, player_sheet.clipped(value, limit), 'memory')
                   for label, value, limit in proofs]


def _custom_rows(sheet: dict) -> list[dict]:
    custom = sheet['entry'].get('custom', '')
    rows = [_sheet_row('custom', 'custom', 'Custom lines', custom, 'you', editable=True)] if str(custom).strip() else []
    return rows + _module_rows(sheet, 'custom')


SHEET_ROWS = (_identity_rows, _belief_rows, _preference_rows, _player_tie_rows, _family_rows, _life_rows,
              _knowledge_rows, _custom_rows)


def sheet_rows(entry: dict | None, npc: dict | None, player: str, memory: dict | None, world: dict | None = None,
               installed=None, today: int | None = None) -> list[dict]:
    """The character sheet of one NPC as page rows, in the groups and order fact_lines prints them (SHEET_GROUPS):
    {'group', 'slot', 'label', 'value', 'source', 'locked', 'editable', 'was', 'this_save'}. source: 'game' (the game decides; the
    row is read-only), 'memory' (worked out from what they remember), 'you', 'talk', or '' (empty, or a shipped
    default). Every editable sheet slot has a row even when empty, so the page can offer it; other rows only with a
    value. memory: the NPC's memory dict (None: no memory rows). installed, today: as fact_lines takes them. A module's
    line is a read-only row whose source is the module. this_save: the value comes from this save's talks (entry is
    entry_for_save's)."""
    sheet = {'npc': npc or {}, 'entry': entry or {}, 'player': player or '', 'world': world, 'memory': memory,
             'installed': installed, 'today': today}
    sheet['live'] = live_values(sheet['npc'], sheet['player'])
    sheet['members'] = members_for(sheet['entry'], sheet['npc'])
    return [row for build in SHEET_ROWS for row in build(sheet)]
