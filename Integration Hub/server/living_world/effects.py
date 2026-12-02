"""What a custom event changes in the save, beyond the line the NPCs read (events.py reads the prefixes; they stack with
silent: and react: in any order):

    unseen: / unseen <minutes>:  a cover for that many game minutes (default 60, at most 180) in the place of the talk,
                                 over once the player is somewhere else. The place is the location the game names; with
                                 none (outdoors) the town, then the hold, so outdoors a cover spans the hold for its time.
                                 World log events there meanwhile are private (no news rings), and OStim Expansion names
                                 no onlookers (cover.json in the game channel). It never adds a witness and never undoes
                                 a bounty or a witness the game itself recorded.
    proof:                       everyone in the talk was shown proof: a proven memory each, a Knows line on their sheet
                                 and a private world log record. A proof that would set a slot the game owns on a sheet
                                 (marriage or partner, home, follower, faction membership of the player or someone in the
                                 talk, or one of them being alive or dead) is kept as something they were shown; the
                                 game's value stays on the sheet. Proof of a debt ("<who> owes <whom> ...") also gives
                                 each listener that debt.
    deal:                        "<who> owes <whom> <n> gold for <what> [in N days]" ("I owe ...", "... owes me ..." too)
                                 is a debt in the debtor's memory (the creditor's when the debtor is the player), as one
                                 the summary found would be. Looser wording is left to the summary's own debt finding.

The player's word is law: nothing is checked but child safety (no intimate, marriage or romance fact about a child is
stored). What each effect did is kept on the event's journal row (effect_state, also what was placed before a failure),
so an edit or a take-back reverts it and a restore brings it back. Each apply is one run (row['runs']): what a later run
places never mixes with what an earlier, reverted one placed. The public functions never raise."""
import hashlib
import logging
import os
import re

from . import lw_state, memory, worldlog

logger = logging.getLogger('Mantella')

COVER_FILE = 'cover.json'  # in the game channel: {string: {id, location, town, hold}, int: {hold_form}, float: {from, until}}
DEFAULT_MINUTES = 60
MAX_MINUTES = 180
MINUTE = 1 / 1440  # of a game day
PROOF_IMPORTANCE = 0.6
HIDDEN_BY = 'custom event'
KNOWS_TAG = 'proof'  # a proven memory (sheet: Knows)
SHOWN_TAG = 'shown'  # proof of a fact the game owns (sheet: Was shown)
SHOWN = 'shown'  # effects['proof'] for such a proof
PROVEN_TEXT = "{player} showed you clear proof, so you know it is true: {text}"
SHOWN_TEXT = "{player} showed you proof of this: {text}"
# The hold locations of Skyrim.esm (the game's OStim Expansion side checks a hold cover with them, as MLW_Channel does)
HOLD_FORMS = {'Whiterun': 0x016772, 'Haafingar': 0x016770, 'Eastmarch': 0x01676A, 'Rift': 0x01676C, 'Reach': 0x016769,
              'Pale': 0x01676D, 'Falkreath': 0x01676F, 'Hjaalmarch': 0x01676E, 'Winterhold': 0x01676B}
# Words that set a sheet slot the game owns: partner, home, follower, faction membership
SLOT_WORDS = re.compile(r"\b(marr(?:y|ies|ied|iage)|wed(?:s|ded|ding)?|engaged|betrothed|spouse|wife|husband|divorc\w*|"
                        r"partner|lover|dating|lives? (?:in|at|with)|moved? in|home is|house is|follows?|follower|"
                        r"travels? with|member of|joined the|belongs to the)\b", re.I)
FIRST_PERSON = re.compile(r"\b(i|me|my|we|us|our)\b", re.I)
LIFE_WORDS = r"\s+(?:is dead|is not dead|died|was killed|is alive|still lives)\b"  # after the name of a sheet owner
NOTES = {'unseen': "(Nobody else around noticed it: only the people in this conversation know.)",
         'proof': "(Everyone here was shown clear proof of it and knows it is true.)",
         'deal': "(Both sides agreed to it: the debt stands until it is paid.)"}
