"""The dialogue lines each NPC in the talk could say to the player right now, put into the talk once per change.

The game side writes them: SKSE/Plugins/StorageUtilData/MantellaLivingWorld/quest_lines.json (by MLWQ_Lines.dll when an
NPC joins a talk and after a line is used), and "mlwq_lines" in the NPC's npc file (1 = has lines; the same field opens
the UseDialogueLine action through the Hub's gate). Every reader returns an empty value on any problem.
  A list goes into the talk's stored history as an in-game event (dialogue_events), only when it changed: the game sends
"<name>'s dialogue lines may have changed." after each new list, so there is always an event to carry it, and that
marker never reaches the model. Only a list missing from the request's history (no event carried it, or the history was
trimmed) is added to the newest message instead (extra_user_text), at full price for that reply."""
import json
import os
import re
import time

# Mantella runs with SKSE/Plugins/MantellaSoftware as its working folder
CHANNEL_DIR = os.path.normpath(os.path.join(os.getcwd(), '..', 'StorageUtilData', 'MantellaLivingWorld'))
LINES_FILE = 'quest_lines.json'
MAX_LINES = 8          # per NPC
MAX_PROMPT = 120       # characters of the player's words
MAX_RESPONSE = 220     # characters of the NPC's words
MAX_AGE = 60 * 60      # seconds: an older list is from another talk
BASE_ID = re.compile(r'[0-9A-Fa-f]{1,8}\Z')
# Speech check lines (the game's own tag in front of the player's words): the game already picked the success or the
# refusal answer by the player's real Speech skill or gold.
SPEECH_NOTES = {
    'persuade': 'Speech check: the player has to talk them round; the answer shown is how it goes',
    'intimidate': 'Speech check: the player has to threaten them; the answer shown is how it goes',
    'bribe': 'bribe: using it takes the gold from the player',
}
# Guild secret lines held back while an outsider could overhear (the plugin names the first one it finds).
GUILD_NOTE = ("{name} keeps guild business quiet for now: {listener} is close enough to overhear "
              "(it can wait for a private moment).")
GREETING_TEXT = ("At this point in {quest} the game has {name} greet the player with: \"{text}\" ({name} may open "
                 "with it once, in their own words, if it fits).")
ROLES_FILE = 'quest_roles.json'  # written by the plugin when a story quest is completed
MAX_ROLE_DAYS = 30
ROLE_TEXT = "{name} was part of {quest}{role}, which the player completed {when}."
# greetings already put into a talk, kept across talks: {"players": {player's name: {base id: {"id": greeting info id,
# "day": game day, -1 unknown}}}}; version 1.0 kept {base id: greeting info id} for everyone together
GREETINGS_FILE = 'quest_greetings_told.json'
DECLINED_NOTE = 'the player said no to this less than a day ago: do not offer it again unless the player brings it up'
MAX_FACTS = 3          # journal facts per NPC
MAX_OBJECTIVE = 160    # characters of a journal objective
# Journal facts (the shown objective text only): quiet facts, not a cue to bring the job up.
FACT_TEXT = {
    'target': "The player's journal ({quest}) shows \"{objective}\", which leads to {name}; {name} knows what it is about.",
    'companion': ("{name} is with the player on {quest}; the journal's current step is \"{objective}\" "
                  "({name} knows the plan; no need to remind the player of it)."),
    'follower': ("{name} travels with the player, who is working on {quest}: \"{objective}\" "
                 "(a quiet fact {name} knows; no need to remind the player of it)."),
}
MARKER_SUFFIX = "'s dialogue lines may have changed."  # MLWQ_Main.LINES_CHANGED

# base id -> (name, list text) put into this talk's history; '' = told the NPC has none left
_stored: dict[str, tuple[str, str]] = {}
# base id -> greeting info id first put into this talk (it stays in the NPC's text until the talk ends)
_greeted_this_talk: dict[str, str] = {}


def _read(path: str) -> dict:
    try:
        with open(path, 'rb') as f:
            raw = f.read()
        try:
            text = raw.decode('utf-8-sig')
        except UnicodeDecodeError:  # PapyrusUtil may write in the game's codepage
            text = raw.decode('cp1252', errors='replace')
        data = json.loads(text)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError, RecursionError):
        return {}


