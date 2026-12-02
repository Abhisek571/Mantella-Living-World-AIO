"""The "with the player" part of an NPC's character sheet, read from what the Hub already keeps: the game's partner and
standing (else what the user pinned, else what a talk said), intimacy-flagged memories, open debts between the NPC and the player, the newest
rescue in a fight, how they met and the worst wrong done to them. Nothing here is stored; each line is worked out
when asked for."""
import re

from . import annoyances, battle, characters, memory

MAX_LINES = 8  # every slot fits (two debts included), so how they met is never cut
MAX_DEBTS = 2  # newest open debts shown
VALUE_CHARS = 150  # every value shown here is cut to this
MEMORY_CHARS = 100  # ...and a debt, or how they met or the wrong when taken from a memory, to this
MEMORY_SLOTS = ('intimate', 'debt', 'life_debt', 'met', 'wrong')  # slots that name the player from what is remembered
LIFE_GENERIC = "one of them saved the other's life in a fight"
CLOSE_CALL = r"(?:went down|nearly died)"


def clipped(value: str, limit: int = VALUE_CHARS) -> str:
    """value cut to limit (memory.clip, which may add "..." past its limit, so cut again when it does)."""
    value = memory.clip(value, limit)
    return memory.clip(value, limit - len('...')) if len(value) > limit else value


def _part(label: str, value: str, limit: int = VALUE_CHARS) -> list[tuple]:
    """One (label, value, limit) part, not cut yet, or none for an empty value: a name is masked before the cut, so
    a cut can never leave half a name the mask would miss."""
    value = str(value or '').strip()
    return [(label, value, limit)] if value else []


def masked_value(label: str, value: str, mask) -> str:
    """value masked as it reads after its label, so a name at the start is not taken for a sentence start (the mask
    capitalises those): "Inga saved their life" -> "the hooded stranger saved their life"."""
    head = f"{label}: "
    masked = mask(head + value)
    return masked[len(head):] if masked.startswith(head) else mask(value)


def _lines_of(parts: list[tuple], mask=None) -> list[str]:
    """Parts as "- Label: value" lines: masked first (mask: text -> text), then cut to their limit."""
    lines = []
    for label, value, limit in parts:
        value = clipped(masked_value(label, value, mask) if mask else value, limit)
        lines += [f"- {label}: {value}"] if value else []
    return lines


def _shown(memory_dict: dict) -> list[dict]:
    """The memories still shown (a hidden one is left out of every line)."""
    recent = (memory_dict or {}).get('recent')
    return [e for e in recent if isinstance(e, dict) and not e.get('hidden')] if isinstance(recent, list) else []


def _flagged(memory_dict: dict, *flags: str) -> list[dict]:
    return [e for e in _shown(memory_dict) if any(f in (e.get('flags') or []) for f in flags)]


def _talk(entry: dict | None, key: str) -> str:
    talk = (entry or {}).get('talk')
    return str(talk.get(key) or '').strip() if isinstance(talk, dict) else ''


def _times(entry: dict) -> int:
    """How many times one intimacy memory stands for: its merged days (cap_flagged) or itself, plus thinned ones."""
    days = entry.get('merged_days')
    own = len(days) if isinstance(days, list) and days else 1
    thinned = entry.get('intimacy_merged')
    return own + (thinned if isinstance(thinned, int) and thinned > 0 else 0)


def _names(text: str, name: str) -> bool:
    return bool(name) and re.search(rf"\b{re.escape(name)}\b", text, re.I) is not None


def _names_player(text: str, player: str) -> bool:
    """text names the player: by name, or as the hooded stranger or the stranger (memory.MASK_WORDS)."""
    return any(_names(text, word) for word in (player, *memory.MASK_WORDS.values()))


def _player_words(player: str) -> str:
    """A pattern for the player as a fight memory names them: their name, or the hooded stranger (battle.HOODED_NAME)."""
    names = [re.escape(n) for n in (player, battle.HOODED_NAME) if n]
    return '(?:' + '|'.join(names) + ')'


def _who_saved(text: str, player: str) -> str:
    """From a fight memory's own words (battle.memory_line, told from the NPC's side): 'player' when "<player> saved
    you", 'npc' when "<player> went down / nearly died ...; you saved them", '' when the text does not say."""
    if not player:
        return ''
    who = _player_words(player)
    if re.search(rf"\b{who} saved you\b", text, re.I):
        return 'player'
    other_call = rf"(?:(?!\b{CLOSE_CALL}\b)[^.])*?"  # no other fighter's close call in between
    if re.search(rf"\b{who} {CLOSE_CALL}\b{other_call}\byou saved them\b", text, re.I):
        return 'npc'
    return ''


