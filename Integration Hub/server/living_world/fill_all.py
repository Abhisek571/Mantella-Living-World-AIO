"""Fill everything on the NPCs page: one request to the player's own model turns a pasted mod page (or notes) into a draft
for every section the page can save: the bio, Background fields, facts, "knows about" lines, a voice model from
Mantella's list and the knowledge levels (awareness). Nothing here saves anything; the page shows the draft and saves the
ticked parts through each section's own save function."""
import json
import re

from . import awareness, preview, ui_overrides

MAX_INPUT_CHARS = 12000  # the same cap as the bio button for a custom NPC: a long Nexus page fits, a pasted wiki dump does not
MAX_REPLY_TOKENS = 3000  # room for a 300-word bio plus every other section as JSON
REPLY_TOKENS_ABOUT = 1200  # what a typical answer costs, for the note shown before sending
BACKGROUND_KEYS = ('race', 'sex', 'role', 'religion', 'values')
SEXES = ('male', 'female')
MIDDLE_LEVEL = 3  # a level the reply left out and no template gives
MAX_LINES = 12  # facts or knows-about lines kept from one reply

FILL_PROMPT = (
    "You prepare a custom NPC or follower for Mantella, a Skyrim AI mod. The user gives you what they have: rough notes, "
    "or a whole mod page pasted from Nexus with install steps, requirements, credits and changelogs mixed in. Use only "
    "what it says about the character and ignore everything about the mod itself. Where it is silent, assume what fits "
    "best and stays lore-accurate to The Elder Scrolls. If a DEFAULT BIO is given, keep every fact in it unless the "
    "user's text changes it on purpose.\n"
    "Answer with one JSON object only, no other text, with these keys:\n"
    '"bio": the complete bio, under about 300 words, third person, plain prose, no headings, no "#", ending with a few '
    "example lines marked [use as inspiration but avoid parroting];\n"
    '"assumed": a short semicolon-separated list of the important things you had to assume (or "nothing");\n'
    '"background": {"race": Skyrim race, "sex": "male" or "female", "role": their job or place in the world in a few '
    'words, "religion": e.g. "follows Mara" or "", "values": what they care about and will not do, one short line};\n'
    '"facts": up to 8 short lines of fixed facts about them that are not already obvious from the bio (e.g. '
    '"Favourite food: sweetrolls");\n'
    '"knows_about": up to 8 short lines of things they know about the world (places, people, secrets);\n'
    '"voice_model": the best match from the VOICE MODELS list, copied exactly, or "";\n'
    '"knowledge": how much they know, from 1 (nothing) to 5 (expert), as ' + awareness.RATE_SCHEMA_TEXT + ".")


def build_request(name: str, default_bio: str, pasted: str, voices) -> tuple[str, str]:
    """(system, text) of the one request. The pasted text is cut at MAX_INPUT_CHARS."""
    parts = [f"NPC: {name}"]
    if (default_bio or '').strip():
        parts.append(f"DEFAULT BIO:\n{default_bio.strip()}")
    parts.append(f"WHAT THE USER HAS (notes or a pasted page):\n{(pasted or '').strip()[:MAX_INPUT_CHARS]}")
    parts.append("VOICE MODELS: " + ', '.join(voices or []))
    return FILL_PROMPT, '\n\n'.join(parts)


def request_tokens(system: str, text: str) -> int:
    """About how many tokens the request is, by the Hub's usual estimate (preview.tokens)."""
    return preview.tokens(system) + preview.tokens(text)


def size_note(tokens: int, cut: bool) -> str:
    note = (f"Fill everything sends about {tokens:,} tokens to your own model (the one Mantella talks with) and gets "
            f"about {REPLY_TOKENS_ABOUT:,} back. Nothing is saved until you press Save ticked.")
    if cut:
        note += f" Only the first {MAX_INPUT_CHARS:,} characters of the bio box are sent."
    return note


# --- reading the reply -------------------------------------------------------------------------------------------------

def _json_text(reply) -> str:
    """The JSON object in a reply: code fences and any words around the outer braces are dropped."""
    text = re.sub(r'```[a-zA-Z]*', '', str(reply or ''))
    start, end = text.find('{'), text.rfind('}')
    return text[start:end + 1] if 0 <= start < end else ''


def parse_reply(reply) -> dict | None:
    """The reply as a dict, or None when no JSON object can be read from it. A trailing comma is forgiven."""
    text = _json_text(reply)
    if not text:
        return None
    for attempt in (text, re.sub(r',\s*([}\]])', r'\1', text)):
        try:
            found = json.loads(attempt)
        except ValueError:
            continue
        return found if isinstance(found, dict) else None
    return None


