"""Who heard a player line in a group talk, read from the hearing marker Direct AI Connect stores on that line, so a
whisper or a line said out of earshot stays out of the memories of the NPCs who did not hear it.

The marker is the contract between Direct AI Connect and the Hub. It is one in-game event on the stored player
message (UserMessage.add_event), written without brackets; Mantella wraps it in its narration marks ((), [] or **)
when the message is shown. A marker is only there when it says something, so a talk where everyone heard has none.
Its clauses, exactly as written (names are character names as in the talk, joined with ", "):

    Whispered to Hulda; the others heard only that something was whispered.
    Said to Hulda; Hulda answers first.
    Heard by: Hulda, Saadia. Mikael did not hear this.

in that order, joined by one space. "Heard by: ..." is left out when nobody heard ("Mikael, Saadia did not hear
this."); after a whisper only "Hulda did not hear this." can follow (the one whispered to was out of whisper range).
A whisper's words are never in the marker (the player's text is the whispered words). This reader finds each clause
wherever it stands.

Redaction happens per NPC before Mantella groups the NPCs who share a thread: an NPC who did not hear a line gets a
copy of the thread where that line's words are replaced, so NPCs who heard different things are summarized apart and
each keeps only what they heard."""
import copy
import re

HEARD_BY = re.compile(r"Heard by:\s*(?P<heard>[^.]*)\.", re.I)
NOT_HEARD = re.compile(r"(?P<missed>[^.;]*?)\s*did not hear this\.", re.I)  # the names since the clause before
WHISPERED_TO = re.compile(r"Whispered to\s+(?P<name>[^;.]+?)\s*;", re.I)
SAID_TO = re.compile(r"Said to\s+(?P<name>[^;.]+?)\s*;", re.I)
_EDGE_MARKS = '()[]* \t\r\n'

WHISPER_TEXT = "(whispers something to {name})"  # what NPCs who were not whispered to remember of the line
NOT_HEARD_TEXT = "(says something out of earshot)"  # what NPCs out of earshot remember of the line


def _names(text: str) -> list[str]:
    """The names of a marker's list, in order ("Hulda, Saadia" -> ['Hulda', 'Saadia']); [] for none."""
    return [name.strip(_EDGE_MARKS) for name in (text or '').split(',') if name.strip(_EDGE_MARKS)]


def parse(text: str) -> dict | None:
    """The hearing marker in one text (an event or a whole message): {'heard': [names] | None, 'missed': [names],
    'whisper_to': name | '', 'said_to': name | ''}; None when the text has no marker."""
    text = str(text or '')
    heard = HEARD_BY.search(text)
    missed = NOT_HEARD.search(text)
    whisper = WHISPERED_TO.search(text)
    said = SAID_TO.search(text)
    if not (heard or missed or whisper or said):
        return None
    return {'heard': _names(heard.group('heard')) if heard else None,
            'missed': _names(missed.group('missed')) if missed else [],
            'whisper_to': whisper.group('name').strip(_EDGE_MARKS) if whisper else '',
            'said_to': said.group('name').strip(_EDGE_MARKS) if said else ''}


def _events(message) -> list[str]:
    """The in-game events of a Mantella user message ([] for other messages)."""
    events = getattr(message, '_UserMessage__ingame_events', None)
    return [str(event) for event in events] if isinstance(events, (list, tuple)) else []


def marker_of(message) -> dict | None:
    """The hearing marker stored on a player message (read from its events only, never from the player's own words,
    which could hold the same phrases); None without one."""
    for event in _events(message):
        found = parse(event)
        if found:
            return found
    return None


def _same(name: str, other: str) -> bool:
    return ' '.join(str(name).split()).lower() == ' '.join(str(other).split()).lower()


def hidden_from(marker: dict | None, name: str) -> str:
    """What `name` remembers in place of the player's words of a marked line: '' when they heard it (no marker, they
    were whispered to or listed as hearing it), else the replacement text."""
    if not marker:
        return ''
    missed = any(_same(name, someone) for someone in marker.get('missed') or [])
    whisper_to = marker.get('whisper_to')
    if whisper_to:  # only the one whispered to has the words, and only when they were in whisper range
        return '' if _same(name, whisper_to) and not missed else WHISPER_TEXT.format(name=whisper_to)
    if missed:
        return NOT_HEARD_TEXT
    heard = marker.get('heard')
    if heard is not None and heard and not any(_same(name, someone) for someone in heard):
        return NOT_HEARD_TEXT  # a named list of hearers that leaves this NPC out
    return ''


def redacted(message, name: str):
    """The message as `name` heard it: the same object when they heard it, else a copy with the player's words
    replaced (its events, the marker among them, are kept)."""
    replacement = hidden_from(marker_of(message), name)
    if not replacement:
        return message
    try:
        changed = copy.copy(message)
        changed.text = replacement
        return changed
    except Exception:
        return message  # an odd message type: kept as it is rather than lost


class HeardThread:
    """A Mantella message thread as one NPC heard it: get_talk_only gives each marked line as that NPC heard it; all
    else is the real thread's."""

    def __init__(self, thread, name: str):
        self._thread = thread
        self._name = name

    def get_talk_only(self, *args, **kwargs):
        return [redacted(message, self._name) for message in self._thread.get_talk_only(*args, **kwargs)]

    def __len__(self):
        return len(self._thread)

    def __getattr__(self, attr):
        return getattr(self._thread, attr)


def has_markers(thread) -> bool:
    """True when any line of the thread carries a hearing marker. Never raises."""
    try:
        return any(marker_of(message) for message in thread.get_talk_only(include_system_generated_messages=True))
    except Exception:
        return False


def as_heard(threads: dict) -> dict:
    """{name: summary parameters} with each NPC's thread as they heard it, for the NPCs a marker left out of a line;
    the same parameters (no copy) for a talk without markers. Never raises: a failure keeps the threads as they were."""
    result = {}
    for name, params in threads.items():
        try:
            if not has_markers(params.messages):
                result[name] = params
                continue
            heard = copy.copy(params)
            heard.messages = HeardThread(params.messages, name)
            result[name] = heard
        except Exception:
            result[name] = params
    return result
