"""Offline tests for the Quests line list (server/lw_quests/quests.py) and the refresh in MLWQ_Main.psc.
Run with a Python 3.11: test_quests.py <Quests server dir>"""
import json, os, re, sys, tempfile, time
from pathlib import Path

SERVER = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / 'server'
sys.path.insert(0, str(SERVER))
from lw_quests import quests
import lw_quests

FAILS = []
def check(name, cond, detail=''):
    print(('PASS ' if cond else 'FAIL ') + name + (('  -> ' + str(detail)) if not cond else ''))
    if not cond:
        FAILS.append(name)

NOW = 1_800_000_000.0  # fixed clock: nothing depends on the real time


def row(n, prompt, response='', kind='quest', quest='The Golden Claw'):
    return {'n': n, 'prompt': prompt, 'response': response, 'kind': kind, 'quest_name': quest}


def channel(tmp, speakers, npcs, lines):
    """Writes conversation.json, npc files and quest_lines.json the way the game does."""
    os.makedirs(os.path.join(tmp, 'npc'), exist_ok=True)
    with open(os.path.join(tmp, 'conversation.json'), 'w') as f:
        json.dump({'stringList': {'speakers': speakers}}, f)
    for base, values in npcs.items():
        with open(os.path.join(tmp, 'npc', base + '.json'), 'w') as f:
            json.dump({'int': {k: v for k, v in values.items() if isinstance(v, int)},
                       'string': {k: v for k, v in values.items() if isinstance(v, str)}}, f)
    with open(os.path.join(tmp, 'quest_lines.json'), 'w') as f:
        json.dump({'npcs': {base: {'name': base, 'time': stamp, 'lines': rows} for base, (stamp, rows) in lines.items()}}, f)


PEOPLE = [{'base_id': '01A66F', 'name': 'Lucan', 'minor': 0, 'mlwq_lines': 1},
          {'base_id': '013BB9', 'name': 'Camilla', 'minor': 0, 'mlwq_lines': 1}]
ENTRIES = {'01A66F': {'time': NOW, 'lines': [row(1, 'I will get the claw back.', 'Thank you!')]},
           '013BB9': {'time': NOW, 'lines': [row(1, 'Shall we go?', kind='other', quest='')]}}

# --- npc_blocks / block: unchanged rules -----------------------------------------------------------------------------
blocks = quests.npc_blocks(PEOPLE, ENTRIES, NOW)
check('one block per NPC with lines', set(blocks) == {'01A66F', '013BB9'}, blocks)
check('block names the NPC and the line', 'Dialogue lines Lucan' in blocks['01A66F'][1] and '1. Player: "I will get the claw back."' in blocks['01A66F'][1])
check('block() joins every NPC', quests.block(PEOPLE, ENTRIES, NOW).count('Dialogue lines') == 2)
child = [dict(PEOPLE[0], minor=1)]
check('never a child', quests.npc_blocks(child, ENTRIES, NOW) == {})
closed = [dict(PEOPLE[0], mlwq_lines=0)]
check('no block while the npc file says no lines', quests.npc_blocks(closed, ENTRIES, NOW) == {})
check('an hour-old list is left out', quests.npc_blocks(PEOPLE[:1], {'01A66F': dict(ENTRIES['01A66F'], time=NOW - 3601)}, NOW) == {})

# --- markers -----------------------------------------------------------------------------------------------------------
check('marker found', quests.is_marker("Lucan Valerius's dialogue lines may have changed."))
check('marker with spaces found', quests.is_marker("  Lucan's dialogue lines may have changed. "))
check('a normal event is no marker', not quests.is_marker('Lucan went through the dialogue line "x" with Hero; the game carried it out.'))
check('a non-string is no marker', not quests.is_marker(None) and not quests.is_marker(5))
psc = (SERVER.parent / 'Source' / 'Scripts' / 'MLWQ_Main.psc').read_text(encoding='utf-8')
check('the script sends the same marker text', f'"{quests.MARKER_SUFFIX}"' in psc)

