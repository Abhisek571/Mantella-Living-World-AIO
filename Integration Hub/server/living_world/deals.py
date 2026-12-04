"""Debts and contracts the player types, handed to the World module, which asks once and then makes them real.

Typed in a custom event with "deal:" (effects.py) or as a sentence of an Absolute Command (command.py):
    <who> owes <whom> <n> gold [for what] [in N days]
    <who> follows | guards | serves | travels with | works for <whom> for N days for <n> gold [paid now | paid at the end]
    <who> will <task> for <n> gold [from <whom>] [in N days] [paid now | paid at the end]
    if <who> <does that>, <whom> will give <who> <n> gold      (also with the "if" last; always paid at the end)
"I" / "me" are the player, "you" the NPC when exactly one is meant. No days: DEFAULT_DAYS. Anything else is left as it
was: memory and prompt only. Nothing is limited but children, who never have debts or contracts.

    deals.json         the Hub writes it: {stamp, requests: [{id, kind, who, who_ref, who_player, whom, whom_ref,
                       whom_player, amount, days, why, pay_first, target, player, day, talk, at}]}, every key but "at" with
                       "deal_" in front: the game keeps one spelling of a word for all scripts, so it may look for "Kind"
                       when the file has "kind", and only words nobody else uses are safe. kind: owe (who owes whom),
                       follow (who follows whom, the player), task (who does "why" for whom) or cancel (target: the id
                       taken back). who_ref / whom_ref: hex reference id ('' for a name nobody has met: the game looks for
                       them by name); *_player and
                       pay_first 0 or 1; player: the character it was typed for; day: GameDaysPassed, -1 unknown; talk: the
                       talk it was typed in, '' unknown (a save that never had that talk does not ask); at:
                       real time. stamp changes with every write.
    deal_results.json  World writes it: {results: [{id, result}]}, result real / story / not_possible / cancelled.
World handles each id once per save."""
import logging
import re
import threading
import time
import uuid

from . import contracts, lw_state, timeline, worldlog

logger = logging.getLogger('Mantella')

FILE = 'deals.json'
RESULTS = 'deal_results.json'
REAL = 'real'
DEFAULT_DAYS = 7
MAX_AMOUNT = 1_000_000_000  # the game's numbers end at about twice that
MAX_DAYS = 3650
MAX_ROWS = 50
PREFIX = 'deal_'
KEEP_SECONDS = 24 * 3600  # a request the game never picked up in that time is from a session long over

SELF_WORDS = {'i', 'me', 'myself', 'the player'}
PRONOUNS = {'you', 'he', 'him', 'she', 'her', 'they', 'them', 'it', 'we', 'us', 'someone', 'somebody', 'everyone', 'everybody'}
SUBJECTS = {'i', 'you', 'he', 'she', 'they', 'we'}
NUMBERS = {'a': 1, 'an': 1, 'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5, 'six': 6, 'seven': 7, 'eight': 8,
           'nine': 9, 'ten': 10}
UNIT_DAYS = {'day': 1, 'week': 7, 'month': 30}

GOLD = r"(?P<amount>\d[\d,]*)\s*(?:gold|septims?|coins?)(?:\s+(?:pieces?|coins?))?"
SPAN = r"(?P<count>\d{1,4}|" + '|'.join(NUMBERS) + r")\s+(?P<unit>day|week|month)s?"
WITHIN = rf"(?:,?\s+(?:due\s+)?(?:in|within)\s+{SPAN})?"
PAID = (r"(?:,?\s+\(?(?:to be\s+)?(?:paid\s+)?(?P<paid>now|first|up\s?front|in advance|at the end|in the end|afterwards?|"
        r"when (?:it is |it's )?done)\)?)?")