SHOWN_NOTE = "(Everyone here was shown proof of it.)"
SELF_WORDS = {'i', 'me', 'myself'}
DEAL = re.compile(r"^(?P<who>.+?)\s+owes?\s+(?P<whom>.+?)\s+(?P<amount>\d[\d,]*)\s*(?:gold|septims?|coins?)\s+for\s+"
                  r"(?P<what>.+?)(?:,?\s+(?:in|within)\s+(?P<days>\d{1,3})\s+days?)?\s*[.!]?$", re.I)
PREFIX_ORDER = ('unseen', 'proof', 'deal')


# --- reading what was typed -------------------------------------------------------------------------------------------

def minutes(value) -> int:
    """The cover's game minutes: DEFAULT_MINUTES when not given, 1 to MAX_MINUTES."""
    try:
        number = int(value)
    except (TypeError, ValueError):
        return DEFAULT_MINUTES
    return max(1, min(MAX_MINUTES, number))


def _named(name: str, text: str) -> bool:
    return bool(name) and re.search(r'\b' + re.escape(name) + r'\b', text, re.I) is not None


def game_owned(text: str, player: str = '', names=()) -> bool:
    """A proof that would set a sheet slot the game owns: partner, home, follower or faction words about the player or
    someone in the talk (names), or one of them being alive or dead. "Nazeem killed the courier" is not one."""
    text = str(text or '')
    owners = [n for n in list(names) + [player] if n]
    about = bool(FIRST_PERSON.search(text)) or any(_named(n, text) for n in owners)
    if about and SLOT_WORDS.search(text):
        return True
    return any(re.search(r'\b' + re.escape(n) + LIFE_WORDS, text, re.I) for n in owners) or bool(
        re.search(r'\bI' + LIFE_WORDS, text))


def classify(found: dict, text: str, player: str, names) -> dict:
    """The effects as typed, with proof marked SHOWN when it would set a game-owned slot (game_owned)."""
    if found.get('proof') and game_owned(text, player, names):
        return dict(found, proof=SHOWN)
    return found


def notes(effects: dict | None, text: str = '') -> str:
    """What the model reads after the event for its effects ('' for none)."""
    lines = [SHOWN_NOTE if name == 'proof' and value == SHOWN else NOTES.get(name, '')
             for name, value in (effects or {}).items()]
    return ' '.join(line for line in lines if line)


def strip_notes(text: str) -> str:
    """text without any effect notes at its end (an event the model already read once)."""
    every = list(NOTES.values()) + [SHOWN_NOTE]
    changed = True
    while changed:
        changed = False
        for note in every:
            if text.endswith(note):
                text, changed = text[:-len(note)].rstrip(), True
    return text


def prefixes(effects: dict | None) -> str:
    """The effects as the prefixes that make them ("unseen 30: proof: "), for the edit box."""
    words = {'unseen': lambda v: f"unseen {minutes(v)}: ", 'proof': lambda v: 'proof: ', 'deal': lambda v: 'deal: '}
    return ''.join(words[name]((effects or {})[name]) for name in PREFIX_ORDER if name in (effects or {}))


def _party(words: str, player: str) -> str:
    """A side of a deal as a name: "I" / "me" / the player's name -> the player's name."""
    words = ' '.join(words.split()).strip(' ,')
    if words.lower() in SELF_WORDS or (player and words.lower() == player.lower()):
        return player or 'the player'
    return words


def parse_deal(text: str, player: str) -> dict | None:
    """{debtor, creditor, amount, what, days, text} for "<who> owes <whom> <n> gold for <what> [in N days]", text in the
    shape the summary writes debts; None for looser wording."""
    found = DEAL.match(' '.join(str(text or '').split()))
    if found is None:
        return None
    debtor, creditor = _party(found['who'], player), _party(found['whom'], player)
    amount = int(found['amount'].replace(',', ''))
    what = found['what'].strip()
    if not debtor or not creditor or debtor.lower() == creditor.lower() or amount <= 0 or not what:
        return None
    days = int(found['days']) if found['days'] else None
    return {'debtor': debtor, 'creditor': creditor, 'amount': amount, 'what': what, 'days': days,
            'text': f"{debtor} owes {creditor} {amount} gold for {what}"}