# --- changed_events: once per change ---------------------------------------------------------------------------------
stored = {}
first = quests.changed_events(PEOPLE, blocks, stored)
check('first time: both lists go in', len(first) == 2 and set(stored) == {'01A66F', '013BB9'}, first)
check('same lists again: nothing', quests.changed_events(PEOPLE, blocks, stored) == [])
moved = dict(blocks)
moved['01A66F'] = ('Lucan', blocks['01A66F'][1].replace('I will get the claw back.', 'Here is your claw.'))
again = quests.changed_events(PEOPLE, moved, stored)
check('one list changed: only that one goes in', again == [moved['01A66F'][1]], again)
gone = {'01A66F': moved['01A66F']}
none_left = quests.changed_events(PEOPLE, gone, stored)
check('lines gone: one short line', none_left == ['Camilla has no dialogue lines to use now.'], none_left)
check('lines gone told once', quests.changed_events(PEOPLE, gone, stored) == [])
back = quests.changed_events(PEOPLE, blocks, stored)
check('lines back: sent again', blocks['013BB9'][1] in back)
left = quests.changed_events(PEOPLE[:1], {'01A66F': blocks['01A66F']}, stored)
check('NPC who left the talk: forgotten, no line', left == [] and '013BB9' not in stored, (left, stored))
check('empty talk: nothing', quests.changed_events([], {}, {}) == [])

# --- hooks against a real channel folder -----------------------------------------------------------------------------
with tempfile.TemporaryDirectory() as tmp:
    channel(tmp, ['01A66F', '013BB9'],
            {'01A66F': {'name': 'Lucan', 'mlwq_lines': 1}, '013BB9': {'name': 'Camilla', 'mlwq_lines': 1}},
            {'01A66F': (NOW, [row(1, 'I will get the claw back.')]), '013BB9': (NOW, [row(1, 'Shall we go?', kind='other')])})
    real_speakers, real_lines, real_time = quests.speakers, quests.load_lines, quests.time.time
    quests.speakers = lambda: real_speakers(tmp)
    quests.load_lines = lambda: real_lines(tmp)
    quests.time.time = lambda: NOW
    try:
        quests._stored.clear()
        marker = "Lucan's dialogue lines may have changed."
        events = quests.dialogue_events(['Hero picked up a sword.', marker], {'is_first': True})
        check('hook: marker dropped, other events kept first', events[0] == 'Hero picked up a sword.' and marker not in events, events)
        check('hook: both lists added at the end', len(events) == 3 and all(e.startswith('Dialogue lines') for e in events[1:]), events)
        later = quests.dialogue_events([marker, "Camilla's dialogue lines may have changed."], {'is_first': False})
        check('hook: unchanged lists, only markers -> empty', later == [], later)
        new_talk = quests.dialogue_events([marker], {'is_first': True})
        check('hook: a new talk sends the lists again', len(new_talk) == 2, new_talk)

        # what Mantella sends: each event in asterisks, whitespace collapsed, after the user text
        stored_message = re.sub(r'\s+', ' ', ''.join(f'*{e}*\n' for e in events) + 'Hero: Hello.').strip()
        history = [{'role': 'system', 'content': 'You are Lucan.'}, {'role': 'user', 'content': stored_message},
                   {'role': 'assistant', 'content': 'Lucan: Welcome.'}, {'role': 'user', 'content': 'Any news?'}]
        check('extra text: nothing when the history holds the lists', quests.extra_user_text({'messages': history}) == '')
        parts = [{'role': 'user', 'content': [{'type': 'text', 'text': stored_message}, {'type': 'image_url'}]}]
        check('extra text: content parts read too', quests.extra_user_text({'messages': parts}) == '')
        trimmed = [history[0], history[3]]
        missing = quests.extra_user_text({'messages': trimmed})
        check('extra text: lists missing from the history are added', missing.count('Dialogue lines') == 2, missing)
        half = [{'role': 'user', 'content': re.sub(r'\s+', ' ', events[1])}]
        one = quests.extra_user_text({'messages': half})
        check('extra text: only the missing list', one.count('Dialogue lines') == 1 and 'Camilla' in one.split('could say')[0], one)
        check('extra text: no ctx -> every list (as before)', quests.extra_user_text(None).count('Dialogue lines') == 2)
        check('extra text: odd messages value -> every list', quests.extra_user_text({'messages': 'x'}).count('Dialogue lines') == 2)

        # registered wrappers never raise
        quests.load_lines = lambda: (_ for _ in ()).throw(RuntimeError('boom'))
        safe = lw_quests._dialogue_events(['Hero waved.', marker], {'is_first': False})
        check('wrapper: on failure, markers still dropped', safe == ['Hero waved.'], safe)
        check('wrapper: extra text failure -> empty', lw_quests._extra_user_text({'messages': []}) == '')
    finally:
        quests.speakers, quests.load_lines, quests.time.time = real_speakers, real_lines, real_time
        quests._stored.clear()