END = r"\s*[.!]?$"
WILL = r"(?:will|must|shall|agrees?\s+to)"
WORK = r"(?P<verb>follow|guard|serve|protect|accompany|accompanies|travel|work)(?:e?s)?(?:\s+(?P<with>with|for))?"
PAID_FIRST = re.compile(r"now|first|front|advance", re.I)
FROM_NOW_ON = re.compile(r"\bfrom\s+(?:now|today|this day)\s+on\b,?\s*", re.I)
NOW_STILL = re.compile(r"(?:\s+(?:now|still))+$", re.I)
CALLED_AFTER = re.compile(r"^you,\s*(?P<name>[^,]+)$", re.I)  # "you, Lydia"
KNOW = r"(?:know|remember|note|recall|understand|accept|realize|realise)"
# what only says that the rest is so; always a whole word before a space or comma, so "So'rakh" and "Nowell" are names
LEAD_IN = re.compile(rf"""^(?:
    (?:please|so|now|well|okay|ok|also|then|from\s+(?:now|today)(?!\s+on\b)|(?:starting|as\s+of)\s+(?:now|today))(?:\s*,\s*|\s+)
    | (?:(?:you\s+)?(?:(?:now|also|must|should|will|all)\s+)*{KNOW}|keep\s+in\s+mind|bear\s+in\s+mind|be\s+aware
       |(?:do\s+not|don't|never)\s+forget)(?:\s+well)?(?:\s*[,:]\s*(?:that\s+)?|\s+that\s+)
    | (?:remember|(?:do\s+not|don't|never)\s+forget)\s+(?!when\b|how\b|what\b|why\b))""", re.I | re.X)
TOLD = re.compile(rf"\b(?:{KNOW}|forget|mind|aware)\b", re.I)  # in such a lead-in: someone is told that it is so
NOT_SO = re.compile(r"^(?:forget|pretend|imagine|if)\b|(?:\bno longer|\bnever|\bnot|n't)$", re.I)

OWES = re.compile(rf"^(?P<who>.+?)\s+owes?\s+(?P<whom>.+?)\s+{GOLD}(?:\s+for\s+(?P<what>.+?))?{WITHIN}{END}", re.I)
FOLLOWS = re.compile(rf"^(?P<who>.+?)\s+(?:{WILL}\s+)?{WORK}\s+(?P<whom>.+?)\s+for\s+{SPAN}\s+for\s+{GOLD}{PAID}{END}", re.I)
TASK = re.compile(rf"^(?P<who>.+?)\s+{WILL}\s+(?P<task>(?!not\b|never\b).+?)\s+for\s+{GOLD}(?:\s+from\s+(?P<payer>.+?))?"
                  rf"{WITHIN}{PAID}{END}", re.I)


# --- reading what was typed -------------------------------------------------------------------------------------------

def _plain(text) -> str:
    """One line, "I'll" written out."""
    text = ' '.join(str(text or '').replace('’', "'").split())
    return re.sub(r"(\w)'ll\b", r"\1 will", text)


def _party(words: str, player: str, you: str = '') -> str:
    """A side of a deal as a name: "I" / "me" / the player's name -> the player's name; "you" -> you ('' when nobody or
    more than one can be meant)."""
    words = ' '.join(words.split()).strip(' ,')
    if words.lower() in SELF_WORDS or (player and words.lower() == player.lower()):
        return player or 'the player'
    return you if words.lower() == 'you' else words


def _without_lead_in(words: str, known: set) -> str:
    """words without the words that only lead up to them (LEAD_IN), one after the other; a known name is never cut."""
    while words.lower() not in known:
        rest = LEAD_IN.sub('', words, count=1)
        if not rest or rest == words:
            break
        words = rest
    return words


def _doer(words: str, player: str, you: str = '', names=()) -> str:
    """The side before the verb as a name (_party), without what only leads up to it ("From now on, you", "Lydia, you",
    "you, Lydia", "you now", "Remember that Lydia"). '' when the sentence does not say that it is so ("Forget that I",
    "Lydia no longer", "Lydia thinks she"). names: the NPCs of the talk."""
    here = {part for n in names if n for part in (str(n).lower(), *str(n).lower().split()[:1])}
    known = here | {str(player or '').lower()}
    words = _without_lead_in(' '.join(words.split()), known)
    words = NOW_STILL.sub('', FROM_NOW_ON.sub('', words).strip(' ,')).strip(' ,')
    words = _without_lead_in(words, known)  # "From now on, remember that Lydia"
    addressed = CALLED_AFTER.match(words)
    if addressed is not None:  # "you, Lydia"; "you, my friend"
        return addressed['name'] if addressed['name'].lower() in here else you
    called, _, rest = words.partition(',')
    said = _without_lead_in(rest.strip(), known)
    if called.lower() in here and said.lower() == 'you':
        return called  # "Lydia, you", "Lydia, remember that you", also with others in the talk
    if said.lower() in ('you', 'i') or TOLD.search(rest[:len(rest) - len(said)]):  # "Lydia, remember that Ysolda"
        words = said
    spoken = words.lower().replace(',', ' ').split()
    if NOT_SO.search(words) or (len(spoken) > 1 and SUBJECTS & set(spoken)):
        return ''
    return _party(words, player, you)


