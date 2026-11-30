"""9-Table Event-Sourced SQLite World Database, Game-Engine Snapshot & Felt-Style Story Sifter."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from .models import FirewallGuard
from .world_graph import analyze_world_networks

WORLD_DB_TABLES = (
    "realms",
    "topology",
    "races_domains",
    "ecology_beasts",
    "pantheon_faiths",
    "factions_shadows",
    "academia_craft",
    "actors_social",
    "event_ledger",
)


def persist_world_db_sqlite(
    state: dict[str, Any],
    sqlite_path: Path,
    json_snapshot_path: Path | None = None,
) -> dict[str, Any]:
    """Persist the complete 9-table world state to SQLite + game-ready sanitized JSON snapshot."""
    sqlite_path.parent.mkdir(parents=True, exist_ok=True)
    if sqlite_path.exists():
        sqlite_path.unlink()

    wdb = state["world_db"]
    conn = sqlite3.connect(str(sqlite_path))
    try:
        cur = conn.cursor()
        cur.executescript(
            """
            CREATE TABLE realms (id TEXT PRIMARY KEY, name TEXT, access_tier TEXT, discovered INTEGER, discovery_year INTEGER, payload TEXT);
            CREATE TABLE topology (id TEXT PRIMARY KEY, name TEXT, realm_id TEXT, layer_type TEXT, live_map_version INTEGER, payload TEXT);
            CREATE TABLE races_domains (id TEXT PRIMARY KEY, name TEXT, payload TEXT);
            CREATE TABLE ecology_beasts (id TEXT PRIMARY KEY, kind TEXT, name TEXT, realm_id TEXT, payload TEXT);
            CREATE TABLE pantheon_faiths (id TEXT PRIMARY KEY, name TEXT, tier TEXT, origin TEXT, payload TEXT);
            CREATE TABLE factions_shadows (id TEXT PRIMARY KEY, kind TEXT, name TEXT, payload TEXT);
            CREATE TABLE academia_craft (id TEXT PRIMARY KEY, name TEXT, unlocked INTEGER, progress REAL, payload TEXT);
            CREATE TABLE actors_social (id TEXT PRIMARY KEY, kind TEXT, name TEXT, status TEXT, payload TEXT);
            CREATE TABLE event_ledger (seq INTEGER PRIMARY KEY AUTOINCREMENT, tick INTEGER, year INTEGER, kind TEXT, source TEXT, severity TEXT, title TEXT, payload TEXT);
            CREATE INDEX idx_ev_tick ON event_ledger(tick);
            CREATE INDEX idx_ev_kind ON event_ledger(kind);
            CREATE INDEX idx_ev_src ON event_ledger(source);
            """
        )
        for rid, r in wdb["realms"].items():
            cur.execute("INSERT INTO realms VALUES (?,?,?,?,?,?)", (rid, r["name"], r.get("access_tier", "open"), int(bool(r.get("discovered", True))), int(r.get("discovery_year", 0)), json.dumps(r, ensure_ascii=False)))
        for tid, t in wdb["topology"].items():
            cur.execute("INSERT INTO topology VALUES (?,?,?,?,?,?)", (tid, t["name"], t.get("realm_id", ""), t.get("layer_type", "region"), int(t.get("live_map_version", 1)), json.dumps(t, ensure_ascii=False)))
        for rtid, rt in wdb["races_domains"].items():
            cur.execute("INSERT INTO races_domains VALUES (?,?,?)", (rtid, rt["name"], json.dumps(rt, ensure_ascii=False)))
        for cid, c in wdb["ecology_beasts"]["sapient_clans"].items():
            cur.execute("INSERT INTO ecology_beasts VALUES (?,?,?,?,?)", (cid, "sapient_clan", c["name"], c.get("realm_id", ""), json.dumps(c, ensure_ascii=False)))
        for wid, w in wdb["ecology_beasts"]["wild_species"].items():
            cur.execute("INSERT INTO ecology_beasts VALUES (?,?,?,?,?)", (wid, "wild_species", w["name"], w.get("realm_id", ""), json.dumps(w, ensure_ascii=False)))
        for pid, p in wdb["pantheon_faiths"].items():
            cur.execute("INSERT INTO pantheon_faiths VALUES (?,?,?,?,?)", (pid, p["name"], p.get("tier", "regional"), p.get("origin", "canon"), json.dumps(p, ensure_ascii=False)))
        for fid, f in state["factions"].items():
            cur.execute("INSERT INTO factions_shadows VALUES (?,?,?,?)", (fid, "surface_faction", f["name"], json.dumps(f, ensure_ascii=False)))
        for sid, s in wdb["factions_shadows"]["shadow_triads"].items():
            cur.execute("INSERT INTO factions_shadows VALUES (?,?,?,?)", (f"TRIAD-{sid}", "shadow_triad", s["name"], json.dumps(s, ensure_ascii=False)))
        for aid, a in wdb["academia_craft"].items():
            cur.execute("INSERT INTO academia_craft VALUES (?,?,?,?,?)", (aid, a["name"], int(bool(a.get("unlocked"))), float(a.get("progress", 0.0)), json.dumps(a, ensure_ascii=False)))
        for aid, a in state["actors"].items():
            cur.execute("INSERT INTO actors_social VALUES (?,?,?,?,?)", (aid, "actor", a["name"], a["status"], json.dumps(a, ensure_ascii=False)))
        for eid, e in wdb["actors_social"]["social_edges"].items():
            cur.execute("INSERT INTO actors_social VALUES (?,?,?,?,?)", (eid, "social_edge", e.get("kind", "ally"), "active", json.dumps(e, ensure_ascii=False)))
        for ev in state["events"]:
            cur.execute(
                "INSERT INTO event_ledger (tick, year, kind, source, severity, title, payload) VALUES (?,?,?,?,?,?,?)",
                (int(ev.get("tick", 0)), int(ev.get("year", 0)), str(ev.get("kind", "")), str(ev.get("source", "")), str(ev.get("severity", "normal")), str(ev.get("title", "")), json.dumps(ev, ensure_ascii=False)),
            )
        conn.commit()
    finally:
        conn.close()

    fw_hits_count = 0
    if json_snapshot_path is not None:
        fw = FirewallGuard(state["meta"].get("forbidden_terms"))
        snap = {
            "schema_version": "1.0.0", "run_id": state["run_id"], "pack_id": state["pack_id"],
            "year": state["year_int"], "clocks": state["clocks"],
            "tables": {
                "realms": wdb["realms"], "topology": wdb["topology"],
                "races_domains": wdb["races_domains"], "ecology_beasts": wdb["ecology_beasts"],
                "pantheon_faiths": wdb["pantheon_faiths"], "factions_shadows": wdb["factions_shadows"],
                "academia_craft": wdb["academia_craft"], "actors_social": wdb["actors_social"],
                "epistemic_graph": wdb["epistemic_graph"], "legacy_scars": state["legacy_scars"],
                "causal_chains": state["causal_chains"], "black_swan_log": state["black_swan_log"],
            },
        }
        clean_txt, hits = fw.sanitize(json.dumps(snap, ensure_ascii=False, indent=2))
        fw_hits_count = len(hits)
        clean_obj = json.loads(clean_txt)
        clean_obj["firewall_hits"] = fw_hits_count
        json_snapshot_path.write_text(json.dumps(clean_obj, ensure_ascii=False, indent=2), encoding="utf-8")

    return {
        "sqlite_path": str(sqlite_path),
        "sqlite_kb": round(sqlite_path.stat().st_size / 1024.0, 1),
        "snapshot_path": str(json_snapshot_path) if json_snapshot_path else None,
        "table_count": len(WORLD_DB_TABLES),
        "event_rows": len(state["events"]),
        "firewall_hits": fw_hits_count,
    }


def sift_stories(sqlite_path: Path, state: dict[str, Any]) -> dict[str, Any]:
    """Felt-style SQLite Story Sifter: query event_ledger + NetworkX to extract arcs & biographies."""
    wdb = state["world_db"]
    net = analyze_world_networks(state)
    conn = sqlite3.connect(str(sqlite_path))
    try:
        cur = conn.cursor()
        by_kind = dict(cur.execute("SELECT kind, COUNT(*) FROM event_ledger GROUP BY kind ORDER BY COUNT(*) DESC").fetchall())
        major_arcs = [
            {"tick": r[0], "year": r[1], "kind": r[2], "title": r[3], "summary": json.loads(r[4]).get("summary", "")}
            for r in cur.execute(
                "SELECT tick, year, kind, title, payload FROM event_ledger WHERE kind IN "
                "('realm_discovery','academia_unlock','attractor_fuse','causal_backbite','missing_returned','heritage_resurfaced') "
                "ORDER BY tick ASC LIMIT 40"
            ).fetchall()
        ]
        emergent_gods = [
            {"id": r[0], "name": r[1], "tier": r[2], "payload": json.loads(r[3])}
            for r in cur.execute("SELECT id, name, tier, payload FROM pantheon_faiths WHERE origin='emergent'").fetchall()
        ]
        unlocked_academia = [
            {"id": r[0], "name": r[1], "payload": json.loads(r[2])}
            for r in cur.execute("SELECT id, name, payload FROM academia_craft WHERE unlocked=1").fetchall()
        ]
        all_rows = cur.execute("SELECT tick, year, kind, title, payload FROM event_ledger ORDER BY tick ASC").fetchall()
    finally:
        conn.close()

    arcs_map = wdb["actors_social"]["personal_arcs"]
    bios: dict[str, dict[str, Any]] = {}
    for cid, act in state["actors"].items():
        pa = arcs_map.get(cid, {})
        rel = [
            {"tick": t, "year": y, "kind": k, "title": ttl}
            for t, y, k, ttl, ps in all_rows if cid in (json.loads(ps).get("actors") or [])
        ]
        bios[cid] = {
            "id": cid, "name": act["name"], "race": act.get("race", ""), "status": act["status"],
            "age": round(float(act["age"]), 1), "faction_id": act["faction_id"], "origin": act.get("origin", "canon"),
            "power_tier": act["power_tier"], "death_cause": act.get("death_cause"),
            "personal_goal": pa.get("personal_goal", ""), "grudges": pa.get("grudges", {}),
            "events_count": len(rel), "key_events": rel[:10],
        }

    return {
        "schema_version": "1.0.0", "event_kind_counts": by_kind, "network_metrics": net,
        "major_arcs": major_arcs, "emergent_gods": emergent_gods,
        "unlocked_academia": unlocked_academia, "causal_chains": state["causal_chains"],
        "black_swan_count": len(state["black_swan_log"]),
        "emergent_friends_count": int(wdb.get("emergent_friends_created", 0)),
        "character_biographies": bios,
    }
