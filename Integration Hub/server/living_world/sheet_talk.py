"""What talks changed on each NPC's character sheet, per save (<conversations>/<world>/living_world/sheet_talk.json).

A talk's lasting changes (characters.apply_lasting) belong to the playthrough they happened in: a new game starts from
the shared sheet (living_world_characters.json: the user's typed values, locks and pins, which apply to every save) and
the shipped defaults. characters.entry_for_save lays this save's rows over those.

    {"version": 1, "npcs": {"<name|race>": {"name", "race", "slots": {slot: value}, "was": {slot: old value},
                                            "at": {slot: UTC ISO time}, "stances": {faction: stance},
                                            "slot_talks": {slot: {"talk", "seq"}}, "stance_talks": {faction: {"talk", "seq"}},
                                            "older_slots": {slot: [{"value", "was", "at", "talk", "seq"}, ...]},
                                            "older_stances": {faction: [{"value", "talk", "seq"}, ...]}}}}

slots and stances hold the newest change, the *_talks the talk it was made in (timeline.py) and the older_* the changes
before it, oldest first. After loading a save from before a talk, its changes are set aside and the newest change that
save did have shows again (seen_by). A change without a talk (made before this was kept, or without the game's talk
counter) always counts.

Read and written like facts_history.json: a file that exists but could not be read is never saved over."""
import json
import os
import re

from . import lw_state, timeline

FILE = 'sheet_talk.json'
RECORD_PARTS = ('slots', 'was', 'at', 'stances')  # each a {key: text} dict
TALKS = {'slots': 'slot_talks', 'stances': 'stance_talks'}  # values part -> the talk each value was made in
OLDER = {'slots': 'older_slots', 'stances': 'older_stances'}  # values part -> the changes before each value
SLOT_NOTES = ('was', 'at')  # kept next to a slot's value
MAX_OLDER = 30  # older changes kept per slot or stance, the newest ones


def path(store) -> str:
    return os.path.join(store.root, FILE)


def empty() -> dict:
    return {'version': 1, 'npcs': {}}


def _texts(value) -> dict:
    """A {key: text} dict with only text keys and non-empty text values (a hand edit can leave anything there)."""
    if not isinstance(value, dict):
        return {}
    return {k: v for k, v in value.items() if isinstance(k, str) and isinstance(v, str) and v.strip()}


def _talk_of(item) -> dict:
    """The talk a change was made in, {'talk', 'seq'}; {} when none is kept."""
    item = item if isinstance(item, dict) else {}
    talk, seq = item.get('talk'), item.get('seq')
    if not isinstance(talk, str) or not talk or not isinstance(seq, int) or isinstance(seq, bool):
        return {}
    return {'talk': talk, 'seq': seq}


def _older_changes(value) -> dict:
    """{key: [change, ...]} with only changes that hold a value; keys without any are left out."""
    out = {}
    for key, changes in (value.items() if isinstance(value, dict) else ()):
        kept = [dict(_texts({k: c.get(k) for k in ('value', *SLOT_NOTES)}), **_talk_of(c))
                for c in (changes if isinstance(changes, list) else []) if isinstance(c, dict)]
        kept = [c for c in kept if 'value' in c]
        if isinstance(key, str) and kept:
            out[key] = kept
    return out


def clean_record(record) -> dict:
    """One NPC's record with only known parts."""
    record = record if isinstance(record, dict) else {}
    out = {part: _texts(record.get(part)) for part in RECORD_PARTS}
    for part in TALKS:
        talks = record.get(TALKS[part])
        talks = {key: _talk_of(talk) for key, talk in (talks.items() if isinstance(talks, dict) else ())}
        out[TALKS[part]] = {key: talk for key, talk in talks.items() if talk}
        out[OLDER[part]] = _older_changes(record.get(OLDER[part]))
    out['name'] = str(record.get('name') or '') if isinstance(record.get('name'), str) else ''
    out['race'] = str(record.get('race') or '') if isinstance(record.get('race'), str) else ''
    return out


