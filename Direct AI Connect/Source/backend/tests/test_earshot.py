"""Offline tests: group talks, who hears the player's line (src/conversation/earshot.py), whispers, the event added to
the stored player message and registry.hearing (conversation.py hear_player). earshot.py has no Mantella imports;
the conversation helpers are taken out of conversation.py, so none of Mantella's imports are needed.
Run with a Python 3.11: test_earshot.py <repo Source/backend dir>"""
import ast, importlib.util, logging, re, string, sys
from pathlib import Path
from types import SimpleNamespace as NS

BACKEND = Path(sys.argv[1]).resolve()
FAILS = []
def check(name, cond, detail=''):
    print(('PASS ' if cond else 'FAIL ') + name + (('  -> ' + str(detail)) if not cond else ''))
    if not cond:
        FAILS.append(name)

log = logging.getLogger('earshot-test')
spec = importlib.util.spec_from_file_location('earshot', BACKEND / 'src/conversation/earshot.py')
earshot = importlib.util.module_from_spec(spec); spec.loader.exec_module(earshot)
hears, parse_whisper, hearing, marker = earshot.hears, earshot.parse_whisper, earshot.hearing, earshot.marker

def facts(distance=5.0, los=True, same=True, asleep=False):
    made = {'lw_same_space': same, 'lw_asleep': asleep}
    if same:
        made.update({'lw_distance_m': distance, 'lw_los': los})
    return made

# ---------- hears ----------
check('same cell, 8 m, line of sight: hears', hears(facts(8, los=True)))
check('same cell, 8 m, no line of sight: does not hear', not hears(facts(8, los=False)))
check('2.5 m behind a wall: hears', hears(facts(2.5, los=False)))
check('3.5 m behind a wall: does not hear', not hears(facts(3.5, los=False)))
check('other cell (raw distance meaningless): does not hear', not hears({'lw_same_space': False, 'lw_distance_m': 1.0, 'lw_los': True, 'lw_asleep': False}))
check('other worldspace: does not hear', not hears(facts(same=False)))
check('asleep: does not hear', not hears(facts(1, asleep=True)))
check('12 m: hears, 12.5 m: does not', hears(facts(12)) and not hears(facts(12.5)))
check('whisper 1.5 m: hears', hears(facts(1.5), whisper=True))
check('whisper 3 m: does not hear', not hears(facts(3), whisper=True))
check('whisper 1.5 m behind a wall: hears', hears(facts(1.5, los=False), whisper=True))
check('no facts (older script): hears', hears(None) and hears({}) and hears({'other': 1}))
check('bad distance: hears (unknown)', hears({'lw_same_space': True, 'lw_distance_m': 'x', 'lw_asleep': False}))

# ---------- parse_whisper ----------
names = ['Hulda', 'Skulvar Sable-Hilt', 'Drivers Guild Guard']
check('whisper: "I whisper to Hulda, meet me at night"', parse_whisper('I whisper to Hulda, meet me at night', names) == ('Hulda', 'meet me at night'))
check('whisper: "whisper Hulda: the guard is lying"', parse_whisper('whisper Hulda: the guard is lying', names) == ('Hulda', 'the guard is lying'))
check('whisper: first name alone', parse_whisper('I whisper to Skulvar, keep quiet.', names) == ('Skulvar Sable-Hilt', 'keep quiet.'))
check('whisper: full name', parse_whisper('Whispers to Skulvar Sable-Hilt: not here.', names) == ('Skulvar Sable-Hilt', 'not here.'))
check('whisper: asterisks', parse_whisper('*whispers to Hulda* we leave tonight', names) == ('Hulda', 'we leave tonight'))
check('whisper: case ignored', parse_whisper('i WHISPER to hulda, yes', names) == ('Hulda', 'yes'))
check('whisper: name not in the talk', parse_whisper('I whisper to Lydia, hello', names) is None)
check('whisper: no words after the name', parse_whisper('I whisper to Hulda.', names) is None)
check('not a whisper', parse_whisper('Hulda, what do you whisper about?', names) is None and parse_whisper('', names) is None)

