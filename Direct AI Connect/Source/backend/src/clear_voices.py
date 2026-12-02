# Part of Mantella - Direct AI Connect (not in stock Mantella). Distributed under AGPL-3.0-or-later; see
# SOURCE-AND-LICENSES.txt.
"""Clear Mantella voices: each voice line is also saved for the clear copies of Mantella's two dialogue lines in
Mantella - Direct AI Connect.esp. Those lines play a voice equally in both ears and only fade with distance, instead of
dropping a speaker beside or behind the player to almost one ear.

The game asks for it in each request (KEY_CLEAR_TOPICS, true only when the plugin's clear lines are loaded). The setting
lives in SKSE/Plugins/StorageUtilData/MantellaLivingWorld/voices.json, {"int": {"clear_voices": 1}}, written by the
Mantella Living World Settings page; a missing file or key means on, 0 means off. When it applies, the stock voice files
(written first, unchanged) are copied to the clear lines' names in the plugin's voice folder, and the reply names the
clear line (topic 3 for 1, 4 for 2). Otherwise nothing here touches a file and the reply is stock.
"""
import json
import os
import shutil

PLUGIN = 'Mantella - Direct AI Connect.esp'
KEY_CLEAR_TOPICS = 'mdac_clear_topics'  # request key: the game has the clear lines loaded
SETTING_KEY = 'clear_voices'
# Mantella runs with SKSE/Plugins/MantellaSoftware as its working folder
DEFAULT_SETTINGS_PATH = os.path.join('..', 'StorageUtilData', 'MantellaLivingWorld', 'voices.json')
MANTELLA_VOICE_FOLDER = 'MantellaVoice00'  # Gameable.MANTELLA_VOICE_FOLDER
# topic id the game sent -> (stock voice file name, clear voice file name, topic id of the clear line)
TOPICS = {
    1: ('MantellaDi_MantellaDialogu_00001D8B_1', 'MantellaDi_MDAC_ClearLine1_00000802_1', 3),
    2: ('MantellaDi_MantellaDialogu_0018B644_1', 'MantellaDi_MDAC_ClearLine2_00000804_1', 4),
}
VOICE_EXTENSIONS = ('.wav', '.lip')

_memo: dict = {}  # full path -> ((mtime_ns, size), on): read again only when the file changed on disk


def parse_setting(data) -> bool:
    """On unless the file's "int" section (or its top level) holds clear_voices as a whole number 0 (or false)."""
    if not isinstance(data, dict):
        return True
    section = data.get('int') if isinstance(data.get('int'), dict) else data
    values = {str(key).lower(): value for key, value in section.items()}
    value = values.get(SETTING_KEY)
    if isinstance(value, (bool, int)):
        return bool(value)
    return True


def setting_on(path: str | None = None) -> bool:
    """The setting as the file says it now (on when the file is missing or cannot be read)."""
    full = os.path.abspath(path or DEFAULT_SETTINGS_PATH)
    try:
        stat = os.stat(full)
    except OSError:
        return True
    signature = (stat.st_mtime_ns, stat.st_size)
    cached = _memo.get(full)
    if cached and cached[0] == signature:
        return cached[1]
    try:
        with open(full, 'rb') as file:
            on = parse_setting(json.loads(file.read().decode('utf-8-sig')))
    except (OSError, ValueError, RecursionError):
        on = True
    _memo[full] = (signature, on)
    return on


def wanted(input_json: dict, path: str | None = None) -> bool:
    """The game has the clear lines loaded and the setting is on."""
    return input_json.get(KEY_CLEAR_TOPICS) is True and setting_on(path)


def voice_subfolder(config, speaker) -> str:
    """The voice type folder the stock code wrote into (Skyrim.prepare_sentence_for_game)."""
    if getattr(config, 'save_audio_data_to_character_folder', False):
        return speaker.in_game_voice_model
    return MANTELLA_VOICE_FOLDER


def clear_folder(config, subfolder: str) -> str:
    """The plugin's voice folder, next to Mantella.esp's (config.mod_path ends in Sound/Voice/Mantella.esp)."""
    voice_root = os.path.dirname(os.path.normpath(config.mod_path))
    return os.path.join(voice_root, PLUGIN, subfolder)


def copy_voice_files(stock_folder: str, target_folder: str, stock_name: str, clear_name: str) -> bool:
    """Copies <stock_name>.wav and .lip to <clear_name> in target_folder. A clear .lip with no stock one beside the
    new .wav is removed, so an old line's lip movement never plays with a new voice. True when the .wav was copied."""
    stock_wav = os.path.join(stock_folder, stock_name + '.wav')
    if not os.path.isfile(stock_wav):
        return False
    os.makedirs(target_folder, exist_ok=True)
    for extension in VOICE_EXTENSIONS:
        source = os.path.join(stock_folder, stock_name + extension)
        target = os.path.join(target_folder, clear_name + extension)
        if os.path.isfile(source):
            shutil.copyfile(source, target)
        elif os.path.isfile(target):
            os.remove(target)
    return True


def after_stock_write(input_json: dict, config, sentence, topic_id: int, settings_path: str | None = None) -> int:
    """Called right after the stock code saved a sentence's voice files. Returns the topic id for the reply: the clear
    line's when its files were saved, else topic_id unchanged (and no file touched)."""
    names = TOPICS.get(topic_id)
    if names is None or not wanted(input_json, settings_path):
        return topic_id
    if not os.path.exists(getattr(sentence, 'voice_file', '') or ''):
        return topic_id  # the stock code saved nothing for this sentence
    stock_name, clear_name, clear_topic = names
    subfolder = voice_subfolder(config, sentence.speaker)
    try:
        copied = copy_voice_files(os.path.join(config.mod_path, subfolder), clear_folder(config, subfolder), stock_name, clear_name)
    except OSError:
        return topic_id  # the stock line still plays
    return clear_topic if copied else topic_id
