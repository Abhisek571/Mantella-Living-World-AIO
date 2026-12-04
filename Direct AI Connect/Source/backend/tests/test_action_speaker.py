"""Offline tests: in group talks each action names the NPC who does it. The "speaker" argument offered on every tool
(function_manager.generate_context_aware_tools), taken out of the arguments and checked (parse_function_calls), the
fallback when the model leaves it out (conversation.py fill_action_speakers, named_addressee) and the check_actions
extension hook (checked_actions). function_manager is loaded with fake Mantella modules; the conversation helpers are
taken out of conversation.py, so none of Mantella's imports are needed.
Run with a Python 3.11: test_action_speaker.py <repo Source/backend dir>"""
import ast, importlib.util, json, logging, sys, types
from pathlib import Path
from types import SimpleNamespace as NS

BACKEND = Path(sys.argv[1]).resolve()
UPSTREAM = BACKEND.parent / 'upstream'

FAILS = []
def check(name, cond, detail=''):
    print(('PASS ' if cond else 'FAIL ') + name + (('  -> ' + str(detail)) if not cond else ''))
    if not cond:
        FAILS.append(name)

records = []
class Collect(logging.Handler):
    def emit(self, record):
        records.append(record.getMessage())
log = logging.getLogger('action-speaker-test'); log.addHandler(Collect()); log.setLevel(logging.DEBUG)

def module(name, **attrs):
    made = types.ModuleType(name)
    made.__path__ = []
    made.__dict__.update(attrs)
    sys.modules[name] = made
    return made

src = module('src'); utils = module('src.utils', get_logger=lambda: log)
src.utils = utils
module('openai'); module('openai.types'); module('openai.types.chat', ChatCompletionMessageToolCall=dict)
module('src.characters_manager', Characters=object)
module('src.conversation'); module('src.conversation.action', Action=object)
module('src.games'); module('src.games.gameable', Gameable=object)
module('src.actions')

def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    loaded = importlib.util.module_from_spec(spec); spec.loader.exec_module(loaded)
    return loaded

fm = load(BACKEND / 'src/actions/function_manager.py', 'src.actions.function_manager')
stock = load(UPSTREAM / 'src/actions/function_manager.py', 'stock_function_manager')
FM, StockFM = fm.FunctionManager, stock.FunctionManager

ACTIONS = {
    'mantella_mlww_trade': {'identifier': 'mantella_mlww_trade', 'name': 'Trade', 'description': 'Moves gold or goods.',
                            'one_on_one': True, 'multi_npc': True, 'radiant': True,
                            'parameters': {'kind': {'type': 'string', 'enum': ['give_gold', 'ask_gold']},
                                           'amount': {'type': 'integer'}},
                            'required': ['kind']},
    'mantella_npc_follow': {'identifier': 'mantella_npc_follow', 'name': 'Follow', 'description': 'Follows the player.',
                            'one_on_one': True, 'multi_npc': True, 'radiant': True},
}
for manager in (FM, StockFM):
    manager._actions = json.loads(json.dumps(ACTIONS))
    manager._last_tool_calls = []

def context(npcs, with_player=True):
    people = NS(contains_multiple_npcs=lambda: len(npcs) > 1, contains_player_character=lambda: with_player)
    return NS(npcs_in_conversation=people, get_character_names_as_text=lambda **k: ', '.join(npcs))

def tools_text(tools):
    return json.dumps(tools, sort_keys=True)

