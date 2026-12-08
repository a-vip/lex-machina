#!/usr/bin/env python3
"""
SovDash Case Law -> Lex Machina Automated Corpus & Catalog Sync

Pulls verified high-authority landmark AI judicial rulings from
https://raw.githubusercontent.com/a-vip/sovdash-caselaw-engine/main/dist/lex-machina-pack.json
(or --local-pack on local dev), deduplicates by instrument id / path / primary document symbol,
merges structured judicial dossiers into src/ingest/global_dossiers_v4.json, and registers
new precedents in src/catalog.json so Lex Machina's corpus and edge MCP stay continuously enriched.
"""

from __future__ import annotations

import argparse
import json
import re
import urllib.request
from pathlib import Path

PACK_URL = "https://raw.githubusercontent.com/a-vip/sovdash-caselaw-engine/main/dist/lex-machina-pack.json"


def norm_key(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (value or "").lower())


def load_pack(pack_url: str, local_pack: str | None) -> dict:
    if local_pack:
        p = Path(local_pack)
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8"))
    req = urllib.request.Request(
        pack_url,
        headers={"User-Agent": "LexMachina-SovDash-Sync/1.0 (+https://github.com/a-vip/lex-machina)"},
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", default="src/catalog.json")
    parser.add_argument("--dossiers", default="src/ingest/global_dossiers_v4.json")
    parser.add_argument("--pack-url", default=PACK_URL)
    parser.add_argument("--local-pack", default="")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[2]
    catalog_path = repo_root / args.catalog
    dossiers_path = repo_root / args.dossiers

    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    dossiers = json.loads(dossiers_path.read_text(encoding="utf-8")) if dossiers_path.exists() else {}
    pack = load_pack(args.pack_url, args.local_pack or None)

    instruments = catalog.get("instruments", [])
    by_id = {inst["id"]: inst for inst in instruments if inst.get("id")}
    by_path = {inst["path"]: inst for inst in instruments if inst.get("path")}
    existing_symbols = {
        norm_key(v.get("document_symbol", ""))
        for inst in instruments
        for v in inst.get("versions", [])
        if v.get("document_symbol")
    }
    existing_titles = {norm_key(inst.get("short_title", "")) for inst in instruments if inst.get("short_title")}

    added_insts = 0
    updated_dossiers = 0

    for entry in pack.get("catalogEntries", []):
        eid = entry.get("id", "")
        epath = entry.get("path", "")
        if not eid or not epath:
            continue

        # Ensure dossier articles always stay up-to-date for SovDash-sourced cases
        stage = entry.get("versions", [{}])[0].get("stage", "judgment_final")
        dkey = f"{eid}::{stage}"
        if dkey in pack.get("dossierArticles", {}):
            dossiers[dkey] = pack["dossierArticles"][dkey]
            updated_dossiers += 1

        sym = norm_key(entry.get("citation", ""))
        stitle = norm_key(entry.get("short_title", ""))

        if eid in by_id or epath in by_path:
            target = by_id.get(eid) or by_path.get(epath)
            # Refresh safe metadata without stripping manual cross-references
            target["authority_score"] = entry.get("authority_score", target.get("authority_score"))
            target["citation"] = entry.get("citation", target.get("citation"))
            target["bluebook_citation"] = entry.get("bluebook_citation", target.get("bluebook_citation"))
            continue

        if (sym and sym in existing_symbols) or (stitle and stitle in existing_titles):
            continue

        instruments.append(entry)
        by_id[eid] = entry
        by_path[epath] = entry
        if sym:
            existing_symbols.add(sym)
        if stitle:
            existing_titles.add(stitle)
        added_insts += 1

    catalog["instruments"] = instruments
    catalog_path.write_text(json.dumps(catalog, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    dossiers_path.write_text(json.dumps(dossiers, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        f"[sovdash-sync] Catalog instruments: {len(instruments)} (+{added_insts} new SovDash precedents), "
        f"Dossiers updated: {updated_dossiers}"
    )


if __name__ == "__main__":
    main()
