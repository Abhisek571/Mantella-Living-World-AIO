"""Writes the Touch module's plugin as Spriggit YAML: one quest running MLWT_Touch and MLWT_Consent, with a player alias that
re-registers its events on every game load, and the MLWT_PartnerSees setting. No masters besides Skyrim.esm: the touch mods are only heard through
their mod events. Run from the project root."""
import json, os

E = 'Mantella Living World - Touch.esp'


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, 'w', encoding='utf-8', newline='\n').write(text)


write(f'esp/Quests/MLWT_QuestTouch - 000800_{E}.yaml',
      f"FormKey: 000800:{E}\nEditorID: MLWT_QuestTouch\nVirtualMachineAdapter:\n  Scripts:\n  - Name: MLWT_Touch\n    Properties:\n"
      f"    - MutagenObjectType: ScriptObjectProperty\n      Name: PlayerRef\n      Object: 000014:Skyrim.esm\n"
      f"    - MutagenObjectType: ScriptObjectProperty\n      Name: PartnerSees\n      Object: 000801:{E}\n"
      f"  - Name: MLWT_Consent\n    Properties:\n"
      f"    - MutagenObjectType: ScriptObjectProperty\n      Name: PlayerRef\n      Object: 000014:Skyrim.esm\n  FileName: ''\n"
      f"  Aliases:\n  - Property:\n      Name: ''\n      Object: 000800:{E}\n      Alias: 0\n    Scripts:\n    - Name: MLWT_PlayerAlias\n"
      f"Name:\n  TargetLanguage: English\n  Value: Mantella Living World - Touch\nFlags:\n- StartGameEnabled\nNextAliasID: 1\n"
      f"Aliases:\n- Name: PlayerAlias\n  Flags: []\n  ForcedReference: 000014:Skyrim.esm\n  VoiceTypes: Null\n")
# Settings (console: set MLWT_PartnerSees to 0 turns off partners who saw a kiss).
write(f'esp/Globals/MLWT_PartnerSees - 000801_{E}.yaml',
      f'MutagenObjectType: GlobalShort\nFormKey: 000801:{E}\nEditorID: MLWT_PartnerSees\nData: 1\n')
write('esp/RecordData.yaml', f'ModKey: {E}\nGameRelease: SkyrimSE\nModHeader:\n  Flags:\n  - Small\n  Author: itsPigeon2000\n'
      '  Description: Mantella Living World - Touch. NPCs know when you pat, poke, kiss or hug them.\n'
      '  MasterReferences:\n  - Master: Skyrim.esm\n    FileSize: 0\n')
write('esp/spriggit-meta.json', json.dumps({'PackageName': 'Spriggit.Yaml.Skyrim', 'Version': '0.40.0', 'Release': 'SkyrimSE', 'ModKey': E}, indent=2))
print('touch records written: 1 quest, 1 global')