# --- applying, reverting and restoring --------------------------------------------------------------------------------

def _digest(text: str) -> str:
    return hashlib.sha1(str(text).encode('utf-8')).hexdigest()[:8]


def _run_tag(row: dict) -> str:
    """This apply's own suffix for keys and ids, so a later run never collides with a reverted one."""
    return f"{_digest(row.get('text', ''))}-{int(row.get('runs') or 0)}"


def _present(row: dict) -> list[dict]:
    """The NPCs of the event's talk as world log persons (minor when the game marked them a child)."""
    minors = {str(n).lower() for n in row.get('minors') or []}
    return [worldlog.person(n.get('name'), '', n.get('ref_id'), minor=str(n.get('name')).lower() in minors)
            for n in row.get('npcs') or [] if isinstance(n, dict) and n.get('name')]


def _names_child(store, row: dict) -> bool:
    if worldlog.text_names_child(store, row.get('text', ''), _present(row)):
        logger.log(23, "Living World: a custom event naming a child in an intimate, marriage or romance sense changes nothing")
        return True
    return False


# unseen: the cover

def _cover_place(state: dict) -> tuple[str, str]:
    """(kind, name) the cover is keyed to: the location the game names, else the town, else the hold; ('', '') for
    none (no cover can be placed)."""
    for kind in ('location', 'town', 'hold'):
        name = str(state.get(kind) or '').strip()
        if name:
            return kind, name
    return '', ''


def _write_cover(event_id: str, state: dict) -> None:
    hold_form = HOLD_FORMS.get(worldlog.norm_hold(state.get('hold')), 0) if not state.get('location') else 0
    lw_state.write_json(COVER_FILE, {'string': {'id': event_id, 'location': state['location'], 'town': state['town'],
                                                'hold': state['hold']},
                                     'int': {'hold_form': hold_form},
                                     'float': {'from': state['from'], 'until': state['until']}})


def _channel_cover() -> dict:
    """The cover the game reads now: {id, location, town, hold, from, until}; {} when there is none."""
    data = lw_state._read(COVER_FILE, retry=False)
    strings, floats = data.get('string') or {}, data.get('float') or {}
    if not isinstance(strings, dict) or not isinstance(floats, dict) or not strings.get('id'):
        return {}
    return {'id': str(strings.get('id')), 'location': str(strings.get('location') or ''), 'town': str(strings.get('town') or ''),
            'hold': str(strings.get('hold') or ''), 'from': worldlog._float(floats.get('from')),
            'until': worldlog._float(floats.get('until'))}


def _remove_cover(event_id: str) -> None:
    if _channel_cover().get('id') != event_id:
        return  # a newer cover is in the file: that one stays
    try:
        os.remove(os.path.join(lw_state.DATA_DIR, COVER_FILE))
    except OSError:
        pass


def _same_place(cover: dict, place: dict) -> bool:
    """In the cover's place (_cover_place): the same location; a town or hold cover holds everything in it."""
    place = place if isinstance(place, dict) else {}
    kind, name = _cover_place(cover)
    if kind == 'hold':
        return bool(name) and worldlog.norm_hold(name) == (worldlog.norm_hold(place.get('hold')) or
                                                           worldlog.hold_of_place(place.get('location')))
    return bool(kind) and worldlog.norm(name) == worldlog.norm(place.get(kind))


def _cover_end(event_id: str, state: dict, channel: dict | None = None) -> float:
    """Its end in game days: earlier when the game or a talk somewhere else saw the player leave (the channel file,
    read once by the caller when it checks many events)."""
    channel = _channel_cover() if channel is None else channel
    end = worldlog._float(state.get('until'))
    if channel.get('id') == event_id and 0 <= channel['until'] < end:
        end = channel['until']
    return end


def _covers(event_id: str, state: dict, place, day, channel: dict | None = None) -> bool:
    day = worldlog._float(day)
    return day >= 0 and _same_place(state, place) and state['from'] - MINUTE <= day <= _cover_end(event_id, state, channel)