def _pinned(entry: dict | None, key: str) -> str:
    pinned = (entry or {}).get('pinned')
    return str(pinned.get(key) or '').strip() if isinstance(pinned, dict) else ''


def partner_parts(memory_dict, npc, entry, player) -> list[tuple]:
    """The game's partner wins; a pinned one shows only when the game has none, then what a talk said."""
    return _part('Partner', characters.live_partner(npc, player) or _pinned(entry, 'partner') or _talk(entry, 'partner'))


def standing_parts(memory_dict, npc, entry, player) -> list[tuple]:
    """The game's standing wins; a pinned one shows only when the game has none, then what a talk said."""
    return _part('Standing', characters.live_standing(npc) or _pinned(entry, 'standing') or _talk(entry, 'standing'))


def intimate_parts(memory_dict, npc, entry, player) -> list[tuple]:
    count = sum(_times(e) for e in _flagged(memory_dict, 'intimacy'))
    if count <= 0:
        return []
    return _part('Intimacy', f"intimate with {player or 'the player'} ({count} time{'s' if count != 1 else ''})")


def debt_parts(memory_dict, npc, entry, player) -> list[tuple]:
    """Open debts ("<who> owes <whom> ...") naming both this NPC and the player (by name, or as the stranger they were
    to an NPC who never learned the name: effects.py masks a deal for them), newest last."""
    name = str((npc or {}).get('name') or '').strip()
    if not name or not player:
        return []
    texts = memory.open_promises(memory_dict or {})
    debts = [t for t in texts if re.search(r"\bowes\b", t, re.I) and _names(t, name) and _names_player(t, player)]
    return [part for t in debts[-MAX_DEBTS:] for part in _part('Debt', t, MEMORY_CHARS)]


LIFE_WORDS = {'player': "{player} saved their life", 'npc': "saved {player}'s life", '': LIFE_GENERIC}


def life_debt_parts(memory_dict, npc, entry, player) -> list[tuple]:
    """The newest rescue (a fight where the player saved them or they saved the player): who saved whom as the
    memory's own text tells it, else the generic words. A close death (death_close) is grief, not a life debt."""
    found = _flagged(memory_dict, 'rescue')
    if not found:
        return []
    side = _who_saved(memory.entry_text(found[-1]), player)
    return _part('Life debt', LIFE_WORDS[side].format(player=player))


def _typed_or_remembered(label: str, typed: str, remembered: dict | None) -> list[tuple]:
    """A typed value (cut to VALUE_CHARS), else the memory's text (cut to MEMORY_CHARS)."""
    if typed:
        return _part(label, typed)
    return _part(label, memory.entry_text(remembered) if remembered else '', MEMORY_CHARS)


def met_parts(memory_dict, npc, entry, player) -> list[tuple]:
    firsts = _flagged(memory_dict, 'first_meeting')
    return _typed_or_remembered('Met', str((entry or {}).get('met') or '').strip(), firsts[0] if firsts else None)


def wrong_parts(memory_dict, npc, entry, player) -> list[tuple]:
    harms = _flagged(memory_dict, 'harmed')
    return _typed_or_remembered('Wrong', str((entry or {}).get('wrong') or '').strip(), harms[-1] if harms else None)


def modules_only(memory_dict, npc, entry, player) -> list[tuple]:
    """Nothing kept here: the slot holds only the modules' lines (help in fights, what the two went through together)."""
    return []


# Slots the player can stop on the Annoyances page (annoyances.py hub keys): the slot's own and its modules' lines.
SLOT_SWITCHES = {'intimate': 'intimacy_lines', 'debt': 'debt_lines', 'wrong': 'grudges'}
SLOT_GROUPS = {'intimate': 'reminders', 'debt': 'money', 'wrong': 'grudges'}  # the Annoyances group of each switch


def slot_allowed(slot: str) -> bool:
    """False when the slot's Annoyances switch is off; a slot with no switch is always allowed."""
    switch = SLOT_SWITCHES.get(slot)
    return switch is None or annoyances.allowed(switch)


