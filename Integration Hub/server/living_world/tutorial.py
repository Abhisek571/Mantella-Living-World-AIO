"""Tutorials for the Living World tab: a Tutorial button at the top of each page shows or hides that page's steps, and the
Help page holds Getting started plus every page's steps. Nothing opens by itself; every panel starts closed."""

GETTING_STARTED = ('Getting started', [
    "Status: check that every module you installed is green. A yellow line says what to fix.",
    "Player: pick a preset or describe your character, then press Save player description. Every NPC sees you this way.",
    "Talk to someone in the game. Then open NPCs, pick your save and that NPC: their bio, situation and memories are there.",
    "Change what you like and save it. Changes are used from the next conversation (Apply now loads a bio at once).",
    "Settings: choose intimacy, memory size and knowledge, then Save settings. Annoyances: untick what you do not want.",
    "Simple shows what most players use. Advanced adds cost and prompt details, fine-tuning and tools for all NPCs at "
    "once. You can ignore it.",
])

PAGES = {
    'Status': ('How the Status page works', [
        "Each module has a colour: green works, yellow needs your attention (the line says what to do), grey is not "
        "installed.",
        "Press Check again after you change something in the game or in Mantella.",
        "The cost line under the map is what the replies of this session cost.",
        "What each module does: a short description of every module.",
        "Advanced adds the cost of each reply and what the model received on the last reply.",
    ]),
    'NPCs': ('How the NPCs page works', [
        "Pick your save (your character) and an NPC; type to search. Tick Only who remembers you to list the NPCs you "
        "have talked to.",
        "Personality: edit the bio, pick a voice and press Save bio. Apply now loads it into the running Mantella. "
        "Optimize with AI tidies a rough bio; Fill everything turns a pasted mod page into a draft for every section.",
        "Keep other versions of a bio: name it and press Save as preset. The Version list switches between them.",
        "Background: race, sex, role, religion, what they care about, custom lines and flags. Press Save background.",
        "Now: their situation as they believe it, in this save. Edit it and tick Lock to keep your text.",
        "Memories: search, edit, hide or delete what they remember, or add a memory yourself.",
        "Commands: release an Absolute Command, or make them forget something.",
        "An NPC who is not in the list (a mod follower): use Add an NPC who is not in the list.",
        "All of this changes what they believe, never the game.",
    ]),
    'Player': ('How the Player page works', [
        "Pick a preset, or write who you are, how you look and what people say about you.",
        "Optimize with AI turns rough notes into a description: press Use this, then Save.",
        "Press Save player description. It is used from the next conversation.",
        "Save as my preset keeps your description for later. Reset player description goes back to the default "
        "(Traveller).",
    ]),
    'Annoyances': ('How the Annoyances page works', [
        "Each tick is one kind of NPC behaviour, with the modules it affects under it.",
        "Untick what you do not want, then press Save.",
        "The game takes the change after the next loading screen, or when you open or close the MCM.",
        "The same switches are in the MCM; whichever you changed last wins.",
    ]),
    'Events': ('How the Events page works', [
        "Custom events: the events you added in the game, newest first. Pick one to edit it or take it back.",
        "Absolute commands: the orders you gave with the Absolute Command hotkey (G), per save. Release one on the NPCs "
        "page, under Commands.",
        "Advanced adds deleting every NPC's memories in one save.",
    ]),
    'World Knowledge': ('How the World Knowledge page works', [
        "Knowledge packs are sets of facts NPCs can know. Mods can ship packs; you can make your own.",
        "Pick a pack to turn it on or off, export it or delete it. New pack and Import a pack add one.",
        "Facts: pick a fact of the pack, edit it and press Save fact. A fact with problems is never used; the Problems "
        "column says why.",
        "Named groups and Budget are for pack makers; most players leave them alone.",
    ]),
    'Settings': ('How the Settings page works', [
        "What NPCs are told: who can be offered intimacy, and whether NPCs know your fame, bounty and deeds.",
        "Memory: how much each talk remembers for close NPCs and for everyone else, older memories and the follower "
        "diary.",
        "Knowledge: what NPCs know about Skyrim, their knowledge levels and the Dragonborn secret.",
        "Press Save settings. Strangers and claims and Module switches have their own Save buttons.",
        "Export and import: back up or move your overrides, memories and settings in one zip.",
    ]),
}

BUTTON, HIDE = 'Tutorial', 'Hide tutorial'
BUTTON_TIP = 'Shows or hides the steps for using this page. Changes nothing.'


def steps_markdown(title: str, steps) -> str:
    """A tutorial as Markdown: its title and numbered steps."""
    return f"**{title}**\n\n" + '\n'.join(f"{n}. {step}" for n, step in enumerate(steps, 1))


def page_markdown(page: str) -> str:
    """The steps of a page, or '' for a page without a tutorial."""
    found = PAGES.get(page)
    return steps_markdown(*found) if found else ''


def button_id(page: str) -> str:
    """The Tutorial button's elem_id, one per page: 'World Knowledge' -> lw-b-tutorial-world-knowledge."""
    return 'lw-b-tutorial-' + '-'.join(page.lower().split())


def toggle(shown):
    """The click of a Tutorial button: (panel visible, button label, new state)."""
    now = not shown
    return now, (HIDE if now else BUTTON)


def button(gr, page: str) -> None:
    """The Tutorial button and its closed panel, at the top of a page; nothing for a page without a tutorial."""
    text = page_markdown(page)
    if not text:
        return
    from . import ui_help
    shown = gr.State(False)
    gr.HTML(ui_help.button_tips({button_id(page): BUTTON_TIP}))
    with gr.Row():
        btn = gr.Button(BUTTON, size='sm', scale=0, min_width=130, elem_id=button_id(page))
    with gr.Column(visible=False, elem_classes=['lw-tutorial']) as panel:
        gr.Markdown(text)

    def click(state):
        now, label = toggle(state)
        return gr.update(visible=now), gr.update(value=label), now
    btn.click(click, inputs=[shown], outputs=[panel, btn, shown], show_api=False)


def build_help(gr) -> None:
    """The Help page: Getting started, then every page's tutorial in a closed section."""
    gr.Markdown(steps_markdown(*GETTING_STARTED))
    for page, (title, steps) in PAGES.items():
        with gr.Accordion(page, open=False):
            gr.Markdown(steps_markdown(title, steps))