def _int(value, default=0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError, OverflowError):
        return default


def _flatten(data: dict) -> dict:
    """JsonUtil keeps values by type ({"int": {...}, "string": {...}}); one dict is easier to use."""
    flat = {}
    for kind in ('int', 'float', 'string'):
        values = data.get(kind)
        if isinstance(values, dict):
            flat.update(values)
    return flat


def _id_set(value) -> frozenset:
    """'0001A2B3,0002C4D5' -> those ids (upper case, 8 digits); anything else -> empty."""
    if not isinstance(value, str):
        return frozenset()
    return frozenset(part.strip().upper().rjust(8, '0') for part in value.split(',') if BASE_ID.match(part.strip()))


def speakers(channel_dir: str = CHANNEL_DIR) -> list[dict]:
    """The NPCs the game says are in the talk: base_id, name, minor, mlwq_lines, mlwq_off (the module was off when
    their lines were last looked at), declined (line ids)."""
    ids = (_read(os.path.join(channel_dir, 'conversation.json')).get('stringList') or {}).get('speakers')
    if not isinstance(ids, list):
        return []
    out = []
    for value in ids:
        base = str(value)
        if not BASE_ID.match(base):
            continue
        npc = _flatten(_read(os.path.join(channel_dir, 'npc', base.upper() + '.json')))
        out.append({'base_id': base.upper().rjust(6, '0')[-6:], 'name': npc.get('name') if isinstance(npc.get('name'), str) else '',
                    'minor': _int(npc.get('minor')), 'mlwq_lines': _int(npc.get('mlwq_lines')),
                    'mlwq_off': _int(npc.get('mlwq_off')),
                    'declined': _id_set(npc.get('mlwq_declined'))})
    return out


def load_lines(channel_dir: str = CHANNEL_DIR) -> dict:
    """{base id: entry} from quest_lines.json; entry = {name, ref_id, time, lines: [...]}."""
    npcs = _read(os.path.join(channel_dir, LINES_FILE)).get('npcs')
    if not isinstance(npcs, dict):
        return {}
    return {str(k).upper(): v for k, v in npcs.items() if isinstance(v, dict)}


def _clean(text, limit: int) -> str:
    text = re.sub(r'\s+', ' ', str(text or '')).strip().replace('"', "'")
    return text if len(text) <= limit else text[:limit - 3].rstrip() + '...'


def lines_for(entry: dict, now: float) -> list[dict]:
    """The usable lines of one NPC's entry: fresh, well formed, numbered, at most MAX_LINES."""
    if not _fresh(entry, now):
        return []
    rows = entry.get('lines')
    if not isinstance(rows, list):
        return []
    out = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        number = _int(row.get('n'), -1)
        prompt = _clean(row.get('prompt'), MAX_PROMPT)
        if number < 1 or not prompt:
            continue
        out.append({'n': number, 'prompt': prompt, 'response': _clean(row.get('response'), MAX_RESPONSE),
                    'quest': _clean(row.get('quest_name') or row.get('quest'), 60),
                    'kind': row.get('kind') if row.get('kind') in ('quest', 'other', 'service') else 'other',
                    'id': str(row.get('id') or '').upper(),
                    'speech': row.get('speech') if row.get('speech') in SPEECH_NOTES else '',
                    'gold': _int(row.get('player_gold'), -1),
                    'overheard_by': _clean(row.get('overheard_by'), 40)})
        if len(out) >= MAX_LINES:
            break
    return out


def _speech_note(line: dict) -> str:
    note = SPEECH_NOTES.get(line.get('speech', ''), '')
    if note and line.get('speech') == 'bribe' and line.get('gold', -1) >= 0:
        note += f"; the player holds {line['gold']} gold"
    return f" ({note})" if note else ''


def _line_text(line: dict, name: str, declined: frozenset = frozenset()) -> str:
    text = f"{line['n']}. Player: \"{line['prompt']}\""
    if line['response']:
        text += f" {name}: \"{line['response']}\""
    if line['kind'] == 'quest' and line['quest']:
        text += f" (quest: {line['quest']})"
    elif line['kind'] == 'service':
        text += ' (service)'
    text += _speech_note(line)
    if line.get('id') and line['id'] in declined:
        text += f" ({DECLINED_NOTE})"
    return text