def not_sent_note(slot: str) -> str:
    """For the Characters page: "not sent: <group> is off" when the slot's switch stops it, else ""."""
    if slot_allowed(slot):
        return ''
    labels = {name: label for name, label, *_ in annoyances.GROUPS}
    return f"not sent: {labels.get(SLOT_GROUPS.get(slot, ''), 'its Annoyances switch')} is off"


SLOTS = {'partner': partner_parts, 'standing': standing_parts, 'intimate': intimate_parts, 'debt': debt_parts,
         'life_debt': life_debt_parts, 'care': modules_only, 'together': modules_only, 'met': met_parts,
         'wrong': wrong_parts}  # in the order shown


MAX_KNOWS = 1  # newest proof shown per line (a heavy sheet stays near 260 tokens)
KNOWS_LABELS = (('proof', 'Knows'), ('shown', 'Was shown'))  # memory tag (effects.py) -> label


def _proof_text(entry: dict) -> str:
    """What was proven, without the memory's "<player> showed you ...: " opening."""
    text = memory.entry_text(entry)
    return text.split(': ', 1)[1] if ': ' in text else text


def knows_parts(memory_dict: dict | None) -> list[tuple]:
    """What the NPC was shown proof of in a custom event ("proof:"), still shown: proven facts as Knows, facts the game
    owns as Was shown (the game's value stays in its own row). Newest MAX_KNOWS each, in one part per label."""
    parts = []
    for tag, label in KNOWS_LABELS:
        found = [e for e in _shown(memory_dict) if tag in (e.get('tags') or [])]
        texts = [clipped(_proof_text(e), MEMORY_CHARS) for e in found[-MAX_KNOWS:]]
        parts += _part(label, '; '.join(texts), MAX_KNOWS * (MEMORY_CHARS + 2))
    return parts


def knows_lines(memory_dict: dict | None) -> list[str]:
    """knows_parts as "- Label: value" lines."""
    return _lines_of(knows_parts(memory_dict))


def mask_for(player: str, known_as: str | None):
    """The mask for an NPC who never learned the player's name (memory.mask_player with known_as), or None."""
    if not known_as or known_as == player:
        return None
    return lambda text: memory.mask_player(text, player, known_as)


def slot_parts(memory_dict: dict | None, npc: dict | None, entry: dict | None, player: str) -> dict:
    """{slot: [(label, value, limit), ...]} for every SLOTS slot, in order, nothing cut or masked yet (the Characters
    page shows these as rows)."""
    return {slot: build(memory_dict or {}, npc or {}, entry or {}, player or '') for slot, build in SLOTS.items()}


def _own_lines(slot: str, parts: list[tuple], given: dict, mask) -> list[str]:
    """One slot's own lines: given ones in place of its parts; mask (None: none) only for the remembered slots."""
    slot_mask = mask if slot in MEMORY_SLOTS else None
    if slot in given:
        return [slot_mask(line) for line in given[slot]] if slot_mask else list(given[slot])
    return _lines_of(parts, slot_mask)


def player_lines(memory_dict: dict | None, npc: dict | None, entry: dict | None, player: str,
                 given: dict | None = None, known_as: str | None = None, module: dict | None = None) -> list[str]:
    """The NPC's ties to the player as "- Label: value" lines, in SLOTS order. given: {slot: lines} already worked out
    elsewhere (the facts history's partner links and standing), used in place of that slot's own. known_as: how the NPC
    knows the player when they never learned the name (the hooded stranger, the stranger): the remembered slots
    (MEMORY_SLOTS) say that instead of the name, masked before each value is cut; partner and standing keep it.
    module: {slot: [(line, replaces), ...]} the modules' lines as sent (characters.module_facts: already masked and
    cut), after the slot's own line; one that replaces (a rescue or the times together the game counted) takes the
    remembered line's place. At most MAX_LINES of the slots' own lines (the modules' lines have their own caps). A slot
    whose Annoyances switch is off (SLOT_SWITCHES) is left out whole."""
    given, module = given or {}, module or {}
    player = player or ''
    mask = mask_for(player, known_as)
    lines, own = [], 0
    for slot, parts in slot_parts(memory_dict, npc, entry, player).items():
        if not slot_allowed(slot):
            continue
        extra = module.get(slot, [])
        if not any(replaces for _, replaces in extra):
            kept = _own_lines(slot, parts, given, mask)[:max(0, MAX_LINES - own)]
            own += len(kept)
            lines += kept
        lines += [line for line, _ in extra]
    return lines