def _amount(found) -> int:
    return int(found['amount'].replace(',', ''))


def _days(found) -> int | None:
    """The span named, in days; None when none is."""
    count = found['count']
    if not count:
        return None
    number = int(count) if count.isdigit() else NUMBERS[count.lower()]
    return number * UNIT_DAYS[found['unit'].lower()]


def parse_deal(text: str, player: str, you: str = '', names=()) -> dict | None:
    """{debtor, creditor, amount, what, days, text} for "<who> owes <whom> <n> gold [for <what>] [in N days]", text in
    the shape the summary writes debts; None for looser wording. names: the NPCs of the talk."""
    found = OWES.match(_plain(text))
    if found is None:
        return None
    debtor, creditor = _doer(found['who'], player, you, names), _party(found['whom'], player, you)
    amount, what = _amount(found), (found['what'] or '').strip()
    if not debtor or not creditor or debtor.lower() == creditor.lower() or amount <= 0:
        return None
    if creditor.split()[0].lower() in SELF_WORDS | PRONOUNS and ' ' in creditor:
        return None  # "owes me a good 500 gold"
    return {'debtor': debtor, 'creditor': creditor, 'amount': amount, 'what': what, 'days': _days(found),
            'text': f"{debtor} owes {creditor} {amount} gold" + (f" for {what}" if what else '')}


def _contract(who: str, whom: str, found, player: str, work: str, days, pay_first: bool, verb: str = '') -> dict | None:
    """One contract: who does work for whom. Only an NPC who follows the player can be watched by the game; any other
    following is a task the player is asked about."""
    amount = _amount(found)
    if not who or not whom or who.lower() == whom.lower() or amount <= 0:
        return None
    me = (player or 'the player').lower()
    follow = bool(verb) and whom.lower() == me and who.lower() != me
    return {'kind': 'follow' if follow else 'task', 'who': who, 'whom': whom, 'amount': amount,
            'days': days or DEFAULT_DAYS, 'why': work.strip(' ,'), 'pay_first': pay_first}


def _conditional(text: str, player: str, you: str, names) -> dict | None:
    """"if you follow me for 7 days, I will give you 1,000 gold", also with the "if" last. Both sides must be "I", "you"
    or a name known in the talk: where a free name ends and the task begins cannot be told."""
    people = '|'.join(re.escape(n) for n in sorted({n for n in (*names, player) if n}, key=len, reverse=True))
    person = rf"(?:i|you{'|' + people if people else ''})"
    pays = rf"(?P<payer>{person})\s+{WILL}\s+(?:give|pay)\s+(?P<payee>{person}|him|her|them)\s+{GOLD}"
    found = (re.match(rf"^if\s+(?P<does>.+?),?\s+(?:then\s+)?{pays}{END}", text, re.I)
             or re.match(rf"^{pays},?\s+if\s+(?P<does>.+?){END}", text, re.I))
    if found is None:
        return None
    payer = _party(found['payer'], player, you)
    work = re.match(rf"^(?P<who>{person})\s+{WORK}\s+(?P<whom>.+?)\s+for\s+{SPAN}$", found['does'], re.I)
    task = work or re.match(rf"^(?P<who>{person})\s+(?P<task>.+?){WITHIN}$", found['does'], re.I)
    if task is None:
        return None
    who = _party(task['who'], player, you)
    payee = found['payee'].lower()
    if payee not in PRONOUNS and _party(payee, player, you).lower() != who.lower():
        return None
    if work is None:
        return _contract(who, payer, found, player, task['task'], _days(task), False)
    verb = work['verb'] if _party(work['whom'], player, you).lower() == payer.lower() else ''
    done = found['does'][len(work['who']):].strip()  # "follow me for 7 days"
    return _contract(who, payer, found, player, done, _days(work), False, verb)