def _fresh(entry: dict, now: float) -> bool:
    stamp = entry.get('time')
    return isinstance(stamp, (int, float)) and not isinstance(stamp, bool) and -60 <= now - stamp <= MAX_AGE


def facts_for(entry: dict, now: float) -> list[dict]:
    """The journal facts of one NPC's entry: fresh, well formed, at most MAX_FACTS."""
    rows = entry.get('objectives')
    if not _fresh(entry, now) or not isinstance(rows, list):
        return []
    out = []
    for row in rows:
        if not isinstance(row, dict) or row.get('role') not in FACT_TEXT:
            continue
        quest, objective = _clean(row.get('quest_name'), 60), _clean(row.get('objective'), MAX_OBJECTIVE)
        if quest and objective:
            out.append({'role': row['role'], 'quest': quest, 'objective': objective})
        if len(out) >= MAX_FACTS:
            break
    return out


def greeting_for(entry: dict, now: float) -> dict:
    """The quest greeting of one NPC's entry: {id, quest, text}, or {} when there is none (or it is stale)."""
    row = entry.get('greeting')
    if not _fresh(entry, now) or not isinstance(row, dict):
        return {}
    greeting = {'id': str(row.get('id') or '').upper(), 'quest': _clean(row.get('quest_name'), 60),
                'text': _clean(row.get('text'), MAX_RESPONSE)}
    return greeting if all(greeting.values()) else {}


def _number(value, default=-1):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) and value == value else default


def load_told(channel_dir: str = CHANNEL_DIR) -> dict:
    """{player's name in lower case: {base id: {id, day}}}; the rows of version 1.0 are under '' (adopt_old_rows)."""
    data = _read(os.path.join(channel_dir, GREETINGS_FILE))
    old_rows = {str(k).upper(): {'id': v.upper(), 'day': -1} for k, v in data.items() if isinstance(v, str)}
    told = {'': old_rows} if old_rows else {}
    players = data.get('players')
    for player, rows in (players.items() if isinstance(players, dict) else ()):
        kept = {str(base).upper(): {'id': row['id'].upper(), 'day': _number(row.get('day'))}
                for base, row in (rows.items() if isinstance(rows, dict) else ())
                if isinstance(row, dict) and isinstance(row.get('id'), str)}
        told.setdefault(_player_key(player), {}).update(kept)
    return told


def save_told(told: dict, channel_dir: str = CHANNEL_DIR) -> None:
    """Best effort: a greeting that could not be saved is only offered once more in a later talk."""
    path = os.path.join(channel_dir, GREETINGS_FILE)
    try:
        with open(path + '.tmp', 'w', encoding='utf-8') as f:
            json.dump({'players': told}, f)
        os.replace(path + '.tmp', path)
    except OSError:
        pass


def _player_key(player) -> str:
    return player.strip().lower() if isinstance(player, str) else ''


def load_today(channel_dir: str = CHANNEL_DIR) -> int:
    """The game day the talk started (whole days), -1 when not known."""
    day = {k.lower(): v for k, v in _flatten(_read(os.path.join(channel_dir, 'conversation.json'))).items()}.get('day')
    return int(_number(day))


def _told_in_this_save(row: dict, entry: dict, today: int) -> bool:
    """False for a greeting told at a later time than it is now: an earlier save was loaded, it was never told there. The
    plugin writes no game day with the journal facts off; then the talk's whole day decides."""
    now = _number(entry.get('game_day'))
    if now >= 0:
        return row['day'] <= now
    return today < 0 or int(row['day']) <= today


def told_ids(told: dict, entries: dict, today: int = -1) -> dict:
    """{base id: greeting id} told by each NPC to this character, up to now in the loaded save."""
    rows = {base: (told.get(_player_key(entry.get('player')), {}).get(base), entry) for base, entry in entries.items()}
    return {base: row['id'] for base, (row, entry) in rows.items() if row and _told_in_this_save(row, entry, today)}


def told_before(told: dict) -> dict:
    """Greetings (told_ids) told in an earlier talk (one first told in this talk stays in the text until it ends)."""
    return {base: info for base, info in told.items() if _greeted_this_talk.get(base) != info}


