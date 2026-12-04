"""Offline tests for reliability.PlanningGuard: the model's own planning text, written before its action calls when it has
no thinking before the first one, is never spoken (live test 18), while ordinary speech passes on unchanged.
Run with a Python 3.11: test_planning_guard.py <repo Source/backend dir>"""
import importlib.util, logging, sys, types
from pathlib import Path

BACKEND = Path(sys.argv[1])
utils = types.ModuleType('src.utils')
utils.get_logger = lambda: logging.getLogger('mantella')
src = types.ModuleType('src')
src.utils = utils
sys.modules.setdefault('src', src)
sys.modules['src.utils'] = utils
spec = importlib.util.spec_from_file_location('reliability', BACKEND / 'src' / 'llm' / 'reliability.py')
R = importlib.util.module_from_spec(spec)
spec.loader.exec_module(R)

FAILS = []
def check(name, cond, detail=''):
    print(('PASS ' if cond else 'FAIL ') + name + (('  -> ' + str(detail)) if not cond else ''))
    if not cond:
        FAILS.append(name)


def run(text, speakers, chunk=7, lookahead=True, self_named=()):
    guard = R.PlanningGuard(speakers, lookahead, self_named)
    out = []
    for i in range(0, len(text), chunk):
        out += guard.feed(text[i:i + chunk])
    return ''.join(out + guard.flush())


# the five spoken replies of live test 18 (each came with action calls)
check('"I\'ll have her react ... decide" is left out, with the narration just before it',
      run("She's flattered, but she has a partner. The Dibella invocation intrigues her, though. I'll have her react with "
          "arousal and decide.", ['Haelga']) == "She's flattered, but she has a partner. ")
check('"points to accepting" and the attached image remark are left out',
      run("Her usual attitude toward attractive men points to accepting. The attached image shows a text document rather "
          "than anything in Riverwood, so I'll ignore it and answer as Haelga.", ['Haelga']) == '')
check('the speaking NPC talking of herself by name is left out',
      run("Haelga is giddy and fond of him, and the two are alone now, so this is her own choice to accept.", ['Haelga']) == '')
check('"rate ... appetite silently and reply in character" goes, with the narration before it',
      run("Sigrid has no gold on her to hand over, so the gift can't be taken from her. I'll rate Alvor's appetite silently "
          "and reply in character.", ['Sigrid', 'Alvor']) == '')
check('a group reply with no name prefix: "so she is willing" and the narration after it go',
      run("Haelga is a devoted follower of Dibella, flirtatious, and drawn to attractive men, so she is willing. The illusion "
          "hides them from everyone but this conversation, and Lucan is only a bystander.", ['Lucan Valerius', 'Haelga']) == '')
check('a group reply: the planning part goes, the next speaker keeps their line',
      run("Haelga: Haelga is a devoted follower of Dibella. Lucan is only a bystander. Lucan Valerius: By the Nine, not here!",
          ['Haelga', 'Lucan Valerius']) == 'Lucan Valerius: By the Nine, not here!')

# plans told about "the player" or with an action's own words
for text in ("The player is dismissing me, so I'll leave the party.",
             "The player is offering to repay. I should take the gold using the Trade action with ask_gold.",
             "The player says they're repaying, but I should check whether any gold actually changes hands. I have no Trade "
             "action that fits receiving it unless I ask for it, so I'll ask for the fifty gold the player is handing over."):
    check(f'left out: {text[:40]}', run(text, ['Lydia']) == '', run(text, ['Lydia']))
check('the spoken part after such a plan stays',
      run("The player is offering to repay. I'll take it, my thane, and gladly.", ['Lydia']) == "I'll take it, my thane, and gladly.",
      run("The player is offering to repay. I'll take it, my thane, and gladly.", ['Lydia']))

