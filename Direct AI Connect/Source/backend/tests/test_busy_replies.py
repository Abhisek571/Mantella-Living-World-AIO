"""Offline tests: short replies in a fight. An NPC in combat says at most BUSY_SENTENCE_CAP sentences per reply; the
rest of their lines are left out, but never a line that carries actions or the empty end of the reply (so the reply
still ends). conversation.py's helpers and Conversation.retrieve_sentence_from_queue are taken out of the module, so
none of Mantella's imports are needed.
Run with a Python 3.11: test_busy_replies.py <repo Source/backend dir>"""
import ast, logging, sys
from pathlib import Path
from types import SimpleNamespace as NS

BACKEND = Path(sys.argv[1]).resolve()
FAILS = []
def check(name, cond, detail=''):
    print(('PASS ' if cond else 'FAIL ') + name + (('  -> ' + str(detail)) if not cond else ''))
    if not cond:
        FAILS.append(name)

log = logging.getLogger('busy-test')
REL = 'src/conversation/conversation.py'
source = (BACKEND / REL).read_text(encoding='utf-8')
tree = ast.parse(source)
wanted = {'_hearing_facts', 'is_busy', 'beyond_busy_cap'}
helpers = [n for n in tree.body if (isinstance(n, ast.FunctionDef) and n.name in wanted)
           or (isinstance(n, ast.Assign) and any(getattr(t, 'id', '') == 'BUSY_SENTENCE_CAP' for t in n.targets))]
check('helpers present', len(helpers) == 4)

class AssistantMessage:
    def __init__(self, config=None): self.sentences = []
    def add_sentence(self, s): self.sentences.append(s.text)
space = {'logger': log}
exec(compile(ast.Module(body=helpers, type_ignores=[]), REL, 'exec'), space)
cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'Conversation')
method = [n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == 'retrieve_sentence_from_queue']
for m in method:
    m.decorator_list = []
space.update({'AssistantMessage': AssistantMessage, 'Sentence': object})
exec(compile(ast.fix_missing_locations(ast.Module(body=[ast.ClassDef(name='Conversation', bases=[], keywords=[], body=method, decorator_list=[])], type_ignores=[])), REL, 'exec'), space)
Conv, is_busy, cap = space['Conversation'], space['is_busy'], space['BUSY_SENTENCE_CAP']

fighter = NS(name='Lydia', is_player_character=False, custom_character_values={'lw_in_combat': True}, is_in_combat=False)
calm = NS(name='Ysolda', is_player_character=False, custom_character_values={}, is_in_combat=False)
old_script = NS(name='Hulda', is_player_character=False, custom_character_values={}, is_in_combat=True)
check('combat fact wins', is_busy(fighter) and not is_busy(calm))
check('older script: the actor combat state is used', is_busy(old_script))

def line(speaker, text, actions=None, system=False):
    return NS(speaker=speaker, text=text, actions=actions or [], is_system_generated_sentence=system)

class Queue:
    def __init__(self, items): self.items = list(items)
    def get_next_sentence(self): return self.items.pop(0) if self.items else None

def run(items, cap_on=True):
    talk = Conv.__new__(Conv)
    thread = NS(last=None, added=[])
    def last(): return thread.last
    def add(m): thread.last = m; thread.added.append(m)
    talk._Conversation__sentences = Queue(items)
    talk._Conversation__messages = NS(get_last_message=last, add_message=add)
    talk._Conversation__context = NS(config=None, npcs_in_conversation=NS(contains_multiple_npcs=lambda: False))
    talk._Conversation__reply_sentence_counts = {}
    talk._Conversation__busy_cap_on = cap_on
    talk._Conversation__write_journal = lambda: None  # the unfinished-talk file (test_recovery.py)
    got = []
    while True:
        sentence = talk.retrieve_sentence_from_queue()
        if sentence is None:
            break
        got.append(sentence.text)
    return got, (thread.last.sentences if thread.last else [])

end = line(fighter, '', system=True)
got, stored = run([line(fighter, 'Behind you!'), line(fighter, 'Watch the left.'), line(fighter, 'They have archers on the ridge.'),
                   line(fighter, 'I will hold them.'), end])
check(f'in a fight: at most {cap} sentences, the end still comes', got == ['Behind you!', 'Watch the left.', ''], got)
check('left-out lines are not stored as said', stored == ['Behind you!', 'Watch the left.'], stored)
got, _ = run([line(calm, 'One.'), line(calm, 'Two.'), line(calm, 'Three.'), line(calm, '', system=True)])
check('not in a fight: nothing cut', got == ['One.', 'Two.', 'Three.', ''], got)
got, _ = run([line(fighter, 'A.'), line(fighter, 'B.'), line(fighter, 'C.', actions=[{'identifier': 'x'}]), end])
check('a line with actions is never cut', got == ['A.', 'B.', 'C.', ''], got)
got, _ = run([line(fighter, 'A.'), line(calm, 'Hm.'), line(fighter, 'B.'), line(calm, 'Hm2.'), line(calm, 'Hm3.'), line(fighter, 'C.'), end])
check('group: counted per NPC, only the fighter is clipped', got == ['A.', 'Hm.', 'B.', 'Hm2.', 'Hm3.', ''], got)
start = source[source.index('def __start_generating_npc_sentences'):source.index('def __offered_keyword_actions')]
check('counts reset when a reply starts', 'self.__reply_sentence_counts = {}' in start)
got, _ = run([line(fighter, 'A.'), line(fighter, 'B.'), line(fighter, 'C.'), end], cap_on=False)
check('setting off: nothing cut in a fight', got == ['A.', 'B.', 'C.', ''], got)
check('setting read when a reply starts (Fights: Short Replies or its override)',
      'self.__busy_cap_on = setting_on(self.__context.config, COMBAT_SETTING)' in start
      and "COMBAT_SETTING = 'combat_short_replies'" in source and 'from src.conversation.annoyances import setting_on' in source)
psc = (BACKEND.parent.parent / 'Scripts/Source/MantellaConversation.psc').read_text(encoding='utf-8')
check('Papyrus sends lw_in_combat each player line', '"lw_in_combat", npc.IsInCombat()' in psc)

print('RESULT: ' + ('ALL PASS' if not FAILS else f'{len(FAILS)} FAILED: {FAILS}'))
sys.exit(1 if FAILS else 0)