def _mark_covered(store, event_id: str, state: dict, on: bool) -> None:
    """World log events in the cover's place and time are private (on) or no longer (off)."""
    channel = _channel_cover()

    def apply(log):
        changed = False
        for e in log['events']:
            if not on and e.get('covered') == event_id:
                e.pop('covered')
                changed = True
            elif on and not e.get('covered') and _covers(event_id, state, e.get('place'), e.get('day'), channel):
                e['covered'] = event_id
                changed = True
        return changed
    worldlog.change_log(store, apply)


def apply_cover(store, row: dict, state: dict) -> bool:
    start = worldlog._float(row.get('game_time'))
    place = row.get('place') if isinstance(row.get('place'), dict) else {}
    state.update({'from': start, 'until': start + minutes(row['effects'].get('unseen')) * MINUTE,
                  'location': str(place.get('location') or ''), 'town': str(place.get('town') or ''),
                  'hold': worldlog.norm_hold(place.get('hold')) or str(place.get('hold') or '')})
    if start < 0 or not _cover_place(state)[0]:
        logger.log(23, "Living World: unseen: typed, but the game time or the place is not known; no cover")
        return False
    _write_cover(row['id'], state)
    _mark_covered(store, row['id'], state, True)
    logger.log(23, f"Living World: cover for {minutes(row['effects'].get('unseen'))} game minutes at {_cover_place(state)[1]}")
    return True


def revert_cover(store, row: dict, state: dict) -> None:
    _remove_cover(row['id'])
    _mark_covered(store, row['id'], state, False)


def restore_cover(store, row: dict, state: dict) -> None:
    if not _channel_cover():
        _write_cover(row['id'], state)  # the game checks the time itself: a cover already over does nothing
    _mark_covered(store, row['id'], state, True)


# proof: what everyone in the talk was shown

def _log_record(store, row: dict, text: str, suffix: str) -> str:
    player = row.get('player') or ''
    present = _present(row)
    event = worldlog.log_event(
        store, 'custom', f"{player or 'The player'} showed proof: {text}", text, row.get('game_time'), row.get('place'),
        [], present + ([worldlog.player_person(player)] if player else []),
        event_id=f"proof-{row['id']}-{suffix}", known=present, flags={'private': True, 'proof': True})
    return event['id'] if event else ''


def _masked(text: str, row: dict, name: str) -> str:
    """text as this NPC keeps it: the player's name masked (memory.mask_player) for a listener who knew the player only
    as the hooded stranger or the stranger when the event was typed (row['masks'], events.process)."""
    word = (row.get('masks') or {}).get(name)
    return memory.mask_player(text, row.get('player') or '', word) if word else text


def _listeners(row: dict, adult: bool) -> list[dict]:
    """The NPCs of the talk who keep the proof: never a child for an intimate, marriage or romance one."""
    minors = {str(n).lower() for n in row.get('minors') or []}
    return [n for n in row.get('npcs') or [] if isinstance(n, dict) and n.get('name')
            and not (adult and str(n['name']).lower() in minors)]


def _proven_debts(store, row: dict, listeners: list[dict], state: dict) -> None:
    """Proof of a debt: each listener has it, as their own debt when they are a side of it, else as one they know."""
    deal = parse_deal(row.get('text', ''), row.get('player') or '')
    if deal is None:
        return
    for n in listeners:
        party = n['name'].lower() in (deal['debtor'].lower(), deal['creditor'].lower())
        _add_debt(store, n, deal, row, state, known=not party)


def apply_proof(store, row: dict, state: dict) -> bool:
    text = row.get('text', '')
    shown_only = row['effects'].get('proof') == SHOWN
    remembered = (SHOWN_TEXT if shown_only else PROVEN_TEXT).format(player=row.get('player') or 'The player', text=text)
    state.update(memories=[], debts=[], text=remembered, shown_only=shown_only, run=_run_tag(row))
    for n in _listeners(row, worldlog.adult_sense(text)):
        own = _masked(remembered, row, n['name'])
        memory_id = memory.add_memory(store, n['name'], n.get('ref_id', ''), own, source='seen', day=row.get('day'),
                                      hour=row.get('hour', -1), importance=PROOF_IMPORTANCE,
                                      key=f"proof:{row['id']}:{state['run']}", kind='knowledge',
                                      tags=[SHOWN_TAG if shown_only else KNOWS_TAG])
        if memory_id:
            state['memories'].append({'name': n['name'], 'ref_id': n.get('ref_id', ''), 'id': memory_id, 'text': own})
    _proven_debts(store, row, _listeners(row, worldlog.adult_sense(text)), state)
    state['record'] = _log_record(store, row, text, state['run'])
    return True


