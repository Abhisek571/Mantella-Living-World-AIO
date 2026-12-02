"""What talks changed on each NPC's character sheet, per save (<conversations>/<world>/living_world/sheet_talk.json).

A talk's lasting changes (characters.apply_lasting) belong to the playthrough they happened in: a new game starts from
the shared sheet (living_world_characters.json: the user's typed values, locks and pins, which apply to every save) and
the shipped defaults. characters.entry_for_save lays this save's rows over those.

    {"version": 1, "npcs": {"<name|race>": {"name", "race", "slots": {slot: value}, "was": {slot: old value},
                                            "at": {slot: UTC ISO time}, "stances": {faction: stance}}}}

Read and written like facts_history.json: a file that exists but could not be read is never saved over."""
import json
import os

from . import lw_state

FILE = 'sheet_talk.json'
RECORD_PARTS = ('slots', 'was', 'at', 'stances')  # each a {key: text} dict


def path(store) -> str:
    return os.path.join(store.root, FILE)


def empty() -> dict:
    return {'version': 1, 'npcs': {}}


def _texts(value) -> dict:
    """A {key: text} dict with only text keys and non-empty text values (a hand edit can leave anything there)."""
    if not isinstance(value, dict):
        return {}
    return {k: v for k, v in value.items() if isinstance(k, str) and isinstance(v, str) and v.strip()}


def clean_record(record) -> dict:
    """One NPC's record with only known parts."""
    record = record if isinstance(record, dict) else {}
    out = {part: _texts(record.get(part)) for part in RECORD_PARTS}
    out['name'] = str(record.get('name') or '') if isinstance(record.get('name'), str) else ''
    out['race'] = str(record.get('race') or '') if isinstance(record.get('race'), str) else ''
    return out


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
