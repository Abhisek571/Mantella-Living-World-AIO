"""Writes Mantella - Direct AI Connect.esp as Spriggit YAML (Source/esp) plus the empty voice files the plugin's two
dialogue lines start with (Sound/Voice/Mantella - Direct AI Connect.esp/MantellaVoice00).

The plugin (light, masters Skyrim.esm and Mantella.esp) holds "clear" copies of Mantella's two dialogue topics. They
match Mantella's own (same quest, category, subtype, one line each with no conditions) except that each line's Audio
Output Override is MDAC_SOMDialogueClear: a fixed speaker mix (the same as vanilla SOMDialogue2D, equal in both ears)
that only fades with distance (the range and volume curve of vanilla SOMDialogue3DDefault, so only the direction
changes, never the loudness). Mantella's own lines use the headphone
direction model, which drops a voice beside or behind the player to almost one ear.

Build the .esp afterwards with the Spriggit wrapper, from the Mod Organizer 2 instance folder:
    bash tools/spriggit-cli.sh deserialize --InputPath "<this folder>/esp" --OutputPath "<DAC folder>/Mantella - Direct AI Connect.esp"
Run from anywhere: py -3 make_plugin.py
"""
import json
import os
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
DAC = os.path.dirname(HERE)
ESP_DIR = os.path.join(HERE, 'esp')
PLUGIN = 'Mantella - Direct AI Connect.esp'
MANTELLA_QUEST = '001827:Mantella.esp'  # MantellaDialogue, the quest Mantella's own dialogue topics belong to
VOICE_FOLDER = 'MantellaVoice00'  # the voice type Mantella gives every speaker while a line plays

SOUND_MODEL = {'id': 0x800, 'editorid': 'MDAC_SOMDialogueClear'}
# topic copies: (topic, line) FormIDs, EditorID, and the subtype of the Mantella topic each one copies
CLEAR_TOPICS = (
    {'topic': 0x801, 'line': 0x802, 'editorid': 'MDAC_ClearLine1', 'subtype': 'StandOnFurniture', 'subtype_name': 'STOF',
     'copies': '001D8A:Mantella.esp MantellaDialogueLine'},
    {'topic': 0x803, 'line': 0x804, 'editorid': 'MDAC_ClearLine2', 'subtype': 'DestroyObject', 'subtype_name': 'DEOB',
     'copies': '18B643:Mantella.esp MantellaDialogueLine2'},
)
# SOMDialogue2D's mix: channel 0 (a mono voice) to both front speakers alike; channels 1 and 2 keep a stereo file's sides
OUTPUT_CHANNELS = {
    'Channel0': {'L': 255, 'R': 255, 'C': 0, 'LFE': 100, 'RL': 100, 'RR': 100, 'BL': 100, 'BR': 100},
    'Channel1': {'L': 255, 'R': 0, 'C': 0, 'LFE': 0, 'RL': 255, 'RR': 0, 'BL': 255, 'BR': 0},
    'Channel2': {'L': 0, 'R': 255, 'C': 0, 'LFE': 0, 'RL': 0, 'RR': 255, 'BL': 0, 'BR': 255},
}
ATTENUATION = {
    'Unknown': 16091112,  # as in SOMDialogue3DDefault
    'MinDistance': 70,    # full volume up to here, as in SOMDialogue3DDefault
    'MaxDistance': 3000,  # silent from here, as in SOMDialogue3DDefault
    # volume in percent across the range, as in SOMDialogue3DDefault: a gentler curve (100, 80, 60, 35) made Mantella
    # voices up to 3x louder than vanilla dialogue at the same distance
    'Curve': (100, 50, 20, 5, 0),
}
REVERB_SEND = 20 / 255  # SOMDialogue3DDefault's reverb send
PLACEHOLDER_SECONDS = 0.5
PLACEHOLDER_RATE = 22050


def form_key(local_id: int) -> str:
    return f'{local_id:06X}:{PLUGIN}'


def info_file_name(quest_editorid: str, topic_editorid: str, line_id: int, response: int = 1) -> str:
    """The voice file name the game looks for (the Creation Kit's rule): quest and topic EditorIDs share 25 characters
    (quest at most 10 when they do not fit), then the line's FormID without its load-order byte, then the response."""
    quest_len, topic_len = len(quest_editorid), len(topic_editorid)
    if quest_len + topic_len > 25:
        if quest_len > 10:
            quest_len, topic_len = 10, 15
        else:
            topic_len = 25 - quest_len
    return f'{quest_editorid[:quest_len]}_{topic_editorid[:topic_len]}_{line_id & 0xFFFFFF:08X}_{response}'


def clear_file_names() -> list[str]:
    """The voice file names of the two clear lines, in topic order (1, 2)."""
    return [info_file_name('MantellaDialogue', topic['editorid'], topic['line']) for topic in CLEAR_TOPICS]