class FakeApi:
    def __init__(self):
        self.hooks = {}

    def on(self, hook, fn):
        self.hooks[hook] = fn

api = FakeApi()
lw_quests.register(api)
check('register: both hooks', set(api.hooks) == {'dialogue_events', 'extra_user_text'}, api.hooks)

# --- MLWQ_Main.psc: every NPC in the talk gets a fresh list (static) -------------------------------------------------
check('script: no single lastFired slot any more', 'lastFired' not in psc)
check('script: fired NPCs queued without duplicates', 'StorageUtil.FormListAdd(self, PENDING, akNpc, false)' in psc)
on_update = psc[psc.index('Event OnUpdate()'):psc.index('EndEvent', psc.index('Event OnUpdate()'))]
check('script: OnUpdate refreshes the whole talk, then the queue, then clears it',
      on_update.index('RefreshTalk()') < on_update.index('FormListGet') < on_update.index('FormListClear'), on_update)
talk = psc[psc.index('Function RefreshTalk()'):psc.index('EndFunction', psc.index('Function RefreshTalk()'))]
check('script: talk loop skips the player and takes each NPC off the queue',
      'npc != PlayerRef' in talk and 'FormListRemove(self, PENDING, npc, true)' in talk and 'Refresh(npc)' in talk, talk)
check('script: marker only when there are lines or facts, or were before', 'If count > 0 || facts > 0 || hadAny' in psc)

# --- idea 124: Persuade, Intimidate and Bribe lines ------------------------------------------------------------------
speech_rows = [dict(row(1, '(Persuade) Surely you can make an exception.', 'Fine, go on in.'), speech='persuade', id='0001A2B3'),
               dict(row(2, '(Bribe) Maybe this will help.', 'Well, all right.'), speech='bribe', player_gold=350),
               dict(row(3, '(Intimidate) Move or I move you.'), speech='intimidate'),
               dict(row(4, 'Anything else?'), speech='nonsense', player_gold=5)]
speech_lines = quests.lines_for({'time': NOW, 'lines': speech_rows}, NOW)
texts = [quests._line_text(line, 'Guard') for line in speech_lines]
check('persuade line says Speech decides', 'Speech check: the player has to talk them round' in texts[0], texts[0])
check('bribe line takes the gold and shows what the player holds', 'takes the gold' in texts[1] and 'holds 350 gold' in texts[1], texts[1])
check('intimidate line noted', 'has to threaten them' in texts[2], texts[2])
check('unknown speech value and gold ignored', 'Speech' not in texts[3] and 'gold' not in texts[3], texts[3])
no_gold = quests.lines_for({'time': NOW, 'lines': [dict(row(1, '(Bribe) Here.'), speech='bribe')]}, NOW)
check('bribe without a gold count still noted', 'holds' not in quests._line_text(no_gold[0], 'Guard') and 'bribe' in quests._line_text(no_gold[0], 'Guard'))

