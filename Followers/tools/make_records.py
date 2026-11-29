"""Writes the Followers module's plugin as Spriggit YAML (one quest running MLWF_Main) and its Mantella action
files. Run from the project root."""
import json, os

E = 'Mantella Living World - Followers.esp'


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, 'w', encoding='utf-8', newline='\n').write(text)


write(f'esp/Quests/MLWF_Quest - 000800_{E}.yaml',
      f"FormKey: 000800:{E}\nEditorID: MLWF_Quest\nVirtualMachineAdapter:\n  Scripts:\n  - Name: MLWF_Main\n    Properties:\n"
      f"    - MutagenObjectType: ScriptObjectProperty\n      Name: PlayerRef\n      Object: 000014:Skyrim.esm\n  FileName: ''\n"
      f"Name:\n  TargetLanguage: English\n  Value: Mantella Living World - Followers\nFlags:\n- StartGameEnabled\nNextAliasID: 0\n")
# Gifts: a player alias that remembers clothes the player hands over. Its own quest, so the alias also fills on
# saves made before it existed (aliases fill when a quest starts).
write(f'esp/Quests/MLWF_QuestGifts - 000801_{E}.yaml',
      f"FormKey: 000801:{E}\nEditorID: MLWF_QuestGifts\nVirtualMachineAdapter:\n  Scripts: []\n  FileName: ''\n"
      f"  Aliases:\n  - Property:\n      Name: ''\n      Object: 000801:{E}\n      Alias: 0\n    Scripts:\n    - Name: MLWF_GiftsAlias\n"
      f"Name:\n  TargetLanguage: English\n  Value: Mantella Living World - Followers gifts\nFlags:\n- StartGameEnabled\nNextAliasID: 1\n"
      f"Aliases:\n- Name: PlayerAlias\n  Flags: []\n  ForcedReference: 000014:Skyrim.esm\n  VoiceTypes: Null\n")
write('esp/RecordData.yaml', f'ModKey: {E}\nGameRelease: SkyrimSE\nModHeader:\n  Flags:\n  - Small\n  Author: itsPigeon2000\n'
      '  Description: Mantella Living World - Followers. Mantella actions for Nether\'s Follower Framework.\n'
      '  MasterReferences:\n  - Master: Skyrim.esm\n    FileSize: 0\n')
write('esp/spriggit-meta.json', json.dumps({'PackageName': 'Spriggit.Yaml.Skyrim', 'Version': '0.40.0', 'Release': 'SkyrimSE', 'ModKey': E}, indent=2))

NOTE = ("Needs Mantella Living World - Followers and Nether's Follower Framework. "
        "Turn off Mantella's own Follow, Unfollow, Wait and Loot.")
PARTY_ONLY = "Only offered for members of your Nether's Follower Framework party."
ADVANCED = 'Needs Advanced Actions on in Mantella.'


def source(description):
    """The 'source' parameter: the NPC(s) in the talk an action applies to."""
    return {'type': 'array', 'description': description, 'items': {'type': 'string'}, 'scope': 'conversation'}


def choice(orders, description):
    """A required string parameter that takes one of the listed orders."""
    return {'type': 'string', 'enum': orders, 'description': description}


FOLLOWER_ORDERS = ['follow', 'wait', 'stay_behind', 'sit', 'leave', 'wear', 'fight', 'passive', 'attack',
                   'distance_near', 'distance_normal', 'distance_far', 'style_melee', 'style_ranged', 'style_magic',
                   'role_tank', 'role_healer', 'role_none', 'torch_on', 'torch_off']
