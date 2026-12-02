"""The Annoyances page of the Living World tab: the MCM's Annoyances groups, one tick each, saved to the file the
game reads (annoyances.GROUP_FILE). Shown in Simple and Advanced."""
import html

from . import annoyances, ui_help

INTRO = ('Untick the kinds of NPC behaviour you do not want, then press Save.',
         "The same nine switches as the Annoyances page of the MCM. Each one sets every matching setting of your "
         "installed modules at once; single settings stay on their own pages. With Gossip and reputation off, a witness "
         "still reacts to a killing they just watched. The last change wins, here or in the MCM. "
         "Never changed here: the Yes/No before a scene or a quest line, the child check, and the Yes/No before paying "
         "or borrowing.")
WHEN_APPLIED = 'Ticked: allowed. Unticked: stopped. The game takes changes after the next loading screen, or when you open or close the MCM.'
SAVED = 'Saved. The game takes it after the next loading screen, or when you open or close the MCM.'
NOT_SAVED = 'Not saved: the file could not be written. Check that the game folder is not read-only.'
BUTTON_TIPS = {  # hover text (ui_help.button_tips), by elem_id
    'lw-b-save-annoyances': "Saves every tick on this page to the file the game reads. The game takes it after the "
                            "next loading screen, or when you open or close the MCM.",
}
SOURCE_LINES = {
    annoyances.PAGE: 'Last changed on this page.',
    'mcm': 'Last changed in the MCM.',
    '': 'Shown as the game last set them (or the defaults, before the game has run with this version).',
}


def source_line() -> str:
    """Where the choice shown came from, in one line."""
    return SOURCE_LINES.get(annoyances.changed_by(), SOURCE_LINES[''])


def affects_html(group: str, installed: set, detectable: set) -> str:
    """The modules a group changes; one this tab can tell is not installed is faded and says so."""
    def name_html(module):
        if module in detectable and module not in installed:
            return f'<span style="opacity:.55">{html.escape(module)} (not installed)</span>'
        return html.escape(module)
    names = ', '.join(name_html(module) for module in annoyances.GROUP_MODULES.get(group, ()))
    return f'<div style="margin:-4px 0 10px;font-size:.88em;opacity:.85">Affects: {names}</div>'


def save(names: list, values: tuple) -> str:
    """The Save button: every tick, in the order of names."""
    return SAVED if annoyances.save_groups(dict(zip(names, values))) else NOT_SAVED


def build_page(gr, installed_fn=lambda: set(), detectable: set = frozenset()) -> None:
    """installed_fn: the module names installed now (called on every page load); detectable: the names it can see."""
    from . import ui_overrides
    gr.HTML(ui_help.intro(*INTRO))
    gr.HTML(ui_help.button_tips(BUTTON_TIPS))
    gr.HTML(f'<div class="lw-about">{html.escape(WHEN_APPLIED)}</div>')
    source = gr.Markdown(ui_help.safe(source_line))
    boxes = []
    groups = annoyances.displayed_groups()
    for name, label, default, stops in groups:
        boxes.append(gr.Checkbox(value=ui_help.safe(lambda group=name: annoyances.group_values()[group], default),
                                 label=label, info=stops))
        gr.HTML(ui_help.safe(lambda group=name: affects_html(group, installed_fn(), detectable)))
    said = gr.Markdown('')
    names = [name for name, *_ in groups]

    def store(*values):
        text = save(names, values)
        return (ui_overrides._notify(gr, text) if text == SAVED else text), source_line()
    with gr.Row():
        gr.Button('Save', variant='primary', scale=0, min_width=160, elem_id='lw-b-save-annoyances').click(store, inputs=boxes, outputs=[said, source],
                                                                           show_api=False)