# ---------- generate_context_aware_tools: offered only in group and radiant talks ----------
one = FM.generate_context_aware_tools(context(['Bjorlam']))
check('one-to-one: tool block byte for byte as stock', tools_text(one) == tools_text(StockFM.generate_context_aware_tools(context(['Bjorlam']))))
check('one-to-one: no speaker argument', all('speaker' not in t['function']['parameters']['properties'] for t in one))
group = FM.generate_context_aware_tools(context(['Bjorlam', 'Skulvar', 'Drivers Guild Guard']))
radiant = FM.generate_context_aware_tools(context(['Bjorlam', 'Skulvar'], with_player=False))
check('group talk: every tool has the speaker argument', all('speaker' in t['function']['parameters']['properties'] for t in group))
check('radiant talk: every tool has the speaker argument', all('speaker' in t['function']['parameters']['properties'] for t in radiant))
check('speaker is never required', all('speaker' not in t['function']['parameters'].get('required', []) for t in group + radiant))
check('speaker has no names and no enum', all(set(t['function']['parameters']['properties']['speaker']) == {'type', 'description'} for t in group))
other_group = FM.generate_context_aware_tools(context(['Lydia', 'Ysolda']))
check('group tool block the same for other NPCs (cache stays)', tools_text(group) == tools_text(other_group))
stock_group = StockFM.generate_context_aware_tools(context(['Bjorlam', 'Skulvar']))
for t in group:
    t_copy = json.loads(json.dumps(t)); del t_copy['function']['parameters']['properties']['speaker']
    match = next(s for s in stock_group if s['function']['name'] == t['function']['name'])
    check(f"group talk: {t['function']['name']} otherwise as stock", tools_text(t_copy) == tools_text(match))
FM._actions['mantella_own'] = {'identifier': 'mantella_own', 'name': 'Own', 'description': 'x', 'multi_npc': True,
                               'parameters': {'speaker': {'type': 'string', 'description': 'its own'}}}
own = next(t for t in FM.generate_context_aware_tools(context(['A', 'B'])) if t['function']['name'] == 'Own')
check("an action's own speaker parameter is kept", own['function']['parameters']['properties']['speaker']['description'] == 'its own')
del FM._actions['mantella_own']

# ---------- parse_function_calls ----------
class Characters:
    def __init__(self, npcs, player='Prisoner'):
        self.npcs, self.player = npcs, player
    def get_non_player_characters(self):
        return [NS(name=n, is_player_character=False) for n in self.npcs]
    def contains_multiple_npcs(self):
        return len(self.npcs) > 1
    def get_player_name(self):
        return self.player
    def get_all_names_w_nearby(self, **k):
        return list(self.npcs)

GROUP = Characters(['Bjorlam', 'Skulvar', 'Drivers Guild Guard'])
def call(name, arguments):
    return {'id': 'x', 'function': {'name': name, 'arguments': json.dumps(arguments) if arguments is not None else ''}}
def parse(calls, characters=GROUP):
    FM._last_tool_calls = []
    records.clear()
    return FM.parse_function_calls(calls, characters, None)

out = parse([call('Trade', {'kind': 'ask_gold', 'amount': 50, 'speaker': 'bjorlam'})])
check('speaker matched ignoring case', out and out[0].get('speaker') == 'Bjorlam', out)
check('speaker taken out of the arguments', out and out[0].get('arguments') == {'kind': 'ask_gold', 'amount': 50}, out)
check('no unknown-argument warning for speaker', not any('unknown argument' in r for r in records), records)
out = parse([call('Trade', {'kind': 'give_gold', 'amount': 5, 'speaker': 'Guard'})])
check('one word of a single NPC name matches', out and out[0].get('speaker') == 'Drivers Guild Guard', out)
out = parse([call('Trade', {'kind': 'give_gold', 'amount': 5, 'speaker': 'Guard'})], Characters(['Whiterun Guard', 'Drivers Guild Guard']))
check('a word two NPCs share: unset', out and 'speaker' not in out[0], out)
out = parse([call('Trade', {'kind': 'give_gold', 'amount': 5, 'speaker': 'Nazeem'})])
check('unknown speaker: unset', out and 'speaker' not in out[0] and out[0]['arguments'] == {'kind': 'give_gold', 'amount': 5}, out)
check('unknown speaker: one warning', sum("Action speaker 'Nazeem'" in r for r in records) == 1, records)
for player_name in ('Prisoner', 'player'):
    out = parse([call('Trade', {'kind': 'give_gold', 'amount': 5, 'speaker': player_name})])
    check(f'speaker = {player_name}: unset', out and 'speaker' not in out[0], out)