def revert_proof(store, row: dict, state: dict) -> None:
    for m in state.get('memories') or []:
        memory.hide_matching(store, m['name'], m['ref_id'], m.get('text') or state.get('text', ''), limit=1, by=HIDDEN_BY,
                             note=f"custom event taken back: {row.get('text', '')}", only={m['id']})
    _debts_status(store, row, state, memory.WITHDRAWN)
    if state.get('record'):
        worldlog.retract(store, state['record'])


def restore_proof(store, row: dict, state: dict) -> None:
    for m in state.get('memories') or []:
        memory.unhide(store, m['name'], m['ref_id'], m['id'])
    _debts_status(store, row, state, 'open')
    state['restored'] = int(state.get('restored') or 0) + 1
    state['record'] = _log_record(store, row, row.get('text', ''), f"{state.get('run', '')}-r{state['restored']}")


# deal: a debt

def _resolve(store, name: str, row: dict) -> dict | None:
    """{name, ref_id} of an NPC: one in the talk, else one the save knows by that name; None for the player or nobody."""
    if not name or name.lower() == str(row.get('player') or '').lower():
        return None
    for n in row.get('npcs') or []:
        if isinstance(n, dict) and str(n.get('name') or '').lower() == name.lower():
            return {'name': n['name'], 'ref_id': n.get('ref_id', '')}
    found = worldlog.lookup(worldlog.read_people(store), worldlog.person(name))
    if found and found.get('ref'):
        return {'name': found.get('mname') or found.get('name') or name, 'ref_id': found['ref']}
    return None


def _add_debt(store, holder: dict, deal: dict, row: dict, state: dict, known: bool = False) -> None:
    """One debt for holder, noted in state['debts'] with this run's tag (set_debt_status acts on exactly that one)."""
    day = memory._int(row.get('day'))
    due = day + deal['days'] if deal['days'] is not None and day >= 0 else -1
    run = state.setdefault('run', _run_tag(row))
    text, debtor = _masked(deal['text'], row, holder['name']), _masked(deal['debtor'], row, holder['name'])
    if memory.add_debt(store, holder['name'], holder.get('ref_id', ''), text, debtor, day, due, row['id'], known, run):
        state.setdefault('debts', []).append({'name': holder['name'], 'ref_id': holder.get('ref_id', ''), 'text': text})


def _debt_holders(store, deal: dict, row: dict) -> list[tuple[dict, bool]]:
    """[(holder, known)]: the debtor, else the creditor when the debtor is the player or unknown; with neither found,
    everyone in the talk, as a debt they know of."""
    for side in ('debtor', 'creditor'):
        holder = _resolve(store, deal[side], row)
        if holder is not None:
            return [(holder, False)]
    return [({'name': n['name'], 'ref_id': n.get('ref_id', '')}, True) for n in row.get('npcs') or []
            if isinstance(n, dict) and n.get('name')]


def apply_deal(store, row: dict, state: dict) -> bool:
    deal = parse_deal(row.get('text', ''), row.get('player') or '')
    if deal is None:
        return False  # looser wording: the summary's own debt finding reads it
    state.update(debts=[], text=deal['text'], run=_run_tag(row))
    for holder, known in _debt_holders(store, deal, row):
        _add_debt(store, holder, deal, row, state, known)
    return True


def _debts_status(store, row: dict, state: dict, status: str) -> None:
    for d in state.get('debts') or []:
        memory.set_debt_status(store, d['name'], d['ref_id'], row['id'], status, state.get('run'))