# --- idea 15: declined offers ------------------------------------------------------------------------------------------
check('declined ids parsed and padded', quests._id_set('1A2B3, 0002C4D5,zz,') == frozenset({'0001A2B3', '0002C4D5'}))
check('declined ids: not a string -> none', quests._id_set(None) == frozenset() and quests._id_set(5) == frozenset())
marked = quests._line_text(speech_lines[0], 'Guard', frozenset({'0001A2B3'}))
check('declined line marked for the day', quests.DECLINED_NOTE in marked, marked)
check('other lines not marked', quests.DECLINED_NOTE not in quests._line_text(speech_lines[1], 'Guard', frozenset({'0001A2B3'})))
person = dict(PEOPLE[0], declined=frozenset({'0001A2B3'}))
declined_block = quests.npc_blocks([person], {'01A66F': {'time': NOW, 'lines': speech_rows[:1]}}, NOW)['01A66F'][1]
check('declined mark reaches the block (so the list counts as changed)', quests.DECLINED_NOTE in declined_block)
check('script: No in the Yes/No box is remembered', 'RememberDeclined(akNpc, info)' in psc)
check('script: declined ids written to the npc file', 'JsonUtil.SetStringValue(path, "mlwq_declined", DeclinedList(akNpc))' in psc)
check('script: cool-down is one game day', 'float Property DECLINE_DAYS = 1.0' in psc)
declined_fn = psc[psc.index('string Function DeclinedList'):psc.index('EndFunction', psc.index('string Function DeclinedList'))]
check('script: old Nos dropped from both lists', 'ForgetDeclined(akNpc, i)' in declined_fn and '< oldest' in declined_fn)

# --- ideas 100, 162, 29: journal facts ---------------------------------------------------------------------------------
facts_entry = {'time': NOW, 'lines': [], 'objectives': [
    {'role': 'target', 'quest_name': 'Dragon Rising', 'objective': 'Return to Farengar'},
    {'role': 'companion', 'quest_name': 'Bloodline', 'objective': 'Take Serana home'},
    {'role': 'follower', 'quest_name': 'The Golden Claw', 'objective': 'Retrieve the Golden Claw'},
    {'role': 'spoiler', 'quest_name': 'X', 'objective': 'hidden'},
    {'role': 'target', 'quest_name': '', 'objective': 'no quest name'}]}
facts = quests.facts_for(facts_entry, NOW)
check('facts: three good ones kept, odd roles and empty names left out', [f['role'] for f in facts] == ['target', 'companion', 'follower'], facts)
check('facts: stale entry -> none', quests.facts_for(dict(facts_entry, time=NOW - 7200), NOW) == [])
check('facts: not a list -> none', quests.facts_for({'time': NOW, 'objectives': 'x'}, NOW) == [])
no_lines = dict(PEOPLE[0], mlwq_lines=0)
fact_block = quests.npc_blocks([no_lines], {'01A66F': facts_entry}, NOW)
text = fact_block.get('01A66F', ('', ''))[1]
check('facts shown even with no lines (no action needed)', 'Return to Farengar' in text and 'Dialogue lines' not in text, text)
check('target fact names the NPC', 'which leads to Lucan' in text)
check('companion and follower facts are quiet', text.count('no need to remind the player') == 2, text)
check('facts never for a child', quests.npc_blocks([dict(no_lines, minor=1)], {'01A66F': facts_entry}, NOW) == {})
both = quests.npc_blocks([PEOPLE[0]], {'01A66F': dict(facts_entry, lines=[row(1, 'I have news.')])}, NOW)['01A66F'][1]
check('facts first, then the numbered lines', both.index('Return to Farengar') < both.index('Dialogue lines'), both)
stored = {'01A66F': ('Lucan', text)}
check('facts gone: no "no dialogue lines" line for an NPC who never had lines',
      quests.changed_events([PEOPLE[0]], {}, stored) == [] and stored['01A66F'][1] == '')