def parse_contract(text: str, player: str, you: str = '', names=()) -> dict | None:
    """{kind: follow | task, who, whom, amount, days, why, pay_first} for one of the contract wordings above; who works,
    whom pays. None for anything else. names: the NPCs of the talk."""
    text = _plain(text)
    condition = _without_lead_in(text, set())
    if re.match(r"if\b", condition, re.I):  # "Remember that if you ..."
        text = condition
    if re.match(r"^(?:if\b|.+?\s+if\s+)", text, re.I):
        return _conditional(text, player, you, names)
    found = FOLLOWS.match(text)
    if found is not None:
        who, whom = _doer(found['who'], player, you, names), _party(found['whom'], player, you)
        days = _days(found)
        verb = 'accompany' if found['verb'].lower() == 'accompanies' else found['verb']
        doing = f"{verb} {found['with']}" if found['with'] else verb
        return _contract(who, whom, found, player, f"{doing} {whom} for {days} days", days,
                         bool(PAID_FIRST.search(found['paid'] or '')), found['verb'])
    found = TASK.match(text)
    if found is None:
        return None
    who = _doer(found['who'], player, you, names)
    named = _party(found['payer'], player, you) if found['payer'] else ''
    by_player = who.lower() == (player or 'the player').lower()
    payer = named or (you if by_player else (player or 'the player'))
    return _contract(who, payer, found, player, found['task'], _days(found), bool(PAID_FIRST.search(found['paid'] or '')))


def parse(text: str, player: str, you: str = '', names=()) -> dict | None:
    """One debt or contract as request fields {kind, who, whom, amount, days, why, pay_first}; None for anything else."""
    deal = parse_deal(text, player, you, names)
    if deal is None:
        return parse_contract(text, player, you, names)
    return {'kind': 'owe', 'who': deal['debtor'], 'whom': deal['creditor'], 'amount': deal['amount'],
            'days': DEFAULT_DAYS if deal['days'] is None else deal['days'], 'why': deal['what'], 'pay_first': False}


# --- who is meant -----------------------------------------------------------------------------------------------------

def names_of(npcs) -> list[str]:
    return [n['name'] for n in npcs or [] if isinstance(n, dict) and n.get('name')]


def sole_npc(npcs) -> str:
    """Who "you" is: the NPC of the talk when there is exactly one, else ''."""
    names = names_of(npcs)
    return names[0] if len(names) == 1 else ''


def resolve(store, name: str, npcs, player: str = '') -> dict | None:
    """{name, ref_id} of an NPC: one in the talk (by full name, or by a first name only one of them has), else one the
    save knows by that name; None for the player or nobody."""
    wanted = str(name or '').lower()
    if not wanted or wanted == str(player or '').lower():
        return None
    here = [n for n in npcs or [] if isinstance(n, dict) and n.get('name')]
    first = [n for n in here if str(n['name']).lower().split()[:1] == [wanted]]
    match = next((n for n in here if str(n['name']).lower() == wanted), first[0] if len(first) == 1 else None)
    if match is not None:
        return {'name': match['name'], 'ref_id': match.get('ref_id', '')}
    found = worldlog.lookup(worldlog.read_people(store), worldlog.person(name))
    if found and found.get('ref'):
        return {'name': found.get('mname') or found.get('name') or name, 'ref_id': found['ref']}
    return None


def _is_child(store, npc: dict, minors) -> bool:
    if str(npc.get('name') or '').lower() in {str(n).lower() for n in minors or []}:
        return True
    me = worldlog.person(npc.get('name'), '', npc.get('ref_id'))
    known = worldlog.lookup(worldlog.read_people(store), me) or {}
    return bool(known.get('minor')) or worldlog.profiles().get(known.get('base', ''), {}).get('profession') == 'child'


def _full_ref(ref_id) -> str:
    """The game's own 8 digits for someone in the talk: Mantella keeps only the last ones, too few to find a plugin."""
    wanted = worldlog.ref_key(ref_id)
    return next((str(s['ref_id']) for s in lw_state.load_conversation()
                 if wanted and s.get('ref_id') and worldlog.ref_key(s['ref_id']) == wanted), str(ref_id or ''))


def _side(store, prefix: str, name: str, npcs, player: str, minors) -> dict | None:
    """The request fields of one side; None for a child. Someone nobody knows keeps the name, without a reference."""
    if name.lower() == (player or 'the player').lower():
        return {prefix: name, f'{prefix}_ref': '', f'{prefix}_player': 1}
    npc = resolve(store, name, npcs, player) or {'name': name, 'ref_id': ''}
    if _is_child(store, npc, minors):
        return None
    return {prefix: npc['name'], f'{prefix}_ref': _full_ref(npc['ref_id']) if npc['ref_id'] else '', f'{prefix}_player': 0}


