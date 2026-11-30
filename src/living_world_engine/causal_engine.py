"""Causal Backbite Engine & World-Grounded Combinatorial Entity Synthesis (Zero Static Card Pools)."""
from __future__ import annotations

import random
from typing import Any

from .gev_choice import adapt_agent_weights
from .models import WorldMeta, compute_lifespan


def apply_causal_backbite(
    state: dict[str, Any],
    victim_id: str,
    culprit_faction: str,
    cause_title: str,
) -> list[dict[str, Any]]:
    """Dwarf-Fortress style causal backbite: a death or betrayal mutates survivors' weights & grudges."""
    wdb = state["world_db"]
    edges = wdb["actors_social"]["social_edges"]
    arcs = wdb["actors_social"]["personal_arcs"]
    actors = state["actors"]
    victim = actors.get(victim_id)
    if not victim:
        return []

    out: list[dict[str, Any]] = []
    tick, year = int(state["tick"]), int(state["year_int"])
    culprit_name = state["factions"].get(culprit_faction, {}).get("name", culprit_faction)

    for edge in edges.values():
        pair = edge.get("pair") or []
        if victim_id not in pair or float(edge.get("trust", 0.0)) < 0.50:
            continue
        other_id = pair[1] if pair[0] == victim_id else pair[0]
        other = actors.get(other_id)
        if not other or other.get("status") != "active":
            continue
        pa = arcs.setdefault(other_id, {"actor_id": other_id, "grudges": {}, "shared_memories": [], "utility_weights": {}})
        pa["utility_weights"] = adapt_agent_weights(
            pa.get("utility_weights") or {"vengeance": 0.25, "loyalty": 0.65, "caution": 0.50},
            {"vengeance": 1.2, "caution": -0.35},
            reward=1.0,
            lr=0.22,
        )
        grudge_note = f"{state['calendar_prefix']}{year}: vowed reckoning on {culprit_name} for {victim['name']}'s death ({cause_title})"
        pa.setdefault("grudges", {})[culprit_faction] = grudge_note
        pa.setdefault("shared_memories", []).append(grudge_note)
        edge["shared_memories"].append(f"{state['calendar_prefix']}{year}: Mourning & blood-debt ({cause_title})")

        chain = {
            "chain_id": f"CHAIN-{len(state['causal_chains']) + 1:04d}",
            "tick": tick, "year": year,
            "trigger_victim": victim_id, "survivor": other_id, "target_faction": culprit_faction,
            "summary": f"{victim['name']} fell in '{cause_title}' -> {other['name']} gained permanent grudge against {culprit_name}.",
        }
        state["causal_chains"].append(chain)
        out.append({
            "tick": tick, "year": year, "kind": "causal_backbite", "source": "CAUSAL_ENGINE",
            "title": f"Causal Backbite: {other['name']} swears reckoning on {culprit_name} over {victim['name']}",
            "summary": chain["summary"],
            "actors": [other_id, victim_id], "factions": [other["faction_id"], culprit_faction],
            "severity": "major", "is_bifurcation": False,
        })
        break  # One sharp primary survivor echo per death to avoid spam
    return out


def synthesize_emergent_god(state: dict[str, Any], rng: random.Random) -> dict[str, Any]:
    """Combinatorially synthesize a brand-new local deity grounded in live realm laws & crises."""
    wdb = state["world_db"]
    gram = wdb.get("emergent_grammar") or {}
    realms = [r for r in wdb["realms"].values() if r.get("discovered", True)]
    realm = rng.choice(realms) if realms else {"id": "RLM-01", "name": "Prime Realm", "natural_law": "Balance & Resonance"}
    prefixes = gram.get("god_prefixes") or ["Ashen", "Tideborn", "Clockwork", "Lantern", "Hollow", "Veilbound", "Starlit"]
    titles = gram.get("god_titles") or ["Warden", "Sovereign", "Matron", "Witness", "Shepherd", "Artificer", "Bell-Keeper"]
    domains = gram.get("god_domains") or [
        "lost travelers along fractured borders",
        "oathkeepers surviving systemic collapse",
        "artisans forging relics in unstable rifts",
        "refugees sheltered during realm tides",
        "chronicle-keepers resisting memory erasure",
    ]
    idx = int(wdb.get("emergent_gods_created", 0)) + 1
    gid = f"DEITY-EMERGENT-{idx:02d}"
    gname = f"{rng.choice(prefixes)} {rng.choice(titles)} of {realm['name']}"
    domain = f"Patron of {rng.choice(domains)} (rooted in {realm.get('natural_law', 'local law')})"
    god = {
        "id": gid, "name": gname, "tier": "emergent_god", "realm_id": realm["id"],
        "domain": domain, "direct_appearance": True, "believer_strength": 30.0,
        "orthodoxy_tension": 28.0, "miracle_count": 1, "created_year": int(state["year_int"]),
        "miracle_cost": "Bound by local belief & realm law; never supersedes cosmic ceiling deities",
        "status": "active", "origin": "emergent",
    }
    wdb["pantheon_faiths"][gid] = god
    wdb["emergent_gods_created"] = idx
    wdb["last_god_tick"] = int(state["tick"])
    return god