check('script: fact count read and kept in the npc file', 'facts = MLWQ_Native.FactCount(akNpc)' in psc and '"mlwq_facts"' in psc)
native = (SERVER.parent / 'Source' / 'Scripts' / 'MLWQ_Native.psc').read_text(encoding='utf-8')
check('natives declared', 'int Function FactCount(Actor akNpc) global native' in native and 'string[] Function TakeOutcome() global native' in native)
cpp = (SERVER.parent / 'plugin' / 'src' / 'Lines.cpp').read_text(encoding='utf-8')
check('plugin registers the natives', '"FactCount", "MLWQ_Native"' in cpp and '"TakeOutcome", "MLWQ_Native"' in cpp)
check('plugin: journal facts switch read', 'GlobalOn("MLWQ_JournalFacts", true)' in cpp)
records = (SERVER.parent / 'tools' / 'make_records.py').read_text(encoding='utf-8')
check('records: MLWQ_JournalFacts global in the ESL range', "('000813', 'MLWQ_JournalFacts', 1)" in records)
facts_cpp = (SERVER.parent / 'plugin' / 'src' / 'QuestFacts.cpp').read_text(encoding='utf-8')
check('plugin: role names match the Python roles', all(f'"{role}"' in facts_cpp for role in quests.FACT_TEXT))
check('plugin: shown objectives only', 'QUEST_OBJECTIVE_STATE::kDisplayed' in facts_cpp)
check('plugin: follower objective switch read and passed in', 'QuestFacts::For(a_npc, GlobalOn("MLWQ_FollowerObjective", true))' in cpp)
check('plugin: follower objective switch gates only the tracked objective',
      'if (a_followerObjective && a_npc->IsPlayerTeammate()' in facts_cpp and facts_cpp.count('a_followerObjective') == 2)
check('records: MLWQ_FollowerObjective global at 0x816, on by default', "('000816', 'MLWQ_FollowerObjective', 1)" in records)
check('script: follower objective property and report', 'GlobalVariable Property MLWQ_FollowerObjective Auto' in psc
      and 'MLWQ_FollowerObjective.GetValueInt()' in psc)
quest_yaml = next((SERVER.parent / 'esp' / 'Quests').glob('MLWQ_QuestMain*.yaml')).read_text(encoding='utf-8')
check('esp: the quest fills MLWQ_FollowerObjective', 'Name: MLWQ_FollowerObjective\n      Object: 000816:' in quest_yaml)

# --- idea 47: line outcome read-back -----------------------------------------------------------------------------------
check('plugin: watch starts when a line fires', 'Outcome::Watch();' in cpp)
on_update = psc[psc.index('Event OnUpdate()'):psc.index('EndEvent', psc.index('Event OnUpdate()'))]
check('script: outcome told before the lists are made again', on_update.index('SendOutcome()') < on_update.index('RefreshTalk()'))
outcome = psc[psc.index('Function SendOutcome()'):psc.index('EndFunction', psc.index('Function SendOutcome()'))]
check('script: nothing said when nothing moved', 'moved[0] == "" && moved[1] == ""' in outcome and 'Return' in outcome)
check('script: waits for the end fragment (runs at 1 s)', 'float Property AFTER_LINE = 3.0' in psc and 'RegisterForSingleUpdate(AFTER_LINE)' in psc)

# --- idea 125: guild secret lines only in private ----------------------------------------------------------------------
guild_rows = [dict(row(1, 'I need a fence.', kind='quest', quest='Taking Care of Business'), overheard_by='Whiterun Guard'),
              dict(row(2, 'Any work?', kind='other', quest=''))]
