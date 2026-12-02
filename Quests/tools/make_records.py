"""Writes the Quests module's plugin as Spriggit YAML (one quest with a player alias that re-registers its events on
every game load, and its MCM globals), its Mantella action file and its prompt rule. Run from the project root."""
import json, os

E = 'Mantella Living World - Quests.esp'
QUEST = ('000800', 'MLWQ_QuestMain', 'MLWQ_Main', 'Mantella Living World - Quests')
# form id, editor id, default (the Hub's MCM page Quests shows them)
GLOBALS = [('000810', 'MLWQ_On', 1), ('000811', 'MLWQ_AskQuestLines', 1), ('000812', 'MLWQ_AllowService', 0),
           ('000813', 'MLWQ_JournalFacts', 1), ('000814', 'MLWQ_PrivateGuild', 1),
           ('000815', 'MLWQ_GreetingFollowUp', 1), ('000816', 'MLWQ_FollowerObjective', 1)]


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, 'w', encoding='utf-8', newline='\n').write(text)


fid, eid, script, name = QUEST
props = '    - MutagenObjectType: ScriptObjectProperty\n      Name: PlayerRef\n      Object: 000014:Skyrim.esm\n'
for gid, geid, _ in GLOBALS:
    props += f'    - MutagenObjectType: ScriptObjectProperty\n      Name: {geid}\n      Object: {gid}:{E}\n'
write(f'esp/Quests/{eid} - {fid}_{E}.yaml',
      f"FormKey: {fid}:{E}\nEditorID: {eid}\nVirtualMachineAdapter:\n  Scripts:\n  - Name: {script}\n    Properties:\n{props}"
      f"  FileName: ''\n  Aliases:\n  - Property:\n      Name: ''\n      Object: {fid}:{E}\n      Alias: 0\n"
      f"    Scripts:\n    - Name: MLWQ_PlayerAlias\n"
      f"Name:\n  TargetLanguage: English\n  Value: {name}\nFlags:\n- StartGameEnabled\nNextAliasID: 1\n"
      f"Aliases:\n- Name: PlayerAlias\n  Flags: []\n  ForcedReference: 000014:Skyrim.esm\n  VoiceTypes: Null\n")
for gid, geid, value in GLOBALS:
    write(f'esp/Globals/{geid} - {gid}_{E}.yaml',
          f'MutagenObjectType: GlobalShort\nFormKey: {gid}:{E}\nEditorID: {geid}\nData: {value}\n')
write('esp/RecordData.yaml', f'ModKey: {E}\nGameRelease: SkyrimSE\nModHeader:\n  Flags:\n  - Small\n  Author: itsPigeon2000\n'
      '  Description: Mantella Living World - Quests. Mantella NPCs can say the game\'s own dialogue lines, so talking moves quests on.\n'
      '  MasterReferences:\n  - Master: Skyrim.esm\n    FileSize: 0\n')
write('esp/spriggit-meta.json', json.dumps({'PackageName': 'Spriggit.Yaml.Skyrim', 'Version': '0.40.0', 'Release': 'SkyrimSE', 'ModKey': E}, indent=2))

ACTION = {
    'identifier': 'mantella_mlwq_use_dialogue_line',
    'name': 'UseDialogueLine',
    'description': ("Say one of your numbered dialogue lines from the game, which carries out what that line does (hand "
                    "over an item, take or finish a job, move a quest on). Only a line from your list, only when the talk "
                    "has really reached it, at most one per reply."),
    'note': 'Needs Mantella Living World - Quests.',
    'key': 'UseDialogueLine',
    'enabled': True,
    'lw_gate': 'mlwq_lines=1',
    'parameters': {'line': {'type': 'string',
                            'description': 'The number of the dialogue line in your list (for example 2).'}},
    'required': ['line'],
    'prompt': "If the talk reaches one of your numbered dialogue lines and you go through with it now, begin your response with '{key}:'",
    'allowed_games': ['skyrim'],
    'requires_response': True,
    'is-interrupting': False,
    'allow_repeat': False,
    'one-on-one': True,
    'multi-npc': True,
    'radiant': False,
}
write(f"SKSE/Plugins/MantellaSoftware/data/actions/{ACTION['identifier']}.json", json.dumps(ACTION, indent=4) + '\n')

RULE = ("Numbered dialogue lines are the game's own lines an NPC could say to {player_name} right now. Follow one only when "
        "the talk truly comes to it, in your own words; UseDialogueLine with its number makes the game carry it out. Never "
        "claim a line's effect (an item handed over, a job taken or finished) without using it, and never use a line "
        "that is not in your list.")
write('SKSE/Plugins/MantellaSoftware/data/prompt_rules/45_quests.txt', RULE + '\n')
print('quests records written: 1 quest,', len(GLOBALS), 'globals, 1 action, 1 rule')
