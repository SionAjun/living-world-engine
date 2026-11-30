"""WorldPack Pydantic v2 Schema, State Compiler & Meta-Firewall Guard."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field


class WorldMeta(BaseModel):
    pack_id: str
    title: str
    calendar_prefix: str = "Y"
    start_year: int = 1000
    years_per_tick: float = 1.0
    mortal_lifespan: float = 100.0
    tier_lifespan_multipliers: dict[str, float] = Field(
        default_factory=lambda: {"0": 1.0, "1": 1.3, "2": 2.0, "3": 3.5, "4": 6.0, "5": 12.0, "6": 25.0}
    )
    power_track_labels: dict[str, list[str]] = Field(
        default_factory=lambda: {
            "martial": ["Mortal", "Initiate", "Vanguard", "Master", "Sovereign", "Pillar", "Apex"],
            "arcane": ["Unawakened", "Channeler", "Domain", "Manifest", "Law-Weaver", "Archon", "Transcendent"],
        }
    )
    forbidden_terms: list[str] = Field(default_factory=list)
    initial_clocks: dict[str, float] = Field(
        default_factory=lambda: {
            "realm_stability": 65.0,
            "border_threat": 35.0,
            "civic_unrest": 28.0,
            "fiscal_stress": 32.0,
            "fold_instability": 30.0,
            "reform_momentum": 40.0,
        }
    )


class WorldPack(BaseModel):
    schema_version: str = "1.0.0"
    meta: WorldMeta
    realms: list[dict[str, Any]] = Field(default_factory=list)
    topology: list[dict[str, Any]] = Field(default_factory=list)
    races: list[dict[str, Any]] = Field(default_factory=list)
    sapient_beast_clans: list[dict[str, Any]] = Field(default_factory=list)
    wild_species: list[dict[str, Any]] = Field(default_factory=list)
    pantheon_faiths: list[dict[str, Any]] = Field(default_factory=list)
    factions: list[dict[str, Any]] = Field(default_factory=list)
    shadow_triads: list[dict[str, Any]] = Field(default_factory=list)
    diplomacy_edges: list[dict[str, Any]] = Field(default_factory=list)
    academia_craft: list[dict[str, Any]] = Field(default_factory=list)
    actors: list[dict[str, Any]] = Field(default_factory=list)
    social_edges: list[dict[str, Any]] = Field(default_factory=list)
    epistemic_propositions: list[dict[str, Any]] = Field(default_factory=list)
    attractor_fuses: list[dict[str, Any]] = Field(default_factory=list)
    heritage_debts: list[dict[str, Any]] = Field(default_factory=list)
    emergent_grammar: dict[str, Any] = Field(default_factory=dict)
    black_swan_seeds: list[dict[str, Any]] = Field(default_factory=list)


class FirewallGuard:
    """Checks and strips author-defined out-of-world forbidden terms from generated prose/snapshots."""

    def __init__(self, forbidden_terms: list[str] | None = None) -> None:
        self.forbidden_terms = [t for t in (forbidden_terms or []) if t.strip()]

    def scan(self, text: str) -> list[str]:
        return [t for t in self.forbidden_terms if t in text]

    def sanitize(self, text: str) -> tuple[str, list[str]]:
        hits = self.scan(text)
        clean = text
        for h in hits:
            clean = clean.replace(h, "[REDACTED]")
        return clean, hits


def load_worldpack(path: str | Path) -> WorldPack:
    """Load and validate a WorldPack from a JSON file or directory containing worldpack.json."""
    p = Path(path)
    if p.is_dir():
        p = p / "worldpack.json"
    raw = json.loads(p.read_text(encoding="utf-8"))
    return WorldPack.model_validate(raw)


def compute_lifespan(meta: WorldMeta, tier: int) -> float:
    mult = float(meta.tier_lifespan_multipliers.get(str(max(0, min(6, int(tier)))), 1.0))
    return round(float(meta.mortal_lifespan) * mult, 1)


def stage_label(meta: WorldMeta, track: str, tier: int) -> str:
    labels = meta.power_track_labels.get(track) or next(iter(meta.power_track_labels.values()), ["Tier"])
    return labels[max(0, min(len(labels) - 1, int(tier)))]


def compile_world_state(
    pack: WorldPack,
    fate_mode: str = "canon_anchored",
    ticks: int = 200,
    seed: int = 42,
    run_id: str | None = None,
) -> dict[str, Any]:
    """Compile a validated WorldPack into a deterministic, 9-table runtime simulation state."""
    meta = pack.meta
    rid = run_id or f"{meta.pack_id}_{fate_mode}_t{ticks}_s{seed}"
    y0 = int(meta.start_year)

    actors: dict[str, dict[str, Any]] = {}
    personal_arcs: dict[str, dict[str, Any]] = {}
    for raw in pack.actors:
        aid = raw["id"]
        tier = int(raw.get("power_tier", 1))
        awaken = int(raw.get("awaken_year", y0))
        status = raw.get("status") or ("active" if y0 >= awaken else "era_dormant")
        actors[aid] = {
            "id": aid, "name": raw["name"], "faction_id": raw["faction_id"],
            "location_id": raw.get("location_id") or (pack.topology[0]["id"] if pack.topology else "LOC-ROOT"),
            "race": raw.get("race", "Human"), "track": raw.get("track", "martial"),
            "power_tier": tier, "age": float(raw.get("age", 24.0)),
            "lifespan_cap": float(raw.get("lifespan_cap") or compute_lifespan(meta, tier)),
            "status": status, "awaken_year": awaken, "core_protected": bool(raw.get("core_protected", False)),
            "gc_exempt": bool(raw.get("gc_exempt", True)), "role": raw.get("role", "supporting"),
            "traits": list(raw.get("traits", [])), "secret_motive": raw.get("secret_motive", ""),
            "fate_tags": list(raw.get("fate_tags", [])), "death_tick": None, "death_cause": None,
            "origin": "canon",
        }
        personal_arcs[aid] = {
            "actor_id": aid,
            "personal_goal": raw.get("personal_goal") or raw.get("secret_motive") or "Forge an independent path",
            "offscreen_project": raw.get("offscreen_project", "Independent fieldwork & alliances"),
            "shared_memories": list(raw.get("initial_memories", [])),
            "grudges": {},
            "utility_weights": dict(raw.get("utility_weights") or {"ambition": 0.55, "loyalty": 0.65, "curiosity": 0.55, "vengeance": 0.25}),
        }

    factions = {
        f["id"]: {
            **f, "status": f.get("status", "active"), "power": float(f.get("power", 55.0)),
            "wealth": float(f.get("wealth", 55.0)), "legitimacy": float(f.get("legitimacy", 55.0)),
            "utility_weights": dict(f.get("utility_weights") or {"expand": 0.55, "ally": 0.60, "shadow": 0.45, "reform": 0.50}),
            "origin": "canon",
        }
        for f in pack.factions
    }

    ep_graph = {
        p["id"]: {
            **p, "character_states": dict(p.get("character_states", {})),
            "min_year": int(p.get("min_year", y0)),
            "active": bool(p.get("active", int(p.get("min_year", y0)) <= y0)),
            "resolved": False, "tension": float(p.get("tension", 0.30)),
        }
        for p in pack.epistemic_propositions
    }

    return {
        "schema_version": "1.0.0",
        "run_id": rid, "pack_id": meta.pack_id, "title": meta.title,
        "fate_mode": fate_mode, "ticks_total": int(ticks), "tick": 0, "seed": int(seed),
        "year": float(y0), "year_int": y0, "calendar_prefix": meta.calendar_prefix,
        "meta": meta.model_dump(),
        "clocks": {k: float(v) for k, v in meta.initial_clocks.items()},
        "actors": actors,
        "factions": factions,
        "events": [],
        "legacy_scars": [],
        "causal_chains": [],
        "open_slot_proposals": [],
        "black_swan_log": [],
        "world_db": {
            "realms": {r["id"]: {**r, "active_portals": list(r.get("active_portals", [])), "origin": "canon"} for r in pack.realms},
            "topology": {t["id"]: {**t, "live_map_version": int(t.get("live_map_version", 1)), "active_cuts": list(t.get("active_cuts", [])), "origin": "canon"} for t in pack.topology},
            "races_domains": {r["id"]: {**r, "origin": "canon"} for r in pack.races},
            "ecology_beasts": {
                "sapient_clans": {c["id"]: {**c, "status": "active", "origin": "canon"} for c in pack.sapient_beast_clans},
                "wild_species": {w["id"]: {**w, "population_idx": 1.0, "origin": "canon"} for w in pack.wild_species},
            },
            "pantheon_faiths": {p["id"]: {**p, "miracle_count": 0, "status": "active", "origin": "canon"} for p in pack.pantheon_faiths},
            "factions_shadows": {
                "diplomacy_edges": [dict(d, origin="canon") for d in pack.diplomacy_edges],
                "shadow_triads": {s["id"]: {**s, "white_share": 0.34, "gray_share": 0.36, "black_share": 0.30, "origin": "canon"} for s in pack.shadow_triads},
            },
            "academia_craft": {a["id"]: {**a, "progress": float(a.get("progress", 15.0)), "unlocked": bool(a.get("unlocked", False)), "origin": "canon"} for a in pack.academia_craft},
            "actors_social": {
                "personal_arcs": personal_arcs,
                "social_edges": {e["id"]: {**e, "shared_memories": list(e.get("shared_memories", [])), "origin": "canon"} for e in pack.social_edges},
            },
            "epistemic_graph": ep_graph,
            "attractor_fuses": {f["id"]: {**f, "fired": False, "tension": float(f.get("initial_tension", 0.0)), "resolved_slots": {}} for f in pack.attractor_fuses},
            "heritage_debts": {h["id"]: {**h, "surfaced": False} for h in pack.heritage_debts},
            "emergent_grammar": dict(pack.emergent_grammar),
            "black_swan_seeds": list(pack.black_swan_seeds),
            "emergent_gods_created": 0,
            "emergent_friends_created": 0,
            "last_god_tick": -9999,
            "last_friend_tick": -9999,
        },
    }
