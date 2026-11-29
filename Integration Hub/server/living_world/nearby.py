"""What was just said nearby (voiced lines from the World module's listener plugin, said_nearby.json) and why an
ambient talk started (banter.json, written by World's banter and initiative), as short lines for the newest message; and Mantella's own nearby-people event marked as background."""
import re

MAX_AGE = 120.0   # seconds: older lines are not "just said" any more (nor from the place before a door)
MAX_LINES = 3


def said_nearby(lines: list, now: float) -> str:
    recent = []
    for line in lines or []:
        if not isinstance(line, dict):
            continue
        t, speaker, text = line.get('time'), line.get('speaker'), line.get('text')
        if not isinstance(t, (int, float)) or not isinstance(speaker, str) or not isinstance(text, str):
            continue
        if 0 <= now - t <= MAX_AGE and text.strip():
            recent.append((t, speaker, text.strip()))
    if not recent:
        return ''
    recent.sort()
    said = ' '.join(f'{speaker}: "{text}"' for _, speaker, text in recent[-MAX_LINES:])
    return (f"(Overheard nearby a moment ago, from people not in this talk: {said} React only if it bears on this talk, "
            f"and do not repeat it.)")


# Mantella's own nearby list (stock context.py): "Characters nearby (from nearest to furthest): Diego, Pedro", or with
# vision hints "Characters currently in view: Diego (close), Pedro (far)". Sent as an event in the player's message, it
# read as people the player brought up.
_NEARBY_LIST = re.compile(r"^\s*Characters (?:nearby \(from nearest to furthest\)|currently in view):\s*(.+?)\s*$", re.S)
BACKGROUND = ("Background, not said by anyone: also around, not in this talk: {names}. Bring them up only if someone in "
              "the talk does or they join in.")


def label_nearby_list(events: list) -> list:
    """Mantella's nearby-people event reworded as background that nobody said; every other event as it was."""
    out = []
    for event in events or []:
        found = _NEARBY_LIST.match(event) if isinstance(event, str) else None
        out.append(BACKGROUND.format(names=found.group(1)) if found else event)
    return out


def seed(banter: dict) -> str:
    text = banter.get('seed') if isinstance(banter, dict) else None
    if not isinstance(text, str) or not text.strip() or banter.get('active') != 1:
        return ''
    return f"({text.strip()})"