guild_entry = {'time': NOW, 'lines': guild_rows}
guild_text = quests.npc_blocks([PEOPLE[0]], {'01A66F': guild_entry}, NOW)['01A66F'][1]
check('guild line held back while an outsider could overhear', 'I need a fence.' not in guild_text and 'Whiterun Guard is close enough to overhear' in guild_text, guild_text)
check('other lines keep their numbers', '2. Player: "Any work?"' in guild_text, guild_text)
private = quests.npc_blocks([PEOPLE[0]], {'01A66F': {'time': NOW, 'lines': [dict(guild_rows[0], overheard_by='')]}}, NOW)['01A66F'][1]
check('guild line shown in private', 'I need a fence.' in private and 'overhear' not in private, private)
only_secret = quests.npc_blocks([PEOPLE[0]], {'01A66F': {'time': NOW, 'lines': guild_rows[:1]}}, NOW)['01A66F'][1]
check('only secret lines: just the note, no empty list head', 'Dialogue lines' not in only_secret and 'overhear' in only_secret, only_secret)
check('plugin: guild factions and switch', '0x00029DA9' in cpp and '0x0001BDB3' in cpp and 'GlobalOn("MLWQ_PrivateGuild", true)' in cpp)
check('plugin: the party is trusted, sleepers cannot hear', 'IsPlayerTeammate()' in cpp and 'kIsSleeping' in cpp)
check('records: MLWQ_PrivateGuild global', "('000814', 'MLWQ_PrivateGuild', 1)" in records)

# --- idea 101: the quest greeting, once per quest stage per NPC ---------------------------------------------------------
greet_entry = {'time': NOW, 'lines': [], 'greeting': {'id': '0003a1b2', 'quest_name': 'The Golden Claw', 'text': 'Any luck finding my claw?'}}
check('greeting read', quests.greeting_for(greet_entry, NOW) == {'id': '0003A1B2', 'quest': 'The Golden Claw', 'text': 'Any luck finding my claw?'})
check('greeting: missing parts -> none', quests.greeting_for({'time': NOW, 'greeting': {'id': '1', 'text': 'x'}}, NOW) == {})
check('greeting: stale -> none', quests.greeting_for(dict(greet_entry, time=NOW - 7200), NOW) == {})
lucan_nolines = dict(PEOPLE[0], mlwq_lines=0)
g_text = quests.npc_blocks([lucan_nolines], {'01A66F': greet_entry}, NOW).get('01A66F', ('', ''))[1]
check('greeting shown when not told before', 'greet the player with: "Any luck finding my claw?"' in g_text, g_text)
check('greeting hidden when told before', quests.npc_blocks([lucan_nolines], {'01A66F': greet_entry}, NOW, {'01A66F': '0003A1B2'}) == {})
check('a new stage (new greeting id) is shown again',
      '01A66F' in quests.npc_blocks([lucan_nolines], {'01A66F': greet_entry}, NOW, {'01A66F': '00000001'}))
with tempfile.TemporaryDirectory() as tmp:
    saved = {}
    talk_entry = dict(greet_entry, player='Vega', game_day=12.5)
    real = (quests.speakers, quests.load_lines, quests.load_told, quests.save_told, quests.time.time)
    quests.speakers = lambda: [lucan_nolines]
    quests.load_lines = lambda: {'01A66F': talk_entry}
    quests.load_told = lambda: dict(saved)
    quests.save_told = lambda told: saved.update(told)
    quests.time.time = lambda: NOW
    try:
        quests._stored.clear(); quests._greeted_this_talk.clear()
        first_talk = quests.dialogue_events(["Lucan's dialogue lines may have changed."], {'is_first': True})
        check('hook: greeting goes in once and is saved as told', len(first_talk) == 1 
              and saved == {'vega': {'01A66F': {'id': '0003A1B2', 'day': 12.5}}}, (first_talk, saved))
        same_talk = quests.dialogue_events(["Lucan's dialogue lines may have changed."], {'is_first': False})
        check('hook: same talk -> not resent, not dropped as "gone"', same_talk == [], same_talk)
        stored_msg = [{'role': 'user', 'content': re.sub(r'\s+', ' ', first_talk[0])}]
        check('extra text: the same talk still counts it as present', quests.extra_user_text({'messages': stored_msg}) == '')
        next_talk = quests.dialogue_events(["Lucan's dialogue lines may have changed."], {'is_first': True})
        check('hook: a later talk does not repeat the greeting', next_talk == [], next_talk)
        check('extra text: a later talk does not add it either', quests.extra_user_text({'messages': []}) == '')

        def talk_of(**changes):
            talk_entry.update(changes)
            return quests.dialogue_events([], {'is_first': True})
        check('hook: another character is greeted too', len(talk_of(player='Nyri', game_day=3.0)) == 1 and set(saved) == {'vega', 'nyri'}, saved)
        check('hook: ...and the first one still not again', talk_of(player='Vega', game_day=14.0) == [])
        check('hook: a save from before the greeting gets it', len(talk_of(game_day=12.25)) == 1
              and saved['vega']['01A66F']['day'] == 12.25, saved)
        check('hook: ...once', talk_of(game_day=12.3) == [])
        check('hook: no game day known at all: what was told stays told', talk_of(game_day=-1.0) == [])
    finally:
        quests.speakers, quests.load_lines, quests.load_told, quests.save_told, quests.time.time = real
        quests._stored.clear(); quests._greeted_this_talk.clear()
