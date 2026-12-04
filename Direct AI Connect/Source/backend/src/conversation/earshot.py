# Part of Mantella - Direct AI Connect (not in stock Mantella). Distributed under AGPL-3.0-or-later; see
# SOURCE-AND-LICENSES.txt.
"""Group talks: who hears the player's line, whom it is said to, and whispers.

The game sends raw facts per NPC in the talk (MantellaConversation.UpdateHearing, in the NPC's custom values):
lw_same_space (same interior cell, or same worldspace outside), lw_distance_m, lw_los (line of sight either way),
lw_asleep (asleep, unconscious or dead). An NPC without these facts (an older script) counts as hearing.

The result goes on the player's stored message as one in-game event, only when it says something (everyone heard
and nobody was named or whispered to: no event, no tokens). Its parts, in this order, joined by one space, are the
format other code reads back (Mantella Living World keeps a whisper out of the others' memories with it):
    Whispered to <Name>; the others heard only that something was whispered.
    Said to <Name>; <Name> answers first.
    Heard by: <Name>, <Name>. <Name>, <Name> did not hear this.
The game wraps each event in the narration marks, by default "(" and ")". A whisper never repeats the words.
"""
import re

FACT_SAME_SPACE = 'lw_same_space'
FACT_DISTANCE = 'lw_distance_m'
FACT_LOS = 'lw_los'
FACT_ASLEEP = 'lw_asleep'

NORMAL_RANGE_M = 12.0   # normal speech
WHISPER_RANGE_M = 2.0   # a whisper
WALL_RANGE_M = 3.0      # no line of sight: heard through a wall or door only this close

WHISPER_PREFIX = 'Whispered to '
SAID_TO_PREFIX = 'Said to '
HEARD_BY_PREFIX = 'Heard by: '
NOT_HEARD_SUFFIX = ' did not hear this.'

_WHISPER_LINE = re.compile(r"^\W*(?:i\s+)?whispers?\s+(?:to\s+)?(?P<rest>.+)$", re.IGNORECASE | re.DOTALL)


def hears(facts: dict | None, whisper: bool = False) -> bool:
    """Whether an NPC with these hearing facts hears the player: awake, same space, within the range (whisper or
    normal), and with line of sight or close enough to hear through a wall."""
    if not facts or FACT_SAME_SPACE not in facts:
        return True
    if facts.get(FACT_ASLEEP) or not facts.get(FACT_SAME_SPACE):
        return False
    try:
        distance = float(facts.get(FACT_DISTANCE, 0.0))
    except (TypeError, ValueError):
        return True
    reach = WHISPER_RANGE_M if whisper else NORMAL_RANGE_M
    if distance > reach:
        return False
    return bool(facts.get(FACT_LOS, True)) or distance <= min(WALL_RANGE_M, reach)


def _name_forms(name: str) -> list[str]:
    """The ways a line can name an NPC, longest first: the full name, then each word of it longer than two letters."""
    words = [w for w in re.findall(r"[\w'-]+", name) if len(w) > 2 and w.lower() != 'the']
    return sorted({name.strip(), *words}, key=len, reverse=True)


def parse_whisper(text: str, names: list[str]) -> tuple[str, str] | None:
    """'I whisper to Hulda, meet me at night' / 'whisper Hulda: ...' -> ('Hulda', 'meet me at night'); the name may be
    a first name alone. None when the line is not a whisper to one of names or has no words after the name."""
    match = _WHISPER_LINE.match((text or '').strip())
    if not match:
        return None
    rest = match.group('rest')
    for name in names:
        for form in _name_forms(name):
            named = re.match(rf"{re.escape(form)}\b[\s,:;.!-]*(?P<words>.*)$", rest, re.IGNORECASE | re.DOTALL)
            if named and named.group('words').strip(' *'):
                return name, named.group('words').strip(' *')
    return None


def hearing(npc_facts: dict[str, dict | None], addressee: str | None, whisper: bool) -> dict:
    """{'addressee', 'whisper', 'heard_by', 'not_heard'} for the NPCs of npc_facts ({name: facts}), in their order.
    A whisper reaches only the addressee (if close enough); the others did not hear the words."""
    if whisper and addressee:
        heard_by = [addressee] if hears(npc_facts.get(addressee), whisper=True) else []
    else:
        heard_by = [name for name, facts in npc_facts.items() if hears(facts)]
    not_heard = [name for name in npc_facts if name not in heard_by]
    return {'addressee': addressee, 'whisper': bool(whisper and addressee), 'heard_by': heard_by, 'not_heard': not_heard}


def told_words(words: str, result: dict | None) -> str:
    """The player's words as they go to the model: a whisper nobody heard (the one whispered to was too far away) only as
    what could be seen, because a model that has the words lets somebody repeat them."""
    if result and result.get('whisper') and not result.get('heard_by'):
        return f"(whispers something to {result.get('addressee')})"
    return words


def whisper_reminder(names: list[str]) -> str:
    """The in-game event for a whisper to these NPCs who heard it and each player line after it ('' for none): all NPCs of a
    group answer from one prompt that holds the words. It has none of the marker's phrases."""
    if not names:
        return ''
    knows = names[0] if len(names) == 1 else 'the one it was whispered to'
    return (f"What was whispered to {' and to '.join(names)} is known only to {knows}. The others never repeat it, "
            f"hint at it or act on it, unless it was said aloud since.")


def marker(result: dict) -> str:
    """The in-game event text for a hearing() result; '' when everyone heard and nobody was named."""
    parts = []
    addressee = result.get('addressee')
    if result.get('whisper'):
        parts.append(f"{WHISPER_PREFIX}{addressee}; the others heard only that something was whispered.")
    elif addressee and addressee in result.get('heard_by', []):
        parts.append(f"{SAID_TO_PREFIX}{addressee}; {addressee} answers first.")
    not_heard = result.get('not_heard', [])
    if result.get('whisper'):
        if addressee in not_heard:
            parts.append(f"{addressee}{NOT_HEARD_SUFFIX}")
    elif not_heard:
        heard = result.get('heard_by', [])
        heard_text = f"{HEARD_BY_PREFIX}{', '.join(heard)}. " if heard else ''
        parts.append(f"{heard_text}{', '.join(not_heard)}{NOT_HEARD_SUFFIX}")
    return ' '.join(parts)
