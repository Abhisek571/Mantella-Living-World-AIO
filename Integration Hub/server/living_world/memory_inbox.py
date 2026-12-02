"""Memories a game module adds to an NPC from Papyrus, through the NPC's file (the channel every module already writes):
a key memory_add_<module>_<id> holding "day|text" or "day|importance|text" (day: game days, GameDaysPassed;
importance 0 to 1). When that NPC joins a talk, each such entry becomes one dated memory of theirs, once: the key, its
day and text make the memory's key, so the same value is never added twice and the module never has to delete it.
Writing a new value under the same key adds a new memory.

For things worth remembering when they come up (food given in hard times), not standing facts said every talk: a
memory fades and is recalled by meaning like any other."""
import hashlib

from . import memory

PREFIX = 'memory_add_'
MAX_PER_TALK = 10  # entries taken from one NPC's file at one talk start


def _importance(text: str):
    try:
        value = float(text)
    except (TypeError, ValueError):
        return None
    return value if 0 <= value <= 1 else None


def entries(npc: dict) -> list[tuple[str, int, float | None, str]]:
    """(key, day, importance or None, text) for each well-formed memory_add_ entry of an NPC file, oldest first."""
    out = []
    for key, raw in (npc or {}).items():
        if not (isinstance(key, str) and key.startswith(PREFIX) and isinstance(raw, str)):
            continue
        parts = raw.split('|')
        day = memory._int(parts[0].split('.')[0].strip()) if parts else -1
        if len(parts) >= 3 and _importance(parts[1].strip()) is not None:
            importance, text = _importance(parts[1].strip()), '|'.join(parts[2:])
        else:
            importance, text = None, '|'.join(parts[1:])
        text = ' '.join(text.split())
        if day >= 0 and text:
            out.append((key, day, importance, text))
    return sorted(out, key=lambda entry: entry[1])[-MAX_PER_TALK:]


def take(store, name: str, ref_id: str, npc: dict) -> int:
    """Adds this NPC's new memory_add_ entries to their memory; returns how many were new. Never raises."""
    added = 0
    for key, day, importance, text in entries(npc):
        mark = hashlib.sha1(text.encode('utf-8')).hexdigest()[:10]
        if memory.add_memory(store, name, ref_id, text, source='seen', day=day + memory.MANTELLA_DAY, importance=importance,
                             key=f"{key} {day} {mark}", kind='experience'):
            added += 1
    return added