# ordinary speech is never touched, also with names, third persons and quotes in it
for text, speakers in (
        ("Well, look who found me again, handsome. Keep your voice low, Alvor is standing right there. What brings you out?", ['Haelga']),
        ("Sven is a fool, and his lute is worse. The mill's been busy since spring.", ['Camilla Valerius']),
        ("Haelga: Oh... right there... don't stop!\nLucan Valerius: By the Nine, I'm staring at that cart until this is over!", ['Haelga', 'Lucan Valerius']),
        ("I'll have him bring the sword tomorrow. It's good steel.", ['Alvor']),
        ("The player of that lute is Mikael. He thinks every woman here is his.", ['Hulda']),
        ("Lucan says the claw was stolen. \"Find it,\" he told me.", ['Camilla Valerius'])):
    for lookahead in (True, False):
        check(f'speech unchanged (lookahead {lookahead}): {text[:40]}', run(text, speakers, lookahead=lookahead) == text,
              run(text, speakers, lookahead=lookahead))
for text, speaker in (
        ("I'll answer as best I can.", 'Lydia'),
        ("I will speak as plainly as I can.", 'Lydia'),
        ("I'll speak as I please.", 'Lydia'),
        ("I'll make him answer for what he did to my family.", 'Lydia'),
        ("I'll let her decide. She is old enough.", 'Lydia'),
        ("You must use the right tool.", 'Alvor'),
        ("J'zargo is pleased to see you.", "J'zargo")):
    check(f'speech unchanged: {text}', run(text, [speaker]) == text, run(text, [speaker]))
for text, speaker in (
        ("J'zargo is pleased to see you. J'zargo has been practising his spells. Do you want to see?", "J'zargo"),
        ("J'zargo thinks this is a fine plan.", "J'zargo"),
        ("Ri'saad has many wares.", "Ri'saad")):
    check(f'speaks of himself by name: {text}', run(text, [speaker], self_named=[speaker]) == text, run(text, [speaker], self_named=[speaker]))
check('in a group too, by the first name',
      run("Cicero: Cicero is happy! Cicero has a joke.", ['Cicero the Fool', 'Lydia'], self_named=['Cicero the Fool'])
      == "Cicero: Cicero is happy! Cicero has a joke.")
for text in ("I'll answer as Haelga.", "I'll use the Trade action for this.", "I'll have her accept.", "Haelga is flattered. She likes him."):
    check(f'still left out: {text}', run(text, ['Haelga']) == '', run(text, ['Haelga']))
check('planning wording is left out for an NPC who speaks of himself by name too',
      run("The player is offering gold. I'll answer as J'zargo.", ["J'zargo"], self_named=["J'zargo"]) == '')
# wording that is planning only with a second sign of it
for text in ("That image is burned into my mind.", "The image is of Talos himself, carved before the war.", "This image shows my father.",
             "I'll answer as Jarl of this hold.", "I'll speak as Thane, then.", "I will answer as Nords do."):
    for speakers in (['Jarl Balgruuf the Greater'], ['Jarl Balgruuf the Greater', 'Lydia']):
        for lookahead in (True, False):
            check(f'speech unchanged ({len(speakers)} NPC(s), lookahead {lookahead}): {text}',
                  run(text, speakers, lookahead=lookahead) == text, run(text, speakers, lookahead=lookahead))
for text in ("The image shows Haelga in her shop.", "The image is unrelated, so I'll ignore it.", "The image is a text document.",
             "I'll answer as Haelga now.", "I'll respond as Breton folk do, in character."):
    check(f'left out with a second sign: {text}', run(text, ['Haelga']) == '', run(text, ['Haelga']))
check('planning before it is a second sign', run("I'll have her accept. The image shows a dark room.", ['Haelga']) == '')
check('planning right after it is one too', run("The image shows a dark room. I'll have her accept.", ['Haelga']) == '')

# prose of a group reply about who heard the whisper and what they do now (live, 2026-12-04: spoken aloud)
GROUP = ['Serethi Andalas', 'Saadia', 'Uthgerd the Unbroken', 'Eldawyn', 'Mica', 'Lydia']
LIVE = "Saadia did not hear the whisper, so she stays out of it. Mica and Lydia are quietly aroused, so the appetite ratings go in silently."
for lookahead in (True, False):
    check(f'the live whisper plan is left out (lookahead {lookahead})', run(LIVE, GROUP, lookahead=lookahead) == '', run(LIVE, GROUP, lookahead=lookahead))