PARTY_ORDERS = ['follow', 'wait', 'gather', 'relax', 'loot_on', 'loot_off']
# JoinParty plus the two order actions that replaced the separate actions of earlier versions (MLWF_Main still
# registers those for one version, but no action file ships for them).
ACTIONS = [
    {'ident': 'join', 'name': 'JoinParty', 'description': "Make NPC(s) join the player's party as followers.",
     'note': NOTE + ' If the party is full, the NPC says so and does not join. Releases the NPC from Mantella\'s own follower '
             'first. Not offered to guards; children, guards, Jarls, stewards and NPCs who already follow the player through '
             'another framework are refused, and the NPC is told why.',
     'lw_gate': 'guard=0',  # refusals happen in game (MLWF_Main.JoinRefusal)
     'parameters': {'source': source('The NPC(s) this applies to.')}, 'required': ['source'],
     'prompt': "If the player asks you to follow them, travel with them or join their party, and you are thoroughly convinced "
               "to do so, begin your response with '{key}:'"},
    {'ident': 'order', 'name': 'FollowerOrder', 'description': 'Give the named followers an order.',
     'note': f'{NOTE} {PARTY_ONLY} One action for every order to named followers (it replaces WaitHere, FollowMe, StayBehind, '
             'SitThere, LeaveParty, WearThis, StayPassive, FightFreely, AttackTarget, FollowDistance, CombatStyle, PartyRole and '
             f'CarryTorch). {ADVANCED} stay_behind: one follower steps right behind you, a group closes ranks at near follow '
             'distance. sit: the seat you point at, refused if taken. wear: opens the trade window; what the NPC wears afterwards '
             'becomes their outfit for the current place. attack: refused if there is no enemy or the target is not one. role: '
             'refused if the NPC does not qualify. torch: refused only if neither of you has one.',
     'lw_gate': 'nff=1',
     'parameters': {
         'source': source('The followers it applies to.'),
         'order': choice(FOLLOWER_ORDERS,
                         'follow: come along again; wait: here; stay_behind: behind the player; sit: on the seat the player '
                         'points at; leave: the party (also by own choice); wear: clothes the player hands over, as an outfit; '
                         'fight/passive: join fights or not; attack: target; distance_, style_, role_, torch_: set it.'),
         'target': {'type': 'string', 'description': 'For attack: the enemy (empty: the one the player points at).'}},
     'required': ['source', 'order'],
     'prompt': "If you follow the player and they give you an order, begin your response with '{key}:'"},
    {'ident': 'party_order', 'name': 'PartyOrder', 'description': 'Give the whole party an order.',
     'note': f'{NOTE} {PARTY_ONLY} One action for the party-wide orders (it replaces EveryoneWait, EveryoneFollow, GatherParty, '
             f'RelaxHere and PartyLoot). {ADVANCED} wait and follow act on the followers near you (within about 30 m); gather '
             'also moves a following member 2000 to 8192 units away and out of sight right behind you. Followers waiting '
             'farther away stay put.',
     'lw_gate': 'nff=1',
     'parameters': {'order': choice(PARTY_ORDERS,
                                    'follow or wait: everyone near the player (follow also ends relax); gather: come to the '
                                    'player; relax: rest nearby while the player stays; loot_on or loot_off: loot bodies and '
                                    'containers nearby.')},
     'required': ['order'],
     'prompt': "If the player gives the whole party an order, begin your response with '{key}:'"},
]
COMMON = {'allowed_games': ['skyrim'], 'requires_response': False, 'is-interrupting': False, 'allow_repeat': False,
          'one-on-one': True, 'multi-npc': True, 'radiant': False}


def action_file(spec):
    """The Mantella action JSON for one ACTIONS entry, in the field order Mantella's own files use."""
    data = {'identifier': f"mantella_mlw_{spec['ident']}", 'name': spec['name'], 'description': spec['description'],
            'note': spec['note'], 'key': spec['name'], 'enabled': True, 'lw_gate': spec['lw_gate'],
            'parameters': spec['parameters'], 'required': spec['required'], 'prompt': spec['prompt']}
    data.update(COMMON)
    return json.dumps(data, indent=4) + '\n'


for spec in ACTIONS:
    write(f"SKSE/Plugins/MantellaSoftware/data/actions/mantella_mlw_{spec['ident']}.json", action_file(spec))
print('followers records written:', len(ACTIONS), 'actions')