def synthesize_living_friend(state: dict[str, Any], rng: random.Random) -> tuple[dict[str, Any], str, str]:
    """Combinatorially synthesize an independent multi-race living friend tied to a live anchor."""
    wdb = state["world_db"]
    gram = wdb.get("emergent_grammar") or {}
    meta = WorldMeta.model_validate(state["meta"])
    surnames = gram.get("friend_surnames") or ["Vane", "Kael", "Sora", "Maren", "Dorn", "Lira", "Orin", "Talia"]
    epithets = gram.get("friend_epithets") or ["Iron-Hand", "Drift-Chart", "Ash-Brew", "Gale-Wing", "Bell-Mender", "Deep-Walker"]
    vocations = gram.get("friend_vocations") or [
        "wandering relic-smith who repairs broken blades for travelers",
        "deep-rift navigator mapping invalidated live-maps",
        "cross-species field medic treating resonance backlash",
        "retired frontier scout searching for lost squadmates",
        "underground archivist printing suppressed border chronologies",
        "sky-corridor courier carrying sealed dispatches across storms",
    ]
    races = [r["name"] for r in wdb["races_domains"].values()] or ["Human", "Dragonkin", "Fey-Blood", "Automaton"]
    factions = [fid for fid, f in state["factions"].items() if f.get("status") == "active"]
    locs = list(wdb["topology"].keys()) or ["LOC-ROOT"]

    active_anchors = [aid for aid, a in state["actors"].items() if a.get("status") == "active" and a.get("origin") == "canon"]
    anchor_id = next((aid for aid in active_anchors if state["actors"][aid].get("core_protected")), active_anchors[0] if active_anchors else next(iter(state["actors"])))
    anchor = state["actors"][anchor_id]

    idx = int(wdb.get("emergent_friends_created", 0)) + 1
    cid = f"CH-FRIEND-{idx:02d}"
    fname = f"{rng.choice(surnames)} '{rng.choice(epithets)}'"
    race = rng.choice(races)
    voc = rng.choice(vocations)
    fid = rng.choice(factions) if factions else anchor["faction_id"]
    tier = rng.choice((1, 2, 2, 3))
    y_now = int(state["year_int"])

    actor = {
        "id": cid, "name": fname, "faction_id": fid, "location_id": rng.choice(locs),
        "race": race, "track": rng.choice(list(meta.power_track_labels.keys())),
        "power_tier": tier, "age": float(rng.randint(22, 58)),
        "lifespan_cap": compute_lifespan(meta, tier), "status": "active", "awaken_year": y_now,
        "core_protected": False, "gc_exempt": True, "role": "living_friend",
        "traits": [race, "emergent_friend"], "secret_motive": voc,
        "fate_tags": [f"{state['calendar_prefix']}{y_now}:befriended"], "death_tick": None, "death_cause": None,
        "origin": "emergent",
    }
    state["actors"][cid] = actor
    wdb["actors_social"]["personal_arcs"][cid] = {
        "actor_id": cid, "personal_goal": voc, "offscreen_project": voc[:44],
        "shared_memories": [f"{state['calendar_prefix']}{y_now}: Met {anchor['name']} ({voc})"],
        "grudges": {}, "utility_weights": {"ambition": 0.45, "loyalty": 0.85, "curiosity": 0.65, "vengeance": 0.30},
    }
    wdb["actors_social"]["social_edges"][f"SOC-{anchor_id}-{cid}"] = {
        "id": f"SOC-{anchor_id}-{cid}", "pair": [anchor_id, cid], "kind": "sworn_kinship",
        "trust": 0.78, "friction": 0.12,
        "shared_memories": [f"{state['calendar_prefix']}{y_now}: {anchor['name']} befriended {fname} ({race} {voc})"],
        "origin": "emergent",
    }
    peers = [p for p in active_anchors if p != anchor_id]
    if peers:
        peer_id = rng.choice(peers)
        wdb["actors_social"]["social_edges"][f"SOC-{peer_id}-{cid}"] = {
            "id": f"SOC-{peer_id}-{cid}", "pair": [peer_id, cid], "kind": "ally",
            "trust": 0.60, "friction": 0.18,
            "shared_memories": [f"{state['calendar_prefix']}{y_now}: Crossed paths via field trade with {fname}"],
            "origin": "emergent",
        }
    wdb["emergent_friends_created"] = idx
    wdb["last_friend_tick"] = int(state["tick"])
    return actor, anchor_id, voc
