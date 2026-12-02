"""A log warning when a reply in the middle of a talk threw the prompt cache away, naming what changed (the actions
offered or which system prompt part), so a feature that rewrites the cached part on every reply is caught at once.

Each request's actions and system parts are noted (note_request); after a reply the usage log (Direct AI Connect,
the native cached service only) says how much was read from the cache. A reply in the same talk, within the cache's life, that
read under half of what the reply before it had cached is a rewrite."""
import hashlib
import logging
from collections import deque

CACHE_LIFE_SECONDS = 300  # the service's default cache life: a longer pause expires it, which is no fault
MIN_CACHED_TOKENS = 1024  # below this nothing is cached at all
READ_SHARE = 0.5  # reading less than this share of the earlier cached prefix counts as a rewrite
SNAPSHOTS = 8

_requests: deque = deque(maxlen=SNAPSHOTS)  # [{'time', 'tools': frozenset, 'parts': {name: digest}}], oldest first
_state: dict = {'usage_log': None, 'checked': 0.0}


def use(usage_log) -> None:
    """usage_log() -> Direct AI Connect's token use per reply (Api.usage_log)."""
    _state['usage_log'] = usage_log


def _digest(text: str) -> str:
    return hashlib.sha1(text.encode('utf-8', 'replace')).hexdigest()[:12]


def note_request(parts: dict, tool_names, now: float) -> None:
    """One request's system parts ({name: text}; keys starting with '__' are layout, not text) and action names."""
    _requests.append({'time': now, 'tools': frozenset(str(name) for name in tool_names or ()),
                      'parts': {name: _digest(text) for name, text in (parts or {}).items()
                                if not str(name).startswith('__') and isinstance(text, str)}})


def _number(entry: dict, key: str) -> int:
    value = entry.get(key, 0)
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def is_rewrite(before: dict, after: dict) -> bool:
    """True when `after` is a reply of the same talk as `before`, within the cache's life, that read under half of
    what `before` had in the cache (read or written)."""
    if before.get('npc') != after.get('npc'):
        return False
    gap = (after.get('time') or 0) - (before.get('time') or 0)
    if not 0 <= gap <= CACHE_LIFE_SECONDS:
        return False
    cached_before = _number(before, 'cache_read') + _number(before, 'cache_write')
    return cached_before >= MIN_CACHED_TOKENS and _number(after, 'cache_read') < cached_before * READ_SHARE


def _request_at(when: float) -> dict | None:
    """The newest noted request sent before a reply finished at `when`."""
    found = None
    for request in _requests:
        if request['time'] <= when:
            found = request
    return found


def changes(before: dict | None, after: dict | None) -> str:
    """What differs between two noted requests, in words; '' when nothing noted differs (or one is missing)."""
    if not before or not after:
        return ''
    out = []
    added, removed = sorted(after['tools'] - before['tools']), sorted(before['tools'] - after['tools'])
    if added or removed:
        out.append('actions' + (f" added {', '.join(added)}" if added else '') + (f" removed {', '.join(removed)}" if removed else ''))
    parts_before, parts_after = before['parts'], after['parts']
    changed = [name for name in parts_after if name in parts_before and parts_after[name] != parts_before[name]]
    new = [name for name in parts_after if name not in parts_before]
    gone = [name for name in parts_before if name not in parts_after]
    for label, names in (('system parts changed', changed), ('system parts added', new), ('system parts gone', gone)):
        if names:
            out.append(f"{label}: {', '.join(names)}")
    return '; '.join(out)


def warning(log: list) -> str:
    """The warning for the newest reply of the usage log when it threw the cache away; '' otherwise or when that reply
    was already checked."""
    if len(log) < 2 or not isinstance(log[-1], dict) or not isinstance(log[-2], dict):
        return ''
    before, after = log[-2], log[-1]
    if (after.get('time') or 0) <= _state['checked']:
        return ''
    _state['checked'] = after.get('time') or 0
    if not is_rewrite(before, after):
        return ''
    what = changes(_request_at(before.get('time') or 0), _request_at(after.get('time') or 0))
    cached = _number(before, 'cache_read') + _number(before, 'cache_write')
    return (f"Living World: a reply mid-talk wrote the prompt cache again (read {_number(after, 'cache_read'):,} of "
            f"{cached:,} cached tokens, wrote {_number(after, 'cache_write'):,}). "
            + (f"Changed: {what}." if what else "No action or system part changed: an earlier message changed."))


def check() -> str:
    """Logs the warning for the newest reply, if any; returns it. Never raises."""
    try:
        usage_log = _state['usage_log']
        text = warning(usage_log() if callable(usage_log) else [])
    except Exception:
        return ''
    if text:
        logging.getLogger('Mantella').warning(text)
    return text