def write(path: str, text: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)


def sound_model_yaml() -> str:
    channels = ''.join(f'  {name}:\n' + ''.join(f'    {speaker}: {value}\n' for speaker, value in mix.items())
                       for name, mix in OUTPUT_CHANNELS.items())
    curve = '0x' + ''.join(f'{point:02X}' for point in ATTENUATION['Curve'])
    return (f"FormKey: {form_key(SOUND_MODEL['id'])}\nEditorID: {SOUND_MODEL['editorid']}\n"
            f"Data:\n  Flags:\n  - AttenuatesWithDistance\n  ReverbSendPercent: {REVERB_SEND!r}\n"
            f"OutputChannels:\n{channels}"
            f"Attenuation:\n  Unknown: {ATTENUATION['Unknown']}\n  MinDistance: {ATTENUATION['MinDistance']}\n"
            f"  MaxDistance: {ATTENUATION['MaxDistance']}\n  Curve: {curve}\n  Unknown2: 0x000000\n"
            f"Type: DefinedSpeakerOutput\n")


def topic_yaml(topic: dict) -> str:
    return (f"FormKey: {form_key(topic['topic'])}\nEditorID: {topic['editorid']}\nQuest: {MANTELLA_QUEST}\n"
            f"Category: Misc\nSubtype: {topic['subtype']}\nSubtypeName: {topic['subtype_name']}\n")


def line_yaml(topic: dict) -> str:
    """Mantella's line as it is (no conditions, one neutral response "..."), plus the Audio Output Override."""
    return (f"FormKey: {form_key(topic['line'])}\nFlags: {{}}\nTopic: {form_key(topic['topic'])}\nPreviousDialog: Null\n"
            f"FavorLevel: None\nResponses:\n- EmotionValue: 50\n  ResponseNumber: 1\n  Unknown2: 0x000000\n  Flags:\n"
            f"  - UseEmotionAnimation\n  Unknown3: 0x000000\n  Text:\n    TargetLanguage: English\n    Value: '...'\n"
            f"  ScriptNotes: ''\n  Edits: ''\nAudioOutputOverride: {form_key(SOUND_MODEL['id'])}\n")


def write_plugin_yaml() -> None:
    write(os.path.join(ESP_DIR, 'SoundOutputModels', f"{SOUND_MODEL['editorid']} - {SOUND_MODEL['id']:06X}_{PLUGIN}.yaml"),
          sound_model_yaml())
    for topic in CLEAR_TOPICS:
        folder = os.path.join(ESP_DIR, 'DialogTopics', f"{topic['editorid']} - {topic['topic']:06X}_{PLUGIN}")
        write(os.path.join(folder, 'RecordData.yaml'), topic_yaml(topic))
        write(os.path.join(folder, 'Responses', f"{topic['line']:06X}_{PLUGIN}.yaml"), line_yaml(topic))
    write(os.path.join(ESP_DIR, 'RecordData.yaml'),
          f'ModKey: {PLUGIN}\nGameRelease: SkyrimSE\nModHeader:\n  Flags:\n  - Small\n  Stats:\n    Version: 1.7\n'
          '  Author: itsPigeon2000\n'
          '  Description: Mantella - Direct AI Connect. Mantella voices that are equally clear in both ears.\n'
          '  MasterReferences:\n  - Master: Skyrim.esm\n    FileSize: 0\n  - Master: Mantella.esp\n    FileSize: 0\n')
    write(os.path.join(ESP_DIR, 'spriggit-meta.json'),
          json.dumps({'PackageName': 'Spriggit.Yaml.Skyrim', 'Version': '0.40.0', 'Release': 'SkyrimSE', 'ModKey': PLUGIN}, indent=2))


def write_placeholder_voices() -> list[str]:
    """A short silent .wav under each clear line's voice file name, so the folder the game reads exists from the start
    (as Mantella ships its own two). Returns the paths written."""
    folder = os.path.join(DAC, 'Sound', 'Voice', PLUGIN, VOICE_FOLDER)
    os.makedirs(folder, exist_ok=True)
    frames = b'\x00\x00' * int(PLACEHOLDER_RATE * PLACEHOLDER_SECONDS)
    written = []
    for name in clear_file_names():
        path = os.path.join(folder, name + '.wav')
        with wave.open(path, 'wb') as out:
            out.setnchannels(1)
            out.setsampwidth(2)
            out.setframerate(PLACEHOLDER_RATE)
            out.writeframes(frames)
        written.append(path)
    return written


if __name__ == '__main__':
    write_plugin_yaml()
    voices = write_placeholder_voices()
    print(f'{PLUGIN} records written: 1 sound output model, 2 topics with 1 line each; voice files: '
          + ', '.join(os.path.basename(p) for p in voices))