with tempfile.TemporaryDirectory() as tmp:
    told_rows = {'vega': {'01A66F': {'id': '0003A1B2', 'day': 12.5}}}
    quests.save_told(told_rows, tmp)
    check('told file round trip', quests.load_told(tmp) == told_rows)
    vega_later, vega_before = dict(greet_entry, player='Vega', game_day=20.0), dict(greet_entry, player='Vega', game_day=2.0)
    check('told: this character, not before it was told', quests.told_ids(told_rows, {'01A66F': vega_later}) == {'01A66F': '0003A1B2'}
          and quests.told_ids(told_rows, {'01A66F': vega_before}) == {}
          and quests.told_ids(told_rows, {'01A66F': dict(vega_later, player='Nyri')}) == {})
    no_day = {'01A66F': dict(vega_later, game_day=-1.0)}
    check("told: without the plugin's game day the talk's whole day decides", quests.told_ids(told_rows, no_day, 12) != {}
          and quests.told_ids(told_rows, no_day, 11) == {} and quests.told_ids(told_rows, no_day, -1) != {})
    Path(tmp, 'conversation.json').write_text('{"int": {"Day": 12}}', encoding='utf-8')
    check("the talk's day read in any case", quests.load_today(tmp) == 12 and quests.load_today(os.path.join(tmp, 'nope')) == -1)
    # the file of version 1.0: {base id: greeting id}, no player and no day
    Path(tmp, quests.GREETINGS_FILE).write_text('{"01a66f": "0003a1b2", "0BAD": 4}', encoding='utf-8')
    old_file = quests.load_told(tmp)
    check('old told file: goes to the first character seen, once', quests.adopt_old_rows(old_file, {'01A66F': dict(greet_entry)}) is False
          and quests.adopt_old_rows(old_file, {'01A66F': vega_before}) is True
          and old_file == {'vega': {'01A66F': {'id': '0003A1B2', 'day': -1}}}
          and quests.adopt_old_rows(old_file, {'01A66F': dict(vega_later, player='Nyri')}) is False, old_file)
    check('...and counts for that character in every save', quests.told_ids(old_file, {'01A66F': vega_before}) == {'01A66F': '0003A1B2'})
    check('told file missing -> empty', quests.load_told(os.path.join(tmp, 'nope')) == {})
check('plugin: Hello topics of running journal quests only, behind a switch',
      'Subtype::kHello' in cpp and 'GlobalOn("MLWQ_GreetingFollowUp", true)' in cpp and 'QUEST_DATA::Type::kNone' in cpp)
check('records: MLWQ_GreetingFollowUp global', "('000815', 'MLWQ_GreetingFollowUp', 1)" in records)

# --- idea 174: quest roles kept at completion -------------------------------------------------------------------------
role_entry = {'time': NOW, 'lines': [], 'game_day': 120.4, 'player': 'Vega'}
roles = [{'quest_name': 'The Golden Claw', 'role': 'QuestGiverAlias', 'day': 118.9, 'player': 'Vega'},
         {'quest_name': 'Old Quest', 'role': 'Victim', 'day': 80.0, 'player': 'Vega'},
         {'quest_name': 'Other Save', 'role': 'Victim', 'day': 119.0, 'player': 'Nyri'},
         {'quest_name': 'Future', 'role': 'Victim', 'day': 130.0, 'player': 'Vega'},
         {'quest_name': 'Own Name', 'role': 'LucanAlias', 'day': 120.0, 'player': 'Vega'}]