out = parse([call('Follow', {'speaker': 'Skulvar'})])
check('argument-less action with only speaker: no arguments key (legacy event path)', out == [{'identifier': 'mantella_npc_follow', 'speaker': 'Skulvar'}], out)
out = parse([call('Follow', None)])
check('argument-less action without speaker: as stock', out == [{'identifier': 'mantella_npc_follow'}], out)
out = parse([call('Trade', {'kind': 'ask_gold', 'amount': 50, 'speaker': 'Bjorlam'})], Characters(['Bjorlam']))
check('one-to-one: a stray speaker is dropped, the game picks as before', out == [{'identifier': 'mantella_mlww_trade', 'arguments': {'kind': 'ask_gold', 'amount': 50}}], out)
FM._last_tool_calls = [{'identifier': 'mantella_npc_follow', 'speaker': 'Bjorlam'}]
check('the same action by another NPC is not a repeat', len(FM.parse_function_calls([call('Follow', {'speaker': 'Skulvar'})], GROUP, None)) == 1)
check('the same action by the same NPC is a repeat', FM.parse_function_calls([call('Follow', {'speaker': 'Skulvar'})], GROUP, None) == [])
check('a call that names nobody: compared as in stock', FM.parse_function_calls([call('Follow', None)], GROUP, None) == [])
same_trade = {'kind': 'give_gold', 'amount': 5}
FM._last_tool_calls = []
first = FM.parse_function_calls([call('Trade', dict(same_trade, speaker='Bjorlam'))], GROUP, None)
second = FM.parse_function_calls([call('Trade', dict(same_trade, speaker='Skulvar'))], GROUP, None)
check('equal arguments by two NPCs: both go to the game', [c[0]['speaker'] for c in (first, second) if c] == ['Bjorlam', 'Skulvar'], (first, second))
check('match_npc_name: empty text matches nobody', fm.match_npc_name('  ', ['A']) is None)

# ---------- conversation.py helpers ----------
rel = 'src/conversation/conversation.py'
source = (BACKEND / rel).read_text(encoding='utf-8')
tree = ast.parse(source)
wanted = {'named_addressee', 'fill_action_speakers', 'checked_actions'}
helpers = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in wanted]
check('helpers present', {n.name for n in helpers} == wanted)
utils_tree = ast.parse((BACKEND / 'src/utils.py').read_text(encoding='utf-8'))
text_helpers = [n for n in utils_tree.body if isinstance(n, ast.FunctionDef) and n.name in ('clean_text', 'remove_extra_whitespace')]
import re, string
utils_space = {'re': re, 'string': string}
exec(compile(ast.Module(body=text_helpers, type_ignores=[]), 'src/utils.py', 'exec'), utils_space)
space = {'logger': log, 'utils': NS(clean_text=utils_space['clean_text']), 'SPEAKER_ARGUMENT': fm.SPEAKER_ARGUMENT}
exec(compile(ast.Module(body=helpers, type_ignores=[]), rel, 'exec'), space)
named_addressee, fill_action_speakers, checked_actions = space['named_addressee'], space['fill_action_speakers'], space['checked_actions']

npcs = [NS(name='Bjorlam'), NS(name='Skulvar Sable-Hilt'), NS(name='Drivers Guild Guard')]
check('named_addressee: nobody named', named_addressee('How much to Riften?', npcs) is None)
check('named_addressee: one named', getattr(named_addressee('Here, Bjorlam, take your 50 gold.', npcs), 'name', None) == 'Bjorlam')
check('named_addressee: first name only', getattr(named_addressee('skulvar, what do you think?', npcs), 'name', None) == 'Skulvar Sable-Hilt')
check('named_addressee: full name', getattr(named_addressee('Drivers Guild Guard, a word.', npcs), 'name', None) == 'Drivers Guild Guard')
check('named_addressee: two named', named_addressee('Bjorlam and Skulvar, come here.', npcs) is None)
check('named_addressee: "the" in a name is no match', named_addressee('the road is long', [NS(name='Hulda the Innkeeper'), NS(name='Lydia')]) is None)
check('named_addressee: empty text', named_addressee('', npcs) is None)

def actions():
    return [{'identifier': 'mantella_mlww_trade', 'arguments': {'kind': 'ask_gold'}}, {'identifier': 'mantella_npc_follow'}]