def _line(value, limit: int = 400) -> str:
    return ' '.join(str(value or '').split())[:limit] if isinstance(value, (str, int, float)) else ''


def _lines(value) -> list[str]:
    """A list of short lines from a list or a multi-line string; empty and repeated lines dropped."""
    items = value.splitlines() if isinstance(value, str) else value if isinstance(value, list) else []
    out = []
    for item in items:
        line = _line(item, 200).lstrip('-* ').strip()
        if line and line not in out:
            out.append(line)
    return out[:MAX_LINES]


def _voice(value, voices) -> str:
    """The suggested voice as it is spelled in Mantella's list; '' when it is not one of them."""
    wanted = _line(value).lower()
    return next((v for v in voices or [] if v.lower() == wanted), '') if wanted else ''


def _level(value) -> int | None:
    try:
        number = int(round(float(value)))
    except (TypeError, ValueError):
        return None
    return min(5, max(1, number))


def _template(value) -> str:
    wanted = _line(value).lower()
    return next((name for name in awareness.TEMPLATES if name.lower() == wanted), '')


def knowledge(value) -> dict | None:
    """{'template', 'areas', 'topics'} with every area and topic from 1 to 5: a level the reply gave, else the
    template's, else the middle. None when the reply has no knowledge part at all."""
    if not isinstance(value, dict):
        return None
    template = _template(value.get('template'))
    base = awareness.TEMPLATES.get(template, {})
    out = {'template': template}
    for group, keys in (('areas', awareness.AREAS), ('topics', awareness.TOPICS)):
        given = value.get(group) if isinstance(value.get(group), dict) else {}
        fallback = base.get(group) or {}
        out[group] = {key: _level(given.get(key)) or _level(fallback.get(key)) or MIDDLE_LEVEL for key in keys}
    return out


def proposal(raw: dict | None, voices=()) -> dict:
    """Every section of the draft, each in the shape the page shows; missing or odd keys give empty sections."""
    raw = raw if isinstance(raw, dict) else {}
    background = raw.get('background') if isinstance(raw.get('background'), dict) else {}
    found = {key: _line(background.get(key), 200) for key in BACKGROUND_KEYS}
    found['sex'] = found['sex'].lower() if found['sex'].lower() in SEXES else ''
    bio = str(raw.get('bio') or '').strip() if isinstance(raw.get('bio'), str) else ''
    assumed = _line(raw.get('assumed')).strip(' .')
    return {'bio': ui_overrides._clean_reply(bio) if bio else '',
            'assumed': '' if assumed.lower() in ('nothing', 'none', 'n/a') else assumed,
            'background': found, 'facts': _lines(raw.get('facts')), 'knows': _lines(raw.get('knows_about')),
            'voice': _voice(raw.get('voice_model'), voices), 'knowledge': knowledge(raw.get('knowledge'))}


def ask_fill(ask, name: str, default_bio: str, pasted: str, voices) -> tuple[dict | None, str]:
    """(draft or None, message). One request; never raises."""
    system, text = build_request(name, default_bio, pasted, voices)
    try:
        reply = ask(system, text)
    except Exception as e:
        return None, f"Could not ask the model: {e}"
    raw = parse_reply(reply)
    if raw is None:
        return None, 'The model did not answer in the expected form. Press Fill everything again.'
    draft = proposal(raw, voices)
    if not any((draft['bio'], any(draft['background'].values()), draft['facts'], draft['knows'], draft['voice'],
                draft['knowledge'])):
        return None, 'The model gave an empty answer. Press Fill everything again.'
    return draft, 'Draft ready below. Untick what you do not want, edit the rest, then press Save ticked.'


# --- knowledge levels as one editable line ------------------------------------------------------------------------------

def levels_text(levels: dict | None) -> str:
    """"village 5, hold 3, ..." for the draft's knowledge box; '' without levels."""
    if not levels:
        return ''
    pairs = [(k, v) for group in ('areas', 'topics') for k, v in (levels.get(group) or {}).items()]
    return ', '.join(f"{key} {value}" for key, value in pairs)


def levels_from_text(text: str, template: str = '') -> dict:
    """The knowledge box back to {'template', 'areas', 'topics'}; a name left out takes the template's level."""
    given = {}
    for part in str(text or '').split(','):
        words = part.split()
        if len(words) >= 2:
            given[' '.join(words[:-1]).lower()] = words[-1]
    return knowledge({'template': template,
                      'areas': {k: given.get(k) for k in awareness.AREAS},
                      'topics': {k: given.get(k) for k in awareness.TOPICS}})
