"""Runs MLW_Annoyances.psc and the Hub's reading of the module switches on a made-up game (script_sim.py): an allowed
group turns on the switches their module ships off, on a new save and on one an older version left without them, and
the Settings page's module switches are read again at talk start.
Run with a Python 3.11: test_annoyance_scripts.py <repo server dir>"""
import sys
from pathlib import Path

SERVER = Path(sys.argv[1]).resolve()
sys.path[:0] = [str(SERVER), str(Path(__file__).resolve().parent)]
import script_sim  # noqa: E402
from living_world import module_switches  # noqa: E402

SCRIPTS = SERVER.parent / 'Source' / 'Scripts'
ANNOYANCES = (SCRIPTS / 'MLW_Annoyances.psc').read_text(encoding='utf-8')
HUB, RELATIONSHIPS = 'Mantella Living World - Integration Hub.esp', 'Mantella Living World - Relationships.esp'
CHOICE, FOLDER = 'MantellaLivingWorld/annoyance_groups.json', 'MantellaLivingWorld/'
FAVOUR = 0x814  # the group's global
STANDING, LOSSES, AFTER_SCENE = 0x808, 0x803, 0x805

FAILS = []
def check(name, cond, detail=''):
    print(('PASS ' if cond else 'FAIL ') + name + (('  -> ' + str(detail)) if not cond else ''))
    if not cond:
        FAILS.append(name)


def save(favour, installed=True, **values):
    """A save with the groups' globals as the plugin ships them, but favour as given."""
    groups = {form: script_sim.Global(1) for form in (*range(0x811, 0x818), 0x819, 0x81A)}
    groups[FAVOUR].value = favour
    game = script_sim.start({'MLW_Annoyances': ANNOYANCES}, plugins := {HUB: groups})
    game.plugins, game.favour = plugins, groups[FAVOUR]
    if installed:
        install(game)
    return game


def install(game):
    game.plugins[RELATIONSHIPS] = {STANDING: script_sim.Global(0), LOSSES: script_sim.Global(0), AFTER_SCENE: script_sim.Global(1)}


def switch(game, form): return game.plugins[RELATIONSHIPS][form].value
def both(game): return switch(game, STANDING), switch(game, LOSSES)


# --- an allowed group and the switches a module ships off ------------------------------------------------------------
game = save(favour=0)
game.files.disk[CHOICE] = {'favour': 1, 'changed': 'page-1', 'changed_by': 'page'}
game.MLW_Annoyances.ApplyAll()
check('new character, Losing favour on in the shared file: both switches are on', both(game) == (1, 1), both(game))
check('...and the group shows as on, not mixed', 'Losing favour: on' in game.MLW_Annoyances.StatusText()
      and 'Losing favour: mixed' not in game.MLW_Annoyances.StatusText(), game.MLW_Annoyances.StatusText())

game = save(favour=1, installed=False)
game.MLW_Annoyances.ApplyAll()
install(game)
game.MLW_Annoyances.ApplyAll()
check('Relationships installed while the group is on: both switches are on', both(game) == (1, 1), both(game))

# a save 1.4.0 left broken: the group on, the switches marked as done (1) but never written, nothing changed since
game = save(favour=1)
game.MLW_Annoyances.ApplyAll()
for form, name in ((STANDING, 'MRB_StandingDown'), (LOSSES, 'MRB_Losses')):
    game.plugins[RELATIONSHIPS][form].value = 0
    game.storage.SetIntValue(None, 'MLW_AnnoySwitch_' + name, 1)
game.storage.SetStringValue(None, 'MLW_AnnoyPrint', '2.0:111111111')
game.MLW_Annoyances.ApplyAll()
check('a save the older version left without them heals at the next load', both(game) == (1, 1), both(game))
game.plugins[RELATIONSHIPS][LOSSES].value = 0
game.MLW_Annoyances.ApplyAll()
game.plugins['Another.esp'] = {}  # a new plugin: everything is looked at again
game.MLW_Annoyances.ApplyAll()
check('turned off elsewhere afterwards: it stays off', both(game) == (1, 0), both(game))

game = save(favour=0)
game.MLW_Annoyances.ApplyAll()
check('Losing favour off: both stay off', both(game) == (0, 0), both(game))
game.plugins[RELATIONSHIPS][LOSSES].value = 1
game.storage.SetStringValue(None, 'MLW_AnnoyPrint', '2.0:111011111')
game.MLW_Annoyances.ApplyAll()
check('group off, the switch turned on by hand: the update leaves it alone', both(game) == (0, 1), both(game))
game.favour.value = 1
game.MLW_Annoyances.ApplyAll()
check('the group ticked in the MCM: both on', both(game) == (1, 1), both(game))
game.favour.value = 0
game.MLW_Annoyances.ApplyAll()
check('...and unticked: both off', both(game) == (0, 0), both(game))

game = save(favour=1)
game.plugins[RELATIONSHIPS][AFTER_SCENE].value = 0
game.MLW_Annoyances.ApplyAll()
check("a switch that ships on keeps the player's own off under an allowed group", switch(game, AFTER_SCENE) == 0)

# --- the Settings page's module switches -----------------------------------------------------------------------------
channel = script_sim.functions(SCRIPTS / 'MLW_Channel.psc', ['ReadMantellaSide', 'FreshModuleSettings'])
game = script_sim.start({'MLW_Annoyances': ANNOYANCES, 'MLW_Channel': channel}, {}, DIR=FOLDER, FLAGS=FOLDER + 'npc_flags.json',
                        INTIMACY=FOLDER + 'intimacy_settings.json', SyncIntimacy=lambda: None)
for name in module_switches.SWITCHES:
    file = FOLDER + name
    game.files.disk[file] = {'some_switch': 1}
    game.files.GetIntValue(file, 'some_switch', 1)  # a module read it: the game keeps a copy
    game.files.disk[file] = {'some_switch': 0}      # Save on the Settings page
    game.MLW_Channel.ReadMantellaSide()
    check(f'{name}: a change on the Settings page counts from the next talk', game.files.GetIntValue(file, 'some_switch', 1) == 0)
file = FOLDER + 'world_settings.json'
game.files.SetIntValue(file, 'waiting', 5)
game.MLW_Channel.ReadMantellaSide()
check('a value a module has not saved yet is not lost', game.files.GetIntValue(file, 'waiting') == 5)

print('RESULT: ' + ('ALL PASS' if not FAILS else f'{len(FAILS)} FAILED: {FAILS}'))
sys.exit(1 if FAILS else 0)