told_roles = quests.roles_for(roles, role_entry, 'Lucan Valerius')
check('role kept with its alias as words and the day', told_roles[0] == 'Lucan Valerius was part of The Golden Claw (as the quest giver), which the player completed yesterday.', told_roles)
check('older than 30 days, another character, a later day (older save): left out', len(told_roles) == 2, told_roles)
check('alias that is just the NPC name: no "(as ...)"', told_roles[1] == 'Lucan Valerius was part of Own Name, which the player completed earlier today.', told_roles)
check('roles off (game day -1) -> none', quests.roles_for(roles, dict(role_entry, game_day=-1.0), 'Lucan') == [])
check('roles not a list -> none', quests.roles_for('x', role_entry, 'Lucan') == [])
check('days ago wording', quests._when(5.7) == '5 days ago')
role_block = quests.npc_blocks([dict(PEOPLE[0], mlwq_lines=0)], {'01A66F': role_entry}, NOW, roles={'01A66F': roles})
check('roles reach the block without lines', 'was part of The Golden Claw' in role_block.get('01A66F', ('', ''))[1], role_block)

# --- the module off: the plugin's files keep the last list for an hour ---------------------------------------------------
left_over = dict(facts_entry, lines=[row(1, 'I have news.')], greeting=greet_entry['greeting'], game_day=120.4, player='Vega')
off_block = quests.npc_blocks([dict(PEOPLE[0], mlwq_lines=0, mlwq_off=1)], {'01A66F': left_over}, NOW, roles={'01A66F': roles})
check('module off: no facts, greeting, roles or lines from the last list', off_block == {}, off_block)
with tempfile.TemporaryDirectory() as tmp:
    os.makedirs(os.path.join(tmp, 'npc'))
    with open(os.path.join(tmp, 'conversation.json'), 'w') as f:
        json.dump({'stringList': {'speakers': ['01A66F', '013BB9']}}, f)
    for base, ints in (('01A66F', {'mlwq_off': 1}), ('013BB9', {})):
        with open(os.path.join(tmp, 'npc', base + '.json'), 'w') as f:
            json.dump({'int': ints, 'string': {'name': base}}, f)
    check('module off: read from the npc file, missing = on', [p['mlwq_off'] for p in quests.speakers(tmp)] == [1, 0])
refresh = psc[psc.index('int Function Refresh('):psc.index('EndFunction', psc.index('int Function Refresh('))]
check('script: every look at an NPC says whether the module is off',
      'JsonUtil.SetIntValue(path, "mlwq_off", (MLWQ_On.GetValueInt() != 1) as int)' in refresh, refresh)
with tempfile.TemporaryDirectory() as tmp:
    with open(os.path.join(tmp, 'quest_roles.json'), 'w') as f:
        json.dump({'npcs': {'01a66f': roles, 'bad': 'x'}}, f)
    check('roles file read, ids upper case, bad rows dropped', set(quests.load_roles(tmp)) == {'01A66F'})
    check('roles file missing -> empty', quests.load_roles(os.path.join(tmp, 'none')) == {})
roles_cpp = (SERVER.parent / 'plugin' / 'src' / 'Roles.cpp').read_text(encoding='utf-8')
check('plugin: story quests only (no radiant Miscellaneous, no untyped), unique NPCs only',
      'T::kMiscellaneous' in roles_cpp and 'T::kNone' in roles_cpp and 'IsUnique()' in roles_cpp)
check('plugin: kept 2 per NPC, 30 days', 'kMaxPerNpc = 2' in roles_cpp and 'kMaxDays = 30.0' in roles_cpp)
check('plugin: roles behind the journal facts switch', 'GlobalOn("MLWQ_JournalFacts", true) ? Roles::GameDay() : -1.0' in cpp)

print(f'\n{len(FAILS)} failed' if FAILS else '\nall passed')
sys.exit(1 if FAILS else 0)