def branch(store):
    """The line of talks of the loaded save (timeline.current); None when the store is another character's save (the
    NPCs page can show any save, the talk counter is the loaded one's): nothing is set aside or stamped there."""
    if not getattr(store, 'root', None):
        return None
    # Mantella names a save's folder after the player, letters and digits only, with a number behind it
    player = re.sub(r'[^A-Za-z0-9]', '', lw_state.load_player_name()).lower()
    folder = os.path.basename(os.path.dirname(os.path.abspath(store.root))).lower()
    if player and not re.fullmatch(re.escape(player) + r'\d*', folder):
        return None
    return timeline.current(store)


def talk_now(store) -> dict:
    """What a change made now carries (timeline.stamp_now); {} for another character's save (branch)."""
    return _talk_of(timeline.stamp_now(store)) if branch(store) is not None else {}


def _put(record: dict, part: str, key: str, change: dict) -> None:
    """Makes change ({value, was, at, talk, seq}) the value of key; an empty one removes the value."""
    holders = {'value': part, **({note: note for note in SLOT_NOTES} if part == 'slots' else {})}
    for name, holder in holders.items():
        record[holder].pop(key, None)
        record[holder].update({key: change[name]} if change.get(name) else {})
    record[TALKS[part]].pop(key, None)
    record[TALKS[part]].update({key: _talk_of(change)} if _talk_of(change) else {})


def change(record: dict, part: str, key: str, new: dict, talk: dict) -> None:
    """A talk's new value ({value, was, at}; talk: talk_now) of a slot or stance into a clean record, changed in place.
    The change it follows is kept for a save from before this talk; not when both are from one talk, nor when the new
    one has no talk: it then always counts."""
    old_talk = record[TALKS[part]].get(key, {})
    if not talk:
        record[OLDER[part]].pop(key, None)
    elif key in record[part] and old_talk != talk:
        notes = {note: record[note][key] for note in SLOT_NOTES if part == 'slots' and key in record[note]}
        older = record[OLDER[part]].setdefault(key, [])
        older.append({'value': record[part][key], **notes, **old_talk})
        del older[:-MAX_OLDER]
    _put(record, part, key, {**new, **talk})


def seen_by(record: dict, loaded) -> dict:
    """A copy of a record as the loaded save (branch) knows it: each value the newest one of a talk that led to it."""
    seen = clean_record(record)
    for part in TALKS:
        for key in list(seen[part]):
            if not timeline.usable(loaded, seen[TALKS[part]].get(key, {})):
                _put(seen, part, key, next((c for c in reversed(seen[OLDER[part]].get(key, [])) if timeline.usable(loaded, c)), {}))
    return seen


def forget_slots(record: dict, slots) -> None:
    """Removes these slots with everything kept about them, changed in place."""
    for part in ('slots', *SLOT_NOTES, TALKS['slots'], OLDER['slots']):
        for slot in slots:
            record[part].pop(slot, None)


def load(store) -> dict:
    """The whole file; empty without a store (or one with no folder), when missing, or on any problem (a file that could
    not be opened is then not saved over: lw_state.read_store_json)."""
    if not getattr(store, 'root', None):
        return empty()
    data = lw_state.read_store_json(path(store))
    if not isinstance(data, dict) or not isinstance(data.get('npcs'), dict):
        return empty()
    return {'version': 1, 'npcs': {k: clean_record(v) for k, v in data['npcs'].items()
                                   if isinstance(k, str) and isinstance(v, dict)}}


def save(store, data: dict) -> None:
    """Writes the file (temp file, then replaced). Raises OSError when this thread's last read of it failed."""
    file = path(store)
    lw_state.guard_save(file)
    os.makedirs(os.path.dirname(file), exist_ok=True)
    temp = lw_state.temp_path(file)
    with open(temp, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    lw_state.replace_file(temp, file)