# ---------- hearing + marker ----------
everyone = {'Hulda': facts(3), 'Skulvar Sable-Hilt': facts(6)}
plain = hearing(everyone, None, False)
check('all hear, nobody named: no marker (no tokens)', marker(plain) == '' and plain['not_heard'] == [], plain)
named = hearing(everyone, 'Hulda', False)
check('named addressee: said to, answers first', marker(named) == 'Said to Hulda; Hulda answers first.', marker(named))
upstairs = hearing({'Hulda': facts(3), 'Skulvar Sable-Hilt': facts(same=False), 'Drivers Guild Guard': facts(8, los=False)}, None, False)
check('out of earshot: heard by / did not hear',
      marker(upstairs) == 'Heard by: Hulda. Skulvar Sable-Hilt, Drivers Guild Guard did not hear this.', marker(upstairs))
check('hearing result lists', upstairs['heard_by'] == ['Hulda'] and upstairs['not_heard'] == ['Skulvar Sable-Hilt', 'Drivers Guild Guard'])
nobody = hearing({'Hulda': facts(20)}, None, False)
check('nobody heard', marker(nobody) == 'Hulda did not hear this.', marker(nobody))
whisper = hearing({'Hulda': facts(1.5), 'Skulvar Sable-Hilt': facts(6)}, 'Hulda', True)
check('whisper marker', marker(whisper) == 'Whispered to Hulda; the others heard only that something was whispered.', marker(whisper))
check('whisper: only the addressee heard the words', whisper['heard_by'] == ['Hulda'] and whisper['not_heard'] == ['Skulvar Sable-Hilt'] and whisper['whisper'])
far_whisper = hearing({'Hulda': facts(5), 'Skulvar Sable-Hilt': facts(1)}, 'Hulda', True)
check('whisper too far: the addressee did not hear', marker(far_whisper).endswith('Hulda did not hear this.') and far_whisper['heard_by'] == [], marker(far_whisper))
named_far = hearing({'Hulda': facts(30), 'Skulvar Sable-Hilt': facts(1)}, 'Hulda', False)
check('named but out of earshot: no "answers first"', 'answers first' not in marker(named_far) and 'Hulda did not hear this.' in marker(named_far), marker(named_far))
check('marker format prefixes', earshot.WHISPER_PREFIX == 'Whispered to ' and earshot.SAID_TO_PREFIX == 'Said to '
      and earshot.HEARD_BY_PREFIX == 'Heard by: ' and earshot.NOT_HEARD_SUFFIX == ' did not hear this.')

# a model that has the words of a whisper nobody heard lets somebody repeat them (live, 2026-12-04)
told_words, whisper_reminder = earshot.told_words, earshot.whisper_reminder
check('whisper nobody heard: the model gets no words', told_words('the key is under the barrel.', far_whisper) == '(whispers something to Hulda)')
check('whisper somebody heard: the words', told_words('the guard is lying.', whisper) == 'the guard is lying.')
check('a normal line nobody heard: the words, as before', told_words('Hello?', nobody) == 'Hello?' and told_words('Hello?', None) == 'Hello?')
check('reminder: who alone knows the words', whisper_reminder(['Hulda']) == 'What was whispered to Hulda is known only to Hulda. '
      'The others never repeat it, hint at it or act on it, unless it was said aloud since.', whisper_reminder(['Hulda']))
check('reminder: two whispers', whisper_reminder(['Hulda', 'Lydia']).startswith('What was whispered to Hulda and to Lydia is known '
      'only to the one it was whispered to. '))