def adopt_old_rows(told: dict, entries: dict) -> bool:
    """The rows of version 1.0 name no player: they go to the first character seen after the update, changed in place.
    True when there were any."""
    player = next((key for key in (_player_key(entry.get('player')) for entry in entries.values()) if key), '')
    if not player or not told.get(''):
        return False
    told[player] = {**told.pop(''), **told.get(player, {})}
    return True


def load_roles(channel_dir: str = CHANNEL_DIR) -> dict:
    """{base id: [role, ...]} from quest_roles.json."""
    npcs = _read(os.path.join(channel_dir, ROLES_FILE)).get('npcs')
    if not isinstance(npcs, dict):
        return {}
    return {str(k).upper(): v for k, v in npcs.items() if isinstance(v, list)}


def _role_name(alias: str, name: str) -> str:
    """'QuestGiverAlias' -> 'quest giver'; '' when it says nothing (empty, or just the NPC's own name)."""
    words = re.sub(r'(Alias|Ref)$', '', str(alias or '').strip())
    words = re.sub(r'(?<=[a-z])(?=[A-Z])|_', ' ', words).strip().lower()
    first_name = (name or '').split(' ')[0].lower()
    return '' if not words or words in (name or '').lower() or words == first_name else words


def _when(days: float) -> str:
    whole = int(days)
    return {0: 'earlier today', 1: 'yesterday'}.get(whole, f'{whole} days ago')


def roles_for(roles, entry: dict, name: str) -> list[str]:
    """The kept quest roles of one NPC: the same character as now, completed at most MAX_ROLE_DAYS ago."""
    today = entry.get('game_day')
    if not isinstance(today, (int, float)) or isinstance(today, bool) or today < 0 or not isinstance(roles, list):
        return []
    out = []
    for role in roles:
        if not isinstance(role, dict) or role.get('player') != entry.get('player'):
            continue
        day, quest = role.get('day'), _clean(role.get('quest_name'), 60)
        if not isinstance(day, (int, float)) or isinstance(day, bool) or not quest or not 0 <= today - day <= MAX_ROLE_DAYS:
            continue
        part = _role_name(role.get('role'), name)
        out.append(ROLE_TEXT.format(name=name, quest=quest, role=f' (as the {part})' if part else '', when=_when(today - day)))
    return out


def _fact_text(fact: dict, name: str) -> str:
    return FACT_TEXT[fact['role']].format(name=name, quest=fact['quest'], objective=fact['objective'])


def _lines_text(person: dict, entry: dict, name: str, now: float) -> str:
    """The numbered lines, only while the npc file says the NPC has lines (the action's own gate), so the list and the
    action always agree."""
    lines = lines_for(entry, now) if person.get('mlwq_lines') == 1 else []
    listeners = sorted({line['overheard_by'] for line in lines if line['overheard_by']})
    lines = [line for line in lines if not line['overheard_by']]
    parts = [GUILD_NOTE.format(name=name, listener=listeners[0])] if listeners else []
    if lines:
        head = (f"Dialogue lines {name} could say to the player now (the game's own; UseDialogueLine with the number "
                f"carries one out, at most one per reply, only when the talk truly reaches it):")
        declined = person.get('declined') or frozenset()
        parts.append('\n'.join([head] + [_line_text(line, name, declined) for line in lines]))
    return '\n'.join(parts)


def npc_blocks(people: list[dict], entries: dict, now: float, told: dict | None = None,
               roles: dict | None = None) -> dict[str, tuple[str, str]]:
    """{base id: (name, text)} for each NPC in the talk with journal facts, a quest greeting not told before (told:
    {base id: greeting id}), kept quest roles (roles: {base id: [...]}) or lines; never for a child
    or with the module off (what the plugin listed before is still in its files)."""
    told, roles = told or {}, roles or {}
    out = {}
    for person in people:
        entry = entries.get(person.get('base_id', ''))
        if person.get('minor') or person.get('mlwq_off') or not entry:
            continue
        name = person.get('name') or (entry.get('name') if isinstance(entry.get('name'), str) else '') or 'This NPC'
        parts = roles_for(roles.get(person['base_id']), entry, name) if _fresh(entry, now) else []
        parts += [_fact_text(fact, name) for fact in facts_for(entry, now)]
        greeting = greeting_for(entry, now)
        if greeting and told.get(person['base_id']) != greeting['id']:
            parts.append(GREETING_TEXT.format(name=name, quest=greeting['quest'], text=greeting['text']))
        lines = _lines_text(person, entry, name, now)
        if lines:
            parts.append(lines)
        if parts:
            out[person['base_id']] = (name, '\n'.join(parts))
    return out


