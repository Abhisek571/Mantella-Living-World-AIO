"""Who each NPC's knowledge lines name, for the game side's dead check (knowledge that names dead people stays true).
Reads npc_knows from data/lore.sqlite and the named people of data/profiles.json (the same matching Mantella's side
uses, knowledge.people_named), and writes SKSE/Plugins/StorageUtilData/MantellaLivingWorld/knowledge_mentions.json:
{"stringList": {"<speaker base id>": ["<name>|<base id>", ...]}}. When an NPC joins a talk, MLWK_Checks looks up
their list and writes whether each named person is dead ("dead:<base id>").

usage: python tools/build_mentions.py        Only stdlib."""
import json
import os
import pathlib
import sqlite3
import sys
from contextlib import closing

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'server'))
from lw_knowledge import knowledge as K  # noqa: E402

OUT = os.path.join(ROOT, 'SKSE', 'Plugins', 'StorageUtilData', 'MantellaLivingWorld', 'knowledge_mentions.json')


def build(db_path):
    """{speaker base id: sorted ["name|base id"]} for every NPC whose lines name someone with a profile."""
    uri = pathlib.Path(os.path.abspath(db_path)).as_uri() + '?mode=ro'  # read-only: never a new empty file
    out = {}
    with closing(sqlite3.connect(uri, uri=True)) as con:
        for npc, base, text in con.execute("SELECT npc, base_id, text FROM npc_knows").fetchall():
            base = (base or '').strip().upper()
            if len(base) < 6:
                continue  # the game side names the NPC by 6 hex digits
            for name, named_base in K.people_named(text, npc):
                out.setdefault(base[-6:], set()).add(f"{name}|{named_base[-6:]}")
    return {base: sorted(names) for base, names in sorted(out.items())}


if __name__ == '__main__':
    mentions = build(os.path.join(ROOT, 'data', 'lore.sqlite'))
    with open(OUT, 'w', encoding='utf-8', newline='\n') as f:
        json.dump({'stringList': mentions}, f, indent=1, ensure_ascii=False)
    print(f"{len(mentions)} NPCs name {sum(len(v) for v in mentions.values())} people")