check('reminder: none without a whisper', whisper_reminder([]) == '')
hub = BACKEND.parents[2] / 'Integration Hub' / 'server' / 'living_world' / 'earshot_memory.py'
if hub.exists():  # the Hub reads the marker from the events: the reminder is none, and its words for a whisper are the same
    reader = {}
    exec(compile(hub.read_text(encoding='utf-8'), 'earshot_memory.py', 'exec'), reader)
    check('the Hub takes no reminder for a hearing marker', reader['parse'](whisper_reminder(['Hulda'])) is None
          and reader['parse'](whisper_reminder(['Hulda', 'Lydia'])) is None)
    check('the Hub words a whisper the same way', reader['WHISPER_TEXT'].format(name='Hulda') == told_words('x', far_whisper))

# ---------- hear_player (conversation.py) ----------
rel = 'src/conversation/conversation.py'
source = (BACKEND / rel).read_text(encoding='utf-8')
tree = ast.parse(source)
wanted = {'named_addressee', 'hear_player', '_hearing_facts', 'earshot_enabled', '_publish_hearing'}
helpers = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in wanted]
setting = [n for n in tree.body if isinstance(n, ast.Assign) and any(getattr(t, 'id', '') == 'EARSHOT_SETTING' for t in n.targets)]
check('helpers present', {n.name for n in helpers} == wanted and len(setting) == 1)
utils_tree = ast.parse((BACKEND / 'src/utils.py').read_text(encoding='utf-8'))
text_helpers = [n for n in utils_tree.body if isinstance(n, ast.FunctionDef) and n.name in ('clean_text', 'remove_extra_whitespace')]
utils_space = {'re': re, 'string': string}
exec(compile(ast.Module(body=text_helpers, type_ignores=[]), 'src/utils.py', 'exec'), utils_space)

class Registry:
    hearing = 'unset'
REG = Registry()
src = type(sys)('src'); src.__path__ = []
ext = type(sys)('src.extensions'); ext.registry = lambda: REG
sys.modules.update({'src': src, 'src.extensions': ext}); src.extensions = ext
import importlib.util
_spec = importlib.util.spec_from_file_location('annoyances', BACKEND / 'src/conversation/annoyances.py')
annoyances = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(annoyances)
annoyances.DEFAULT_PATH = str(BACKEND / 'tests' / 'no-such-annoyances.json')  # no override file: Mantella's setting
space = {'logger': log, 'utils': NS(clean_text=utils_space['clean_text']), 'hearing': hearing, 'parse_whisper': parse_whisper,
         'told_words': told_words, 'earshot_marker': marker, 'setting_on': annoyances.setting_on}
exec(compile(ast.Module(body=setting + helpers, type_ignores=[]), rel, 'exec'), space)
hear_player, earshot_enabled, publish = space['hear_player'], space['earshot_enabled'], space['_publish_hearing']

npcs = [NS(name='Hulda', custom_character_values=facts(1.5)), NS(name='Skulvar Sable-Hilt', custom_character_values=facts(6)),
        NS(name='Lydia', custom_character_values=facts(same=False))]
heard = hear_player('I whisper to Hulda, the guard is lying.', npcs, True, True)
check('whisper: words without the whisper part', heard['words'] == 'the guard is lying.', heard['words'])
check('whisper: addressee', heard['addressee'] == 'Hulda')
check('whisper: the model gets the words', heard['told'] == 'the guard is lying.', heard)
check('whisper: marker never has the words', 'lying' not in heard['marker'] and heard['marker'].startswith('Whispered to Hulda;'), heard['marker'])
heard = hear_player('I whisper to Skulvar, the key is under the barrel.', npcs, True, True)
check('whisper from too far: the player said the words, the model gets none', heard['words'] == 'the key is under the barrel.'
      and heard['told'] == '(whispers something to Skulvar Sable-Hilt)' and heard['marker'].endswith('Skulvar Sable-Hilt did not hear this.'), heard)
heard = hear_player('Skulvar, how much for a horse?', npcs, True, True)
check('named line: words kept, addressee, Lydia did not hear',
      heard['words'] == 'Skulvar, how much for a horse?' and heard['addressee'] == 'Skulvar Sable-Hilt'
      and heard['marker'] == 'Said to Skulvar Sable-Hilt; Skulvar Sable-Hilt answers first. Heard by: Hulda, Skulvar Sable-Hilt. Lydia did not hear this.', heard)