def block(people: list[dict], entries: dict, now: float) -> str:
    """Every NPC's list in one text."""
    return '\n\n'.join(text for _, text in npc_blocks(people, entries, now).values())


def is_marker(event) -> bool:
    return isinstance(event, str) and event.strip().endswith(MARKER_SUFFIX)


def changed_events(people: list[dict], current: dict, stored: dict) -> list[str]:
    """The lists that differ from what this talk's history holds, and a short line for an NPC whose lines are gone.
    Updates stored to match. NPCs who left the talk are forgotten without a word."""
    in_talk = {person.get('base_id') for person in people}
    for base in [b for b in stored if b not in in_talk]:
        del stored[base]
    out = []
    for base, (name, text) in current.items():
        if stored.get(base, ('', ''))[1] != text:
            out.append(text)
            stored[base] = (name, text)
    for base, (name, text) in list(stored.items()):
        if text and base not in current:
            if text.find('Dialogue lines ') >= 0:
                out.append(f"{name} has no dialogue lines to use now.")
            stored[base] = (name, '')
    return out


def dialogue_events(events: list, ctx=None) -> list:
    """The hook: drops the game's markers and adds the lists that changed, last, so the event limit keeps them."""
    if isinstance(ctx, dict) and ctx.get('is_first'):
        _stored.clear()  # a new talk: its history holds no list yet
        _greeted_this_talk.clear()
    kept = [event for event in events if not is_marker(event)]
    people, entries, now, told, today = speakers(), load_lines(), time.time(), load_told(), load_today()
    adopted = adopt_old_rows(told, entries)
    current = npc_blocks(people, entries, now, told_before(told_ids(told, entries, today)), load_roles())
    added = changed_events(people, current, _stored)
    if remember_greetings(added, people, entries, now, told, today) or adopted:
        save_told(told)
    return kept + added


def remember_greetings(added: list[str], people: list[dict], entries: dict, now: float, told: dict, today: int = -1) -> bool:
    """A greeting that just went into the talk is not offered again in a later talk of this character until the quest
    moves on: noted in told (changed in place). True when any was."""
    changed, ids = False, told_ids(told, entries, today)
    for person in people:
        base = person.get('base_id', '')
        entry = entries.get(base) or {}
        greeting = greeting_for(entry, now)
        if not greeting or ids.get(base) == greeting['id'] or not any(greeting['text'] in text for text in added):
            continue
        day = _number(entry.get('game_day'))
        told.setdefault(_player_key(entry.get('player')), {})[base] = {'id': greeting['id'], 'day': day if day >= 0 else today}
        _greeted_this_talk[base] = greeting['id']
        changed = True
    return changed


def _squash(text: str) -> str:
    return re.sub(r'\s+', ' ', text).strip()  # Mantella collapses whitespace in every user message


def history_text(messages) -> str:
    """All text of the request's messages, whitespace collapsed (string or content-part form)."""
    parts = []
    for message in messages if isinstance(messages, list) else []:
        content = message.get('content') if isinstance(message, dict) else None
        if isinstance(content, str):
            parts.append(content)
        elif isinstance(content, list):
            parts.extend(p['text'] for p in content if isinstance(p, dict) and isinstance(p.get('text'), str))
    return _squash('\n'.join(parts))


def missing_from_history(current: dict, history: str) -> str:
    return '\n\n'.join(text for _, text in current.values() if _squash(text) not in history)


def extra_user_text(ctx=None) -> str:
    """The hook: only lists this request's history does not already hold."""
    messages = ctx.get('messages') if isinstance(ctx, dict) else None
    entries = load_lines()
    told = told_before(told_ids(load_told(), entries, load_today()))
    current = npc_blocks(speakers(), entries, time.time(), told, load_roles())
    return missing_from_history(current, history_text(messages))