done = actions(); fill_action_speakers(done, 'Bjorlam', 'Skulvar Sable-Hilt')
check('fallback: the NPC the player named first', [a.get('speaker') for a in done] == ['Bjorlam', 'Bjorlam'], done)
done = actions(); fill_action_speakers(done, None, 'Skulvar Sable-Hilt')
check('fallback: else the first NPC of the reply', [a.get('speaker') for a in done] == ['Skulvar Sable-Hilt'] * 2, done)
done = actions(); fill_action_speakers(done, None, None)
check('fallback: else unset (the game picks, as before)', all('speaker' not in a for a in done), done)
done = actions(); done[0]['speaker'] = 'Drivers Guild Guard'; fill_action_speakers(done, 'Bjorlam', None)
check('fallback: a named speaker is kept', [a.get('speaker') for a in done] == ['Drivers Guild Guard', 'Bjorlam'], done)
check('fallback: speaker never goes into arguments', done[0]['arguments'] == {'kind': 'ask_gold'} and 'arguments' not in done[1])
early = actions(); fill_action_speakers(early, 'Bjorlam', None)  # a server action before any text: no first speaker yet
check('action before any text: the addressee', [a.get('speaker') for a in early] == ['Bjorlam'] * 2)

# checked_actions: the check_actions hook through the real extensions registry
spec = importlib.util.spec_from_file_location('src.extensions', BACKEND / 'src/extensions.py')
ext = importlib.util.module_from_spec(spec); spec.loader.exec_module(ext)
sys.modules['src.extensions'] = ext; src.extensions = ext
check('check_actions is a known hook', 'check_actions' in ext.HOOKS)
ext._registry = ext.Registry()
listed = actions()
check('no extension: actions unchanged', checked_actions(listed, None) is listed)
seen = []
api = ext._registry.api_for('test')
api.on('check_actions', lambda acts, ctx: seen.append(ctx) or [a for a in acts if a['identifier'] != 'mantella_mlww_trade'])
out = checked_actions(actions(), 'Skulvar Sable-Hilt')
check('an extension can drop an action', [a['identifier'] for a in out] == ['mantella_npc_follow'], out)
check('the extension gets the default speaker', seen and seen[-1] == {'default_speaker': 'Skulvar Sable-Hilt'}, seen)
ext._registry = ext.Registry()
ext._registry.api_for('broken').on('check_actions', lambda acts, ctx: 1 / 0)
check('a failing extension keeps the actions', len(checked_actions(actions(), None)) == 2)
ext._registry = ext.Registry()
ext._registry.api_for('odd').on('check_actions', lambda acts, ctx: 'not a list')
check('a non-list answer keeps the actions', len(checked_actions(actions(), None)) == 2)

# ---------- wiring in Conversation and GameStateManager ----------
cont = source[source.index('def continue_conversation'):source.index('def process_player_input')]
action_branch = cont[cont.index('# Check if this is an action-only sentence'):cont.index('elif next_sentence and len(next_sentence.text) > 0:')]
check('action-only sentence: speakers filled and checked only in group talks', 'if self.__context.npcs_in_conversation.contains_multiple_npcs():' in action_branch
      and action_branch.index('fill_action_speakers(') < action_branch.index('checked_actions(') < action_branch.index('any_action_requires_response'))
talk_branch = cont[cont.index('elif next_sentence and len(next_sentence.text) > 0:'):cont.index('#if there is a next sentence')]
check('spoken line: its actions checked with its speaker, first speaker noted, group talks only',
      'contains_multiple_npcs()' in talk_branch and 'checked_actions(next_sentence.actions, next_sentence.speaker.name)' in talk_branch
      and 'self.__reply_first_speaker = next_sentence.speaker.name' in talk_branch)
start = source[source.index('def __start_generating_npc_sentences'):source.index('def __offered_keyword_actions')]
check('first speaker reset when a reply starts', 'self.__reply_first_speaker = None' in start)
player = source[source.index('def process_player_input'):source.index('def __get_mic_prompt')]
hear = source[source.index('def hear_player'):source.index('def _publish_hearing')]
check('addressee taken from the player line', 'hear_player(player_text,' in player and 'named_addressee(text, npcs)' in hear
      and "self.__addressee = heard['addressee']" in player)
gm = (BACKEND / 'src/game_manager.py').read_text(encoding='utf-8')
check('action-only log names the speakers', 'speaker(s)=' in gm)

print('RESULT: ' + ('ALL PASS' if not FAILS else f'{len(FAILS)} FAILED: {FAILS}'))
sys.exit(1 if FAILS else 0)