check('the reply after it is spoken', run("Saadia did not hear the whisper, so she stays out of it. Uthgerd the Unbroken: What are you two up to?", GROUP)
      == 'Uthgerd the Unbroken: What are you two up to?')
for text in ("Only Saadia heard the whisper, so the others do not react.", "Uthgerd and Lydia only saw a whisper, so they stay quiet.",
             "The others did not catch what was whispered, so nobody answers.", "Lydia didn't hear this, so she won't mention it.",
             "Mica remains silent, letting Saadia respond."):
    check(f'left out: {text}', run(text, GROUP) == '', run(text, GROUP))
for text in ("She did not hear you, so she stays quiet about it.", "She did not hear the whisper, so she stays quiet about it.",
             "Saadia did not hear you, so she stays out of it.", "Lydia: Saadia did not hear the whisper, so she stays out of it.",
             "Lydia: Evening. Saadia did not hear the whisper, so she stays out of it.", "Saadia heard a noise in the cellar, so she won't go down there.",
             "Saadia heard the whispers about the Alik'r, so she stays quiet.", "Mikael stays out of it, as always.",
             "Saadia says nothing about Hammerfell.", "Saadia will not answer to that name.", "Nobody heard the whisper of the wind that night.",
             "I saw Saadia hear the whisper, so she stays quiet now."):
    for lookahead in (True, False):
        check(f'speech unchanged (lookahead {lookahead}): {text}', run(text, GROUP, lookahead=lookahead) == text, run(text, GROUP, lookahead=lookahead))
check('one NPC speaking of somebody else', run("Saadia did not hear the whisper, so she stays out of it.", ['Hulda'])
      == "Saadia did not hear the whisper, so she stays out of it.")
check('a Khajiit who speaks of himself by name',
      run("J'zargo did not hear the whisper, so he stays quiet.", ["J'zargo", 'Lydia'], self_named=["J'zargo"])
      == "J'zargo did not hear the whisper, so he stays quiet.")
check('a whitespace-only tail stays after the held sentence', run('Hello there.  ', ['Gerdur']) == 'Hello there.  ')
check('a left-out sentence\'s "Name:" goes on to the next line kept',
      run("Alvor: I'll rate Alvor's appetite silently. Fine work, that.", ['Alvor', 'Sigrid'], lookahead=False)
      == 'Alvor: Fine work, that.')
# the "Name:" belongs to the next line kept, not to a sentence still held from before the left-out one
for before in (['Lydia: Hold there. '], ['Lydia: Hold there. ', 'We wait here. ']):
    for lookahead in (True, False):
        guard = R.PlanningGuard(['Lydia', 'Haelga'], lookahead)
        pieces = guard.feed(''.join(before) + "Haelga: I'll have her react with arousal and decide. I'll come too.") + guard.flush()
        check(f'a left-out sentence\'s "Name:" skips the {len(before)} sentence(s) before it (lookahead {lookahead})',
              pieces == before + ["Haelga: I'll come too."], pieces)
guard = R.PlanningGuard(['Lydia', 'Haelga'])
pieces = guard.feed("Haelga: I'll have her accept. Lydia: No. We wait here.") + guard.flush()
check('a kept sentence with its own "Name:" ends the pending one', pieces == ['Lydia: No. ', 'We wait here.'], pieces)
check('without lookahead the first sentence passes at once',
      R.PlanningGuard(['Gerdur'], lookahead=False).feed('Good day to you. How') == ['Good day to you. '])
check('with lookahead it waits for the next one', R.PlanningGuard(['Gerdur']).feed('Good day to you. How') == [])

body = (BACKEND / 'src' / 'llm' / 'client_base.py').read_text(encoding='utf-8')
body = body[body.index('async def streaming_call('):body.index('def _server_actions(')]
check('streaming_call passes every reply through the guard, flushed before the action calls and on a failure',
      'reliability.PlanningGuard(' in body and body.count('guard.flush()') >= 3 and 'guard.feed(item[1])' in body)

print('\n' + ('ALL PASS' if not FAILS else f'{len(FAILS)} FAILED: ' + ', '.join(FAILS)))
sys.exit(1 if FAILS else 0)
