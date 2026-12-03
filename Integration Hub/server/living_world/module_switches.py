"""Switches other modules read on the game side, kept in their own channel files (PapyrusUtil JSON,
{"int": {"switch": value}}). An on/off switch is 1 or 0 and a missing file or switch is on; a number switch has its own
default and range. The Hub only writes them: each module reads its own file with JsonUtil, so no module depends on the
Hub for these."""
import logging
import os

from . import lw_state

ON_OFF = None  # the maximum of an on/off switch (stored 1 or 0, default on)

# file -> (module, [(switch, label, what it does, default, maximum or ON_OFF)])
SWITCHES = {
    'missives_settings.json': ('Missives', [
        ('carry_count', 'Job givers see what you carry', 'The NPC who posted a job knows how much of the goods you have with you.', 1, ON_OFF),
        ('follower_jobs', 'Followers know your jobs', 'Followers know the board jobs you took and have not finished.', 1, ON_OFF),
    ]),
    'followers_settings.json': ('Followers', [
        ('orders', 'Standing orders', 'A follower remembers the standing orders you gave them.', 1, ON_OFF),
        ('party', 'Who else is in the party', 'A follower knows who else travels with you.', 1, ON_OFF),
        ('history', 'Time together', 'How long a follower has travelled with you and how they have grown with it.', 1, ON_OFF),
        ('waited', 'Left waiting, sent away', 'A follower remembers being told to wait or sent home, and for how long.', 1, ON_OFF),
        ('habits', 'Your habits', 'A follower notices habits of yours they have seen on the road.', 1, ON_OFF),
    ]),
    'survival_settings.json': ('Survival', [
        ('woke_together', 'Waking up together', 'The one who slept near you mentions the night when you both wake.', 1, ON_OFF),
        ('night_watch', 'Night watch', 'A follower kept watch while you slept outdoors and says so.', 1, ON_OFF),
        ('offer_food', 'NPCs may give you food', 'While anyone can see you are hungry, an NPC outside the party may hand you some food of their own.', 1, ON_OFF),
        ('innkeeper_nights', 'Innkeeper notices your nights', 'The innkeeper hears of your first nights at the inn (this many; 0 = never), and of a night after heavy drinking there.', 3, 10),
    ]),
    'world_settings.json': ('World', [
        ('undress_line', 'Tell NPCs how undressed you are', 'NPCs who can see you are told when you wear little or nothing.', 1, ON_OFF),
        ('debts_real', 'Typed debts and contracts are real', 'A debt or contract you type with "deal:" or an Absolute Command is offered to you in a box and then counts in the game.', 1, ON_OFF),
    ]),
}


def _clean(value, default: int, maximum) -> int:
    """A stored or ticked value as the game reads it: 1/0 for on/off, a whole number in 0..maximum otherwise."""
    if maximum is ON_OFF:
        return 1 if (value != 0 if isinstance(value, (int, float)) and not isinstance(value, bool) else bool(value)) else 0
    try:
        return min(maximum, max(0, int(value)))
    except (TypeError, ValueError):
        return default


def current(file_name: str) -> dict:
    """{switch: True/False for on/off, a number for a number switch}; missing ones have their default."""
    stored = lw_state._read(file_name).get('int') or {}
    out = {}
    for switch, _, _, default, maximum in SWITCHES[file_name][1]:
        value = _clean(stored.get(switch, default), default, maximum)
        out[switch] = bool(value) if maximum is ON_OFF else value
    return out


def _has_text(file_name: str) -> bool:
    try:
        return os.path.getsize(os.path.join(lw_state.DATA_DIR, file_name)) > 0
    except OSError:
        return False


def save(file_name: str, values: dict) -> bool:
    """Writes the file when a switch changed; True when written. Only this page's keys in its "int" map change:
    everything else in the file (other maps, lists the module ships, values edited by hand) is kept. Replaced in one
    step (lw_state.write_json). Never raises."""
    try:
        now = current(file_name)
        wanted = {switch: _clean(values.get(switch, now[switch]), default, maximum)
                  for switch, _, _, default, maximum in SWITCHES[file_name][1]}
        if wanted == {k: int(v) for k, v in now.items()}:
            return False
        data = lw_state._read(file_name, retry=True)  # a copy: the whole file as it is now
        if not data and _has_text(file_name):  # there but unreadable (a hand edit gone wrong): never replaced with less
            logging.getLogger('Mantella').warning(f"Living World: {file_name} could not be read; the switches were not saved")
            return False
        ints = data.get('int') if isinstance(data.get('int'), dict) else {}
        data['int'] = dict(ints, **wanted)
        lw_state.write_json(file_name, data)
        return True
    except Exception as e:
        logging.getLogger('Mantella').warning(f"Living World: could not save the {file_name} switches ({e})")
        return False


def _control(gr, file_name: str, switch: str, label: str, info: str, maximum):
    value = lambda f=file_name, s=switch: current(f)[s]
    if maximum is ON_OFF:
        return gr.Checkbox(value=value, label=label, info=info)
    return gr.Slider(value=value, minimum=0, maximum=maximum, step=1, label=label, info=info)


def switch_button_id(file_name: str) -> str:
    """The elem_id of a module's Save button, from its file name: missives_settings.json -> lw-b-switches-missives."""
    return 'lw-b-switches-' + file_name.removesuffix('.json').removesuffix('_settings')


def switch_tips() -> dict:
    """Hover text of every module's Save button (ui_help.button_tips), by elem_id."""
    return {switch_button_id(file_name): f"Saves only the {module} switches above, to the file the game reads. "
                                         "Applies the next time the game uses them."
            for file_name, (module, _) in SWITCHES.items()}


def build_settings(gr) -> None:
    """One section per module with its own Save button, so it never writes the other settings. Shown for every module:
    a switch of a module that is not installed does nothing."""
    from . import ui_help
    gr.HTML(ui_help.button_tips(switch_tips()))
    with gr.Accordion('Module switches', open=False):
        for file_name, (module, switches) in SWITCHES.items():
            gr.Markdown(f"{module}: applies the next time the game uses it.")
            controls = [_control(gr, file_name, switch, label, info, maximum) for switch, label, info, _, maximum in switches]
            said = gr.Markdown('')
            gr.Button(f'Save {module} switches', scale=0, min_width=160, elem_id=switch_button_id(file_name)).click(
                _saver(gr, file_name, [entry[0] for entry in switches]), inputs=controls, outputs=[said])


def _saver(gr, file_name: str, names: list):
    """The Save button's handler for one file: the controls' values, in the order of names."""
    from . import ui_overrides

    def store(*values):
        save(file_name, dict(zip(names, values)))
        return ui_overrides._notify(gr, 'Saved.')
    return store