heard = hear_player('Hello there.', npcs[:2], True, True)
check('everyone heard, nobody named: no marker', heard['marker'] == '' and heard['hearing']['not_heard'] == [], heard)
heard = hear_player('I whisper to Hulda, hi', npcs[:1], False, True)
check('one-to-one talk: no earshot, no whisper parse, addressee as before', heard['marker'] == '' and heard['hearing'] is None
      and heard['words'] == 'I whisper to Hulda, hi' and heard['addressee'] == 'Hulda', heard)
heard = hear_player('I whisper to Hulda, hi', npcs, True, False)
check('setting off: no earshot, no whisper parse', heard['marker'] == '' and heard['hearing'] is None and heard['words'] == 'I whisper to Hulda, hi')
heard = hear_player('Hello.', [NS(name='Hulda', custom_character_values={}), NS(name='Ysolda')], True, True)
check('older script (no facts): everyone hears, no marker', heard['marker'] == '' and heard['hearing']['heard_by'] == ['Hulda', 'Ysolda'], heard)

check('setting read from the config', earshot_enabled(NS(definitions=NS(get_bool_value=lambda key: key == 'group_earshot'))) is True
      and earshot_enabled(NS(definitions=NS(get_bool_value=lambda key: False))) is False)
check('setting unreadable: on', earshot_enabled(NS()) is True)
publish({'addressee': 'Hulda'})
check('registry.hearing published', REG.hearing == {'addressee': 'Hulda'})
ext.registry = lambda: (_ for _ in ()).throw(RuntimeError('boom'))
publish({'x': 1})
check('publish failure never raises', True)

# ---------- wiring in process_player_input ----------
player = source[source.index('def process_player_input'):source.index('def __get_mic_prompt')]
check('message built from the words the model may have', 'UserMessage(self.__context.config, heard[\'told\']' in player)
check('goodbyes are still looked for in the player\'s own words', "text = heard['words']" in player)
cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'Conversation')
method = [n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == '__add_whisper_reminder']
remind = {'whisper_reminder': whisper_reminder, 'UserMessage': object}
exec(compile(ast.fix_missing_locations(ast.Module(body=[ast.ClassDef(name='Conversation', bases=[], keywords=[], body=method, decorator_list=[])],
                                                  type_ignores=[])), rel, 'exec'), remind)
talk = remind['Conversation'].__new__(remind['Conversation'])
talk._Conversation__whispered_to = []
def reminded(line, group=npcs, multiple=True):
    events = []
    talk._Conversation__add_whisper_reminder(NS(add_event=events.extend), hear_player(line, group, multiple, True))
    return events
check('no whisper yet: no reminder', reminded('Hello there.') == [])
check('a whisper nobody heard: nothing to remind of', reminded('I whisper to Skulvar, hide the key.') == [] and reminded('Hello there.') == [])
check('the whisper itself: the one reply that follows it is told too', reminded('I whisper to Hulda, the guard is lying.') == [whisper_reminder(['Hulda'])])
check('each later line: reminded', reminded('Skulvar, what did I tell Hulda?') == [whisper_reminder(['Hulda'])] and len(reminded('Hello.')) == 1)
check('one-to-one again: no reminder', reminded('Hello.', npcs[:1], False) == [])
check('marker added after the game events, before the message is stored',
      player.index('self.update_game_events(new_message)') < player.index("new_message.add_event([heard['marker']])") < player.index('self.__messages.add_message(new_message)'))
