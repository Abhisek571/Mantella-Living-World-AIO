"""Offline checks: Mantella's radiant talks and approaches (Scripts/Source/MantellaListenerScript.psc) ask Mantella
Living World's pacing before they start, and start as in stock Mantella when the Integration Hub is not installed.
Run with a Python 3.11: test_radiant_pacing.py <repo Source/backend dir>"""
import re, sys
from pathlib import Path

BACKEND = Path(sys.argv[1]).resolve()
SCRIPTS = BACKEND.parent.parent / 'Scripts'
FAILS = []
def check(name, cond, detail=''):
    print(('PASS ' if cond else 'FAIL ') + name + (('  -> ' + str(detail)) if not cond else ''))
    if not cond:
        FAILS.append(name)

psc = (SCRIPTS / 'Source/MantellaListenerScript.psc').read_text(encoding='utf-8', errors='replace')

def block(name):
    """The text of one function or event, '' when missing."""
    m = re.search(r'(?mi)^\s*(?:bool\s+)?(?:function|event)\s+' + name + r'\(.*?^\s*end(?:function|event)', psc, re.S)
    return m.group(0) if m else ''

allows = block('LivingWorldAllows')
update = block('OnUpdate')
radiant_start = update.find('conversation.StartConversation(actors)')
approach_start = update.find('conversation.TriggerApproachMoveAction(chosenActor)')

check('the gate is there', bool(allows) and bool(update))
check('without the Hub everything starts as before',
      'GetModByName("Mantella Living World - Integration Hub.esp") == 255' in allows and allows.find('return true') < allows.find('MLW_Pace'))
check('with the Hub it asks the oldest pacing call (older Hubs keep working)', 'MLW_Pace.TryClaim(asSource, afCooldown)' in allows
      and 'TrySpeak' not in allows)
check('radiant asks before it starts', 0 <= update.find('LivingWorldAllows("radiant"') < radiant_start)
check('approach asks before it starts', 0 <= update.find('LivingWorldAllows("approach"') < approach_start)
check('a refused attempt puts nobody on cooldown',
      update.find('LivingWorldAllows("radiant"') < update.find('AddToCooldown(Actor1)')
      and update.find('LivingWorldAllows("approach"') < update.find('AddToCooldown(chosenActor)'))
check('the timer keeps running after a refusal', update.rstrip().count('RegisterForSingleUpdate(repository.radiantFrequency)') == 1
      and update.rfind('RegisterForSingleUpdate') > approach_start)
check('the compiled script ships beside the source', (SCRIPTS / 'MantellaListenerScript.pex').is_file())
check('the pacing stub is for compiling only, never shipped', not (SCRIPTS / 'MLW_Pace.pex').exists()
      and not (SCRIPTS / 'Source/MLW_Pace.psc').exists())

print('RESULT: ' + ('ALL PASS' if not FAILS else f'{len(FAILS)} FAILED: {FAILS}'))
sys.exit(1 if FAILS else 0)