def build(store, found: dict | None, npcs, player: str, day, minors=()) -> dict | None:
    """The request for what parse found, without its id; None when it cannot be real: a child, nobody in particular, or
    a number the game cannot hold. Somebody this save never met is left to the game, which may find the name."""
    if not found or found['amount'] > MAX_AMOUNT or found['days'] > MAX_DAYS:
        return None
    who = _side(store, 'who', found['who'], npcs, player, minors)
    whom = _side(store, 'whom', found['whom'], npcs, player, minors)
    if who is None or whom is None or who['who'].lower() == whom['whom'].lower():
        return None
    if {who['who'].lower(), whom['whom'].lower()} & PRONOUNS:
        return None
    return {'kind': found['kind'], **who, **whom, 'amount': found['amount'], 'days': found['days'],
            'why': contracts._text(found['why'], 160), 'pay_first': int(found['pay_first']), 'target': '',
            'player': contracts._text(player), 'day': contracts._float(day)}


# --- deals.json and its results ---------------------------------------------------------------------------------------

_lock = threading.Lock()


def load_results() -> dict:
    """{request id: result} from deal_results.json."""
    return contracts.load_results(RESULTS)


def _in_file(row: dict) -> dict:
    return {key if key == 'at' else PREFIX + key: value for key, value in row.items()}


def load_requests() -> list[dict]:
    data = lw_state._read(FILE)
    rows = data.get('requests') if isinstance(data, dict) else None
    plain = [{str(k).removeprefix(PREFIX): v for k, v in r.items()} for r in rows or [] if isinstance(r, dict)] if isinstance(rows, list) else []
    return [r for r in plain if r.get('id')]


def _fresh(row: dict, now: float) -> bool:
    at = row.get('at')
    return isinstance(at, (int, float)) and now - at < KEEP_SECONDS


def _write(new: list[dict], drop=()) -> bool:
    """Adds rows and leaves out those already handled, dropped or too old. False when the file could not be written."""
    with _lock:
        done, now = load_results(), time.time()
        kept = [r for r in load_requests() if r['id'] not in done and r['id'] not in drop and _fresh(r, now)]
        have = {r['id'] for r in kept} | set(done)
        rows = kept + [dict(r, at=now) for r in new if r['id'] not in have]
        try:
            lw_state.write_json(FILE, {'stamp': uuid.uuid4().hex[:12], 'requests': [_in_file(r) for r in rows[-MAX_ROWS:]]})
        except OSError as e:
            logger.warning(f"Living World: a typed deal could not be handed to the game ({e})")
            return False
        return True


def cancel(request_id: str, player: str, day=-1) -> None:
    """The deal was taken back: a request still waiting goes, and what the game already made of it ends."""
    if request_id:
        _write([{'id': f'x-{request_id}', 'kind': 'cancel', 'target': request_id, 'player': contracts._text(player),
                 'day': contracts._float(day)}], drop={request_id})


def _talk_of(store, day) -> str:
    """The id of the talk a deal agreed on day was typed in; '' when the day is unknown (edited or restored on a page)."""
    return '' if contracts._float(day) < 0 else str(timeline.stamp_now(store).get('talk') or '')


def from_event(store, row: dict, request_id: str, day) -> str:
    """Hands a "deal:" event to the game, agreed on day. The request id, '' when its words make no real deal."""
    npcs, player = row.get('npcs') or [], row.get('player') or ''
    found = parse(row.get('text', ''), player, sole_npc(npcs), names_of(npcs))
    request = build(store, found, npcs, player, day, row.get('minors') or ())
    return request_id if request and _write([dict(request, id=request_id, talk=_talk_of(store, day))]) else ''


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?;])\s+|\n+", str(text or '')) if s.strip()]


def from_command(store, record: dict, player: str, speakers=()) -> list[str]:
    """Hands every sentence of a new Absolute Command that is a debt or contract to the game. The request ids. Never
    raises."""
    try:
        bound = record['npcs']
        here = bound + [s for s in speakers or [] if isinstance(s, dict) and s.get('name')
                        and not any(str(s['name']).lower() == str(n['name']).lower() for n in bound)]
        minors = [s['name'] for s in speakers or [] if isinstance(s, dict) and s.get('name') and contracts._float(s.get('minor'), 0) > 0]
        rows = []
        for i, sentence in enumerate(sentences(record['text'])):
            found = parse(sentence.rstrip(';'), player, sole_npc(bound), [n['name'] for n in here])
            request = build(store, found, here, player, record.get('given'), minors)
            if request:
                rows.append(dict(request, id=f"{record['id']}-{i}", talk=_talk_of(store, record.get('given'))))
        return [r['id'] for r in rows] if rows and _write(rows) else []
    except Exception as e:
        logger.warning(f"Living World: could not read the deals of an absolute command ({e})")
        return []