check('addressee and registry.hearing set from the result', "self.__addressee = heard['addressee']" in player and "_publish_hearing(heard['hearing'])" in player)
reg_source = (BACKEND / 'src/extensions.py').read_text(encoding='utf-8')
check('Registry.hearing defaults to None', 'self.hearing: dict | None = None' in reg_source)
setup = (BACKEND.parent.parent / 'setup_backend.py').read_text(encoding='utf-8')
check('earshot.py built into the exe', "'src.conversation.earshot': 'src/conversation/earshot.py'" in setup)
defs = (BACKEND / 'src/config/definitions/action_definitions.py').read_text(encoding='utf-8')
cats = (BACKEND / 'src/config/mantella_config_value_definitions_new.py').read_text(encoding='utf-8')
check('setting defined (on by default) and listed', 'ConfigValueBool("group_earshot"' in defs and ', True)' in defs[defs.index('"group_earshot"'):defs.index('"group_earshot"') + 200]
      and 'get_group_earshot_config_value()' in cats)
psc = (BACKEND.parent.parent / 'Scripts/Source/MantellaConversation.psc').read_text(encoding='utf-8')
update = psc[psc.index('Function UpdateHearing()'):psc.index('int function buildActorSetting')]
check('Papyrus sends every fact key', all(f'"{k}"' in update for k in ('lw_same_space', 'lw_distance_m', 'lw_los', 'lw_asleep')))
check('Papyrus: hearing updated on each player line and at the start',
      psc.count('UpdateHearing()') >= 3 and psc.index('UpdateHearing()', psc.index('function sendRequestForPlayerInput')) < psc.index('mConsts.KEY_ACTORS, _actorHandles)', psc.index('function sendRequestForPlayerInput')))

# ---------- start key: teammates the group picker skipped (MantellaRepository.OnKeyDown) ----------
team = psc[psc.index('Function AddTeammatesInEarshot()'):psc.index('Function UpdateHearing()')]
check('teammates: only teammates not yet in the talk, awake, within the radiant distance, at most 3',
      all(part in team for part in ('IsPlayerTeammate()', '!Participants.HasForm(candidate)', '!candidate.IsDead()',
                                    'GetSleepState() != 3', 'repository.radiantDistance', 'added < 3', 'AddActors(teammate)')))
repo = (BACKEND.parent.parent / 'Scripts/Source/MantellaRepository.psc').read_text(encoding='utf-8')
key = repo[repo.index('if KeyCode == MantellaStartHotkey'):repo.index('elseIf KeyCode == MantellaVoiceInputHotkey')]
check('start key: teammates join only a new group talk this key started (flag set before the start, cleared if none)',
      key.index('bool wasRunning') < key.index('teammatesJoinOnStart = true') < key.index('ListenerScript.StartGroupConversation()')
      < key.index('teammatesJoinOnStart = false')
      and 'if groupTalk && !wasRunning && !groupTalk.IsRunning()' in key and 'AddTeammatesInEarshot' not in key)
check('the flag is kept on MantellaRepository: starting the conversation quest resets that script\'s own variables',
      'bool property teammatesJoinOnStart = false auto hidden' in repo and '_teammatesJoinOnStart' not in psc)
started = psc[psc.index('if(nextAction == mConsts.KEY_REPLYTTYPE_STARTCONVERSATIONCOMPLETED)'):psc.index('elseIf(nextAction == mConsts.KEY_REPLYTYPE_NPCTALK)')]
check('start confirmed: teammates added once, only when the exe says "lw_group_followers" (missing = yes)',
      started.index('if repository.teammatesJoinOnStart') < started.index('repository.teammatesJoinOnStart = false')
      < started.index('if SKSE_HTTP.getBool(handle, "lw_group_followers", true)') < started.index('AddTeammatesInEarshot()')
      and started.index('AddTeammatesInEarshot()') < started.index('RequestContinueConversation()'))
cleanup = psc[psc.index('Function CleanupConversation()'):psc.index('Function CleanupConversation()') + 200]
check('talk end clears the flag', 'repository.teammatesJoinOnStart = false' in cleanup)
check('start key: crosshair path unchanged', 'MantellaSpell.cast(PlayerRef, targetRef)' in key)

print('RESULT: ' + ('ALL PASS' if not FAILS else f'{len(FAILS)} FAILED: {FAILS}'))
sys.exit(1 if FAILS else 0)