def revert_deal(store, row: dict, state: dict) -> None:
    _debts_status(store, row, state, memory.WITHDRAWN)


def restore_deal(store, row: dict, state: dict) -> None:
    _debts_status(store, row, state, 'open')


APPLY = {'unseen': apply_cover, 'proof': apply_proof, 'deal': apply_deal}
REVERT = {'unseen': revert_cover, 'proof': revert_proof, 'deal': revert_deal}
RESTORE = {'unseen': restore_cover, 'proof': restore_proof, 'deal': restore_deal}


def apply(store, row: dict) -> None:
    """Every effect of a new (or edited) custom event, noted on row['effect_state'] (also what was placed before one
    failed, so revert can still take it back). Child safety first: an event naming a child in an intimate, marriage or
    romance sense changes nothing."""
    effects = row.get('effects') if isinstance(row.get('effects'), dict) else {}
    row['effect_state'] = {}
    if store is None or not effects:
        return
    if (effects.get('proof') or effects.get('deal')) and _names_child(store, row):
        row['effect_state'] = {'refused': 'child'}
        return
    row['runs'] = int(row.get('runs') or 0) + 1
    for name in (n for n in effects if n in APPLY):
        state = {}
        try:
            kept = APPLY[name](store, row, state)
        except Exception as e:
            logger.warning(f"Living World: the {name}: part of a custom event could not be applied ({e})")
            kept = bool(state)
        if kept:
            row['effect_state'][name] = state


def _each(table: dict, store, row: dict) -> None:
    for name, state in (row.get('effect_state') or {}).items():
        if name in table and isinstance(state, dict):
            try:
                table[name](store, row, state)
            except Exception as e:
                logger.warning(f"Living World: the {name}: part of a custom event could not be changed ({e})")


def revert(store, row: dict) -> None:
    """Takes back what apply did (an edit applies again afterwards)."""
    if store is not None:
        _each(REVERT, store, row)


def restore(store, row: dict) -> None:
    """Brings back what revert took back (a taken-back event restored)."""
    if store is not None:
        _each(RESTORE, store, row)


# --- readers ----------------------------------------------------------------------------------------------------------

_covers_cache: dict = {}  # journal path -> ((mtime_ns, size), [(event id, cover state)] of active covers)


def _active_covers(store) -> list[tuple[str, dict]]:
    """[(event id, cover state)] of the active custom events with a cover, newest first; the journal is read again only
    when it changed on disk."""
    from . import events  # not at the top: events.py imports this module
    path = events.journal_path(store)
    try:
        st = os.stat(path)
        stamp = (st.st_mtime_ns, st.st_size)
    except OSError:
        return []
    hit = _covers_cache.get(path)
    if hit and hit[0] == stamp:
        return hit[1]
    covers = [(row['id'], row['effect_state']['unseen']) for row in reversed(events.load(store))
              if row.get('status') == 'active' and isinstance((row.get('effect_state') or {}).get('unseen'), dict)]
    _covers_cache.clear()
    _covers_cache[path] = (stamp, covers)
    return covers


def cover_at(store, place, day) -> str:
    """The id of the active custom event whose cover was on at this place and game time, '' for none. Never raises."""
    try:
        if store is None or worldlog._float(day) < 0:
            return ''
        covers = _active_covers(store)
        if not covers:
            return ''
        channel = _channel_cover()
        return next((event_id for event_id, state in covers if _covers(event_id, state, place, day, channel)), '')
    except Exception:
        return ''


def note_place(speakers, game_time) -> None:
    """A talk somewhere else while a cover is on: the player left its place, so it is over (the channel file's until
    is set to now; the game's own check reads it). Never raises."""
    try:
        cover = _channel_cover()
        now = worldlog._float(game_time)
        if not cover or now < 0 or not cover['from'] - MINUTE <= now < cover['until']:
            return
        here = worldlog.talk_place(speakers)
        if not any(here.values()) or _same_place(cover, here):
            return
        _write_cover(cover['id'], dict(cover, until=now))
        logger.log(23, "Living World: the player left the place of the cover; it is over")
    except Exception as e:
        logger.warning(f"Living World: could not end the cover ({e})")
