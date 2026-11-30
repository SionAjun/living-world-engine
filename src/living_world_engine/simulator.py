"""Core Multi-Scale Living World Simulator, Multiverse Runner & LLM Gardener Dossier Exporter."""
from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

import numpy as np

from .causal_engine import apply_causal_backbite, synthesize_emergent_god, synthesize_living_friend
from .database import persist_world_db_sqlite, sift_stories
from .gev_choice import MultiAgentGEVSelector, adapt_agent_weights, sample_frechet_black_swan
from .models import FirewallGuard, WorldMeta, compile_world_state, compute_lifespan, load_worldpack, stage_label
from .world_graph import propagate_tott_rumors

ACTION_NESTS: dict[str, list[str]] = {
    "diplomacy_nest": ["beast_clan_diplomacy", "foreign_coalition_war"],
    "faction_shadow_nest": ["faction_interest_clash", "shadow_triad_coup", "personal_arc_move"],
    "knowledge_faith_nest": ["academia_breakthrough", "pantheon_or_new_god"],
    "open_emergence_nest": ["spawn_living_friend", "awaken_missing_actor"],
}
NEST_MU: dict[str, float] = {
    "diplomacy_nest": 0.62,
    "faction_shadow_nest": 0.58,
    "knowledge_faith_nest": 0.70,
    "open_emergence_nest": 0.75,
}
_SELECTOR = MultiAgentGEVSelector(ACTION_NESTS, NEST_MU)


def _clamp_clock(clocks: dict[str, float], key: str, delta: float) -> None:
    if key in clocks:
        clocks[key] = round(max(5.0, min(100.0, float(clocks[key]) + float(delta))), 2)


def _tick_cosmos(state: dict[str, Any], rng: random.Random) -> list[dict[str, Any]]:
    wdb, cl = state["world_db"], state["clocks"]
    tick, y_now = int(state["tick"]), int(state["year_int"])
    out: list[dict[str, Any]] = []

    for r in wdb["realms"].values():
        if not r.get("discovered", True) and y_now >= int(r.get("discovery_year", 999999)):
            r["discovered"] = True
            _clamp_clock(cl, "fold_instability", 9.0)
            _clamp_clock(cl, "reform_momentum", 6.0)
            state["legacy_scars"].append({"tick": tick, "year": y_now, "title": f"Discovery of {r['name']}"})
            out.append({
                "tick": tick, "year": y_now, "kind": "realm_discovery", "source": "COSMOS_ENGINE",
                "title": f"Cosmic Epoch: Formal recognition of {r['name']} ({r.get('natural_law', '')})",
                "summary": f"Observatories confirm independent natural law in {r['name']}; cross-realm rejection waves reshape academies and borders.",
                "actors": [], "factions": [], "severity": "critical", "is_bifurcation": True,
            })

    topo = list(wdb["topology"].values())
    if topo and cl.get("fold_instability", 30.0) >= 48.0 and rng.random() < 0.14:
        node = rng.choice(topo)
        node["live_map_version"] = int(node.get("live_map_version", 1)) + 1
        disc = [r for r in wdb["realms"].values() if r.get("discovered", True) and r["id"] != node.get("realm_id")]
        if disc:
            src = rng.choice(disc)
            node["active_cuts"] = (node.get("active_cuts") or [])[-2:] + [f"{state['calendar_prefix']}{y_now}:{src['name']}"]
            out.append({
                "tick": tick, "year": y_now, "kind": "dynamic_cut_in", "source": "COSMOS_ENGINE",
                "title": f"Live-Map Cut-In: {src['name']} shards cut into {node['name']} (v{node['live_map_version']})",
                "summary": f"'{src.get('natural_law', 'Foreign law')}' temporarily rewrites routes in {node['name']}, invalidating old navigation charts.",
                "actors": [], "factions": [], "severity": "major", "is_bifurcation": False,
            })

    for h in wdb["heritage_debts"].values():
        if not h.get("surfaced") and y_now >= int(h.get("min_year", y_now)) and rng.random() < 0.08:
            h["surfaced"] = True
            _clamp_clock(cl, "civic_unrest", 4.0)
            out.append({
                "tick": tick, "year": y_now, "kind": "heritage_resurfaced", "source": "HERITAGE_ENGINE",
                "title": f"Pre-History Debt Resurfaced: {h['title']}",
                "summary": h.get("unresolved_debt", ""), "actors": list(h.get("actors") or []),
                "factions": list(h.get("factions") or []), "severity": "major", "is_bifurcation": False,
            })
            break
    return out


def _tick_fuses(state: dict[str, Any], rng: random.Random) -> list[dict[str, Any]]:
    """Evaluate declarative Attractor Fuses with open-slot procedural candidate filling."""
    wdb = state["world_db"]
    fuses = wdb["attractor_fuses"]
    actors = state["actors"]
    tick, y_now = int(state["tick"]), int(state["year_int"])
    out: list[dict[str, Any]] = []

    for fid, fuse in fuses.items():
        if fuse.get("fired"):
            continue
        if y_now < int(fuse.get("min_year", y_now)):
            continue
        if any(not fuses.get(req, {}).get("fired") for req in (fuse.get("requires_fuses") or [])):
            continue
        if any(actors.get(aid, {}).get("status") != "active" for aid in (fuse.get("required_alive") or [])):
            continue
        rate = float(fuse.get("tension_rate", 12.0)) * (1.2 if state["fate_mode"] == "canon_anchored" else 0.75)
        fuse["tension"] = min(100.0, round(float(fuse.get("tension", 0.0)) + rate, 1))
        if fuse["tension"] < float(fuse.get("trigger_tension", 40.0)):
            continue

        fuse["fired"] = True
        slot_notes: list[str] = []
        for slot in fuse.get("open_slots") or []:
            pool = list(slot.get("pool") or [])
            if not pool:
                continue
            pick = rng.choice(pool)
            label = actors[pick]["name"] if pick in actors else state["factions"].get(pick, {}).get("name", pick)
            fuse["resolved_slots"][slot["slot_id"]] = pick
            state["open_slot_proposals"].append({
                "tick": tick, "year": y_now, "fuse_id": fid, "slot_id": slot["slot_id"],
                "prompt": slot["prompt"], "selected": pick, "selected_label": label, "candidates": pool,
            })
            slot_notes.append(f"{slot['prompt']} -> [{label}]")

        cons = fuse.get("consequences") or {}
        for aid, new_fac in (cons.get("migrate_factions") or {}).items():
            if aid in actors and new_fac in state["factions"]:
                actors[aid]["faction_id"] = new_fac
        for aid, new_st in (cons.get("actor_status") or {}).items():
            if aid in actors:
                if new_st == "dead" and actors[aid].get("core_protected") and state["fate_mode"] == "canon_anchored":
                    continue
                actors[aid]["status"] = new_st
                if new_st == "dead":
                    actors[aid]["death_tick"] = tick
                    actors[aid]["death_cause"] = f"Fell during '{fuse['title']}'"
        for pid in cons.get("activate_propositions") or []:
            if pid in wdb["epistemic_graph"]:
                wdb["epistemic_graph"][pid]["active"] = True
        for ck, dv in (cons.get("clock_deltas") or {}).items():
            _clamp_clock(state["clocks"], ck, float(dv))

        out.append({
            "tick": tick, "year": y_now, "kind": "attractor_fuse", "source": "ATTRACTOR_FUSE",
            "title": f"Attractor Fuse: {fuse['title']}",
            "summary": fuse.get("summary", fuse["title"]) + (f" | Open-slot fill: {'; '.join(slot_notes)}" if slot_notes else ""),
            "actors": list(fuse.get("required_alive") or []), "factions": [],
            "severity": "critical", "is_bifurcation": True,
        })
    return out


def _tick_autonomous_gev(state: dict[str, Any], np_rng: np.random.Generator, rng: random.Random) -> list[dict[str, Any]]:
    """McFadden Nested-GEV Multi-Agent Autonomous Decision Loop + Causal Backbite."""
    wdb, cl = state["world_db"], state["clocks"]
    tick, y_now = int(state["tick"]), int(state["year_int"])
    facs = list(state["factions"].values())
    lead_f = facs[0] if facs else {"id": "FAC-01", "utility_weights": {"expand": 0.55, "ally": 0.60, "shadow": 0.45, "reform": 0.50}}
    fw = lead_f["utility_weights"]

    has_missing = any(a.get("status") == "missing" for a in state["actors"].values())
    pending_acad = [a for a in wdb["academia_craft"].values() if not a.get("unlocked") and y_now >= int(a.get("min_year", y_now))]
    god_gap = max(8, int(state["ticks_total"]) // 8)
    fr_gap = max(8, int(state["ticks_total"]) // 10)
    can_god = int(wdb.get("emergent_gods_created", 0)) < 5 and (tick - int(wdb.get("last_god_tick", -9999)) >= god_gap)
    can_fr = int(wdb.get("emergent_friends_created", 0)) < 6 and (tick - int(wdb.get("last_friend_tick", -9999)) >= fr_gap)

    utilities = {
        "beast_clan_diplomacy": 1.15 + float(fw.get("ally", 0.6)) * 0.8 + (cl.get("border_threat", 35.0) - 35.0) * 0.015,
        "foreign_coalition_war": 0.80 + float(fw.get("expand", 0.55)) * 0.8 + (cl.get("border_threat", 35.0) - 42.0) * 0.025,
        "faction_interest_clash": 1.25 + float(fw.get("expand", 0.55)) * 0.5,
        "shadow_triad_coup": 1.15 + float(fw.get("shadow", 0.45)) * 0.8 + (cl.get("civic_unrest", 30.0) - 30.0) * 0.018,
        "personal_arc_move": 1.35,
        "academia_breakthrough": (1.50 if pending_acad else -1.5) + float(fw.get("reform", 0.5)) * 0.7,
        "pantheon_or_new_god": 1.05 + (cl.get("fold_instability", 30.0) - 30.0) * 0.015,
        "spawn_living_friend": 1.25 if can_fr else -2.5,
        "awaken_missing_actor": 1.95 if (has_missing and tick >= max(20, int(state["ticks_total"]) // 2)) else -3.0,
    }
    action, _ = _SELECTOR.sample_action(utilities, np_rng, temperature=0.85)
    out: list[dict[str, Any]] = []

    if action == "beast_clan_diplomacy":
        clans = list(wdb["ecology_beasts"]["sapient_clans"].values())
        if clans and facs:
            clan = rng.choice(clans)
            ally = facs[0]
            if rng.random() < 0.70:
                wdb["factions_shadows"]["diplomacy_edges"].append({"source": ally["id"], "target": clan["id"], "relation": "allied_pact", "trust": 0.76, "trade": 0.65, "year": y_now, "origin": "emergent"})
                _clamp_clock(cl, "border_threat", -3.5)
                ally["utility_weights"] = adapt_agent_weights(fw, {"ally": 1.0, "expand": -0.25}, reward=0.6)
                out.append({"tick": tick, "year": y_now, "kind": "beast_clan_alliance", "source": "LIVING_WORLD_GEV", "title": f"Sapient Pact: {clan['name']} renews coalition accord with {ally['name']}", "summary": f"Centered on '{clan.get('core_want', 'mutual defense')}', {clan['name']} formalizes treaty terms ({clan.get('pact_terms', 'joint patrol')}).", "actors": [], "factions": [ally["id"], clan["id"]], "severity": "major", "is_bifurcation": False})
            else:
                _clamp_clock(cl, "border_threat", 4.0)
                out.append({"tick": tick, "year": y_now, "kind": "beast_clan_friction", "source": "LIVING_WORLD_GEV", "title": f"Territory Friction: {clan['name']} blockades poaching corridor", "summary": f"{clan['name']} protests unauthorized harvesting and demands enforcement of ancient sanctuary treaties.", "actors": [], "factions": [clan["id"]], "severity": "major", "is_bifurcation": False})

    elif action == "foreign_coalition_war":
        foreign = [f for f in facs if f.get("category") == "foreign_power" and f.get("status") == "active"]
        if foreign and facs:
            foe = rng.choice(foreign)
            _clamp_clock(cl, "border_threat", 3.5)
            _clamp_clock(cl, "fiscal_stress", 3.0)
            out.append({"tick": tick, "year": y_now, "kind": "coalition_frontier_war", "source": "LIVING_WORLD_GEV", "title": f"Frontier War: {facs[0]['name']} coalition clashes with {foe['name']}", "summary": f"High-intensity skirmishes erupt over cross-realm trade tariffs and strategic anchor passes against {foe['name']}.", "actors": [], "factions": [facs[0]["id"], foe["id"]], "severity": "major", "is_bifurcation": False})

    elif action == "faction_interest_clash" and len(facs) >= 2:
        f1, f2 = rng.sample(facs, 2)
        active_acts = [a for a in state["actors"].values() if a["status"] == "active"]
        envoy = rng.choice(active_acts) if active_acts else None
        out.append({"tick": tick, "year": y_now, "kind": "faction_interest_clash", "source": "LIVING_WORLD_GEV", "title": f"Interest Clash: {f1['name']} vs {f2['name']} over resource quotas", "summary": f"{envoy['name'] + ' negotiates directly as ' if envoy else ''}{f1['name']} and {f2['name']} contest territory rights, relic quotas, and jurisdiction.", "actors": [envoy["id"]] if envoy else [], "factions": [f1["id"], f2["id"]], "severity": "normal", "is_bifurcation": False})

    elif action == "shadow_triad_coup":
        triads = list(wdb["factions_shadows"]["shadow_triads"].values())
        if triads:
            tr = rng.choice(triads)
            wing = rng.choice(("white", "gray", "black"))
            tr[f"{wing}_share"] = round(min(0.68, float(tr.get(f"{wing}_share", 0.33)) + 0.05), 2)
            _clamp_clock(cl, "civic_unrest", 3.5 if wing == "black" else 1.5)
            out.append({"tick": tick, "year": y_now, "kind": "shadow_triad_event", "source": "LIVING_WORLD_GEV", "title": f"Shadow Schism: {tr['name']} ({wing.upper()} wing) flips the board", "summary": f"Along fault line '{tr.get('fault_line', 'internal rift')}', the {wing} wing disrupts surface order.", "actors": [], "factions": [tr["id"]], "severity": "major" if wing == "black" else "normal", "is_bifurcation": False})

    elif action == "personal_arc_move":
        active_ids = [aid for aid, a in state["actors"].items() if a["status"] == "active"]
        if active_ids:
            cid = rng.choice(active_ids)
            act = state["actors"][cid]
            pa = wdb["actors_social"]["personal_arcs"][cid]
            grudges = list((pa.get("grudges") or {}).keys())
            if grudges and rng.random() < 0.55:
                tgt = grudges[0]
                tnm = state["factions"].get(tgt, {}).get("name", tgt)
                txt = f"Driven by lingering grudge, {act['name']} covertly sabotages {tnm}'s supply line while advancing '{pa['offscreen_project']}'."
            else:
                txt = f"{act['name']} independently advances '{pa['offscreen_project']}', forging practical ties outside the main plot."
            pa["shared_memories"] = (pa.get("shared_memories") or [])[-10:] + [f"{state['calendar_prefix']}{y_now}: {txt[:64]}"]
            out.append({"tick": tick, "year": y_now, "kind": "personal_arc_beat", "source": "LIVING_WORLD_GEV", "title": f"Independent Arc: {act['name']} advances '{pa['offscreen_project'][:32]}'", "summary": txt, "actors": [cid], "factions": [act["faction_id"]], "severity": "normal", "is_bifurcation": False})

    elif action == "academia_breakthrough" and pending_acad:
        proj = rng.choice(pending_acad)
        proj["progress"] = round(min(100.0, float(proj["progress"]) + rng.uniform(24.0, 36.0)), 1)
        if proj["progress"] >= 100.0:
            proj["unlocked"] = True
            proj["unlocked_year"] = y_now
            for ck, dv in (proj.get("world_effect") or {}).items():
                _clamp_clock(cl, ck, float(dv))
            state["legacy_scars"].append({"tick": tick, "year": y_now, "title": f"Breakthrough: {proj['name']}"})
            out.append({"tick": tick, "year": y_now, "kind": "academia_unlock", "source": "LIVING_WORLD_GEV", "title": f"Academia Unlocked: {proj['name']} ({proj.get('field', 'Research')})", "summary": proj.get("summary", "Permanent world-system breakthrough unlocked."), "actors": [], "factions": [], "severity": "critical", "is_bifurcation": True})
        else:
            out.append({"tick": tick, "year": y_now, "kind": "academia_progress", "source": "LIVING_WORLD_GEV", "title": f"Academia Progress: {proj['name']} ({proj['progress']:.0f}%)", "summary": f"Field breakthroughs narrow down '{proj.get('summary', '')[:60]}'.", "actors": [], "factions": [], "severity": "normal", "is_bifurcation": False})

    elif action == "pantheon_or_new_god":
        if can_god and rng.random() < 0.65:
            god = synthesize_emergent_god(state, rng)
            out.append({"tick": tick, "year": y_now, "kind": "emergent_god_born", "source": "LIVING_WORLD_GEV", "title": f"New Deity Born: {god['name']}", "summary": f"Crystallized from collective vows and realm laws: {god['domain']}.", "actors": [], "factions": [], "severity": "major", "is_bifurcation": False})
        else:
            # Strict guardrail: cosmic_ceiling deities NEVER appear directly!
            regional = [p for p in wdb["pantheon_faiths"].values() if p.get("tier") != "cosmic_ceiling"]
            if regional:
                g = rng.choice(regional)
                g["miracle_count"] = int(g.get("miracle_count", 0)) + 1
                out.append({"tick": tick, "year": y_now, "kind": "pantheon_manifestation", "source": "LIVING_WORLD_GEV", "title": f"Faith Echo: {g['name']} answers local vows", "summary": f"Manifestation in domain '{g.get('domain', '')}' (cost: {g.get('miracle_cost', 'local backlash')}).", "actors": [], "factions": [], "severity": "normal", "is_bifurcation": False})

    elif action == "spawn_living_friend" and can_fr:
        actor, anchor_id, voc = synthesize_living_friend(state, rng)
        anm = state["actors"][anchor_id]["name"]
        out.append({"tick": tick, "year": y_now, "kind": "living_friend_met", "source": "LIVING_WORLD_GEV", "title": f"New Living Friend: {anm} befriends {actor['name']} ({actor['race']})", "summary": f"Beyond central plotlines, {anm} forms a sworn friendship with {actor['race']} {actor['name']} — {voc}.", "actors": [anchor_id, actor["id"]], "factions": [actor["faction_id"]], "severity": "major", "is_bifurcation": False})

    elif action == "awaken_missing_actor":
        missing = [a for a in state["actors"].values() if a.get("status") == "missing"]
        if missing:
            act = missing[0]
            act["status"] = "active"
            act["fate_tags"].append(f"{state['calendar_prefix']}{y_now}:returned_from_other_realm")
            for pr in wdb["epistemic_graph"].values():
                if act["id"] in str(pr.get("target_actor", "")) or act["name"] in str(pr.get("topic", "")):
                    pr["active"] = True
                    pr["resolved"] = True
                    for k in list(pr.get("character_states", {})):
                        pr["character_states"][k] = "knows"
            _clamp_clock(cl, "reform_momentum", 8.0)
            state["legacy_scars"].append({"tick": tick, "year": y_now, "title": f"{act['name']} returned across realms"})
            out.append({"tick": tick, "year": y_now, "kind": "missing_returned", "source": "CAUSAL_ENGINE", "title": f"Cross-Realm Return: Long-presumed-dead {act['name']} returns alive!", "summary": f"After surviving exile in another realm, {act['name']} shatters decades of false_belief and forces an immediate reckoning.", "actors": [act["id"]], "factions": [act["faction_id"]], "severity": "critical", "is_bifurcation": True})

    return out


def _tick_black_swan(state: dict[str, Any], np_rng: np.random.Generator, rng: random.Random) -> list[dict[str, Any]]:
    hit, gval = sample_frechet_black_swan(np_rng, xi=0.36, threshold=6.4)
    if not hit:
        return []
    seeds = state["world_db"].get("black_swan_seeds") or [
        {"title": "Migrating sky-leviathan accidentally crushes a decade-old ambush", "summary": "A lost high-altitude beast drops through the cloud deck, scattering assassins and handing a courier an encrypted ledger."},
        {"title": "Typo in underground pamphlet causes rival edicts to cancel out", "summary": "A tipsy typesetter swaps a single glyph, inadvertently saving an entire frontier survey crew."},
        {"title": "Rival shadow cells misread hand-signals and wipe each other out", "summary": "Two black-wing syndicates open fire on one another outside an illicit auction, clearing an impossible escape route for bystanders."},
    ]
    pick = rng.choice(seeds)
    tick, y_now = int(state["tick"]), int(state["year_int"])
    state["black_swan_log"].append({"tick": tick, "year": y_now, "gev_x": gval, "title": pick["title"]})
    return [{
        "tick": tick, "year": y_now, "kind": "frechet_black_swan", "source": "BLACK_SWAN_GEV",
        "title": f"Black Swan (GEV={gval}): {pick['title']}",
        "summary": pick["summary"], "actors": [], "factions": [],
        "severity": "major", "is_bifurcation": False,
    }]


def _tick_lifecycle(state: dict[str, Any], dt_years: float, rng: random.Random) -> list[dict[str, Any]]:
    """Advance actor ages, awaken era_dormant casts, apply violent hazards & trigger causal backbite."""
    meta = WorldMeta.model_validate(state["meta"])
    tick, y_now = int(state["tick"]), int(state["year_int"])
    cl = state["clocks"]
    out: list[dict[str, Any]] = []
    factions = list(state["factions"].keys())

    for aid, act in list(state["actors"].items()):
        if act["status"] == "era_dormant" and y_now >= int(act.get("awaken_year", y_now)):
            act["status"] = "active"
            continue
        if act["status"] != "active":
            continue
        act["age"] = round(float(act["age"]) + dt_years, 2)
        if act["age"] >= float(act["lifespan_cap"]) and not (act.get("core_protected") and state["fate_mode"] == "canon_anchored"):
            act["status"] = "dead"
            act["death_tick"] = tick
            act["death_cause"] = f"Passed away of natural lifespan at age {act['age']:.0f}"
            out.append({
                "tick": tick, "year": y_now, "kind": "actor_passed", "source": "LIFECYCLE",
                "title": f"Lifespan End: {act['name']} passed peacefully at age {act['age']:.0f}",
                "summary": act["death_cause"], "actors": [aid], "factions": [act["faction_id"]],
                "severity": "normal", "is_bifurcation": False,
            })
            continue
        # Violent mortality in ruthless_free (or for non-core friends in canon_anchored during high unrest/war)
        hazard = (0.004 if state["fate_mode"] == "ruthless_free" else 0.0018) * (1.0 + cl.get("border_threat", 35.0) / 80.0)
        if act.get("core_protected") and state["fate_mode"] == "canon_anchored":
            hazard = 0.0
        if rng.random() < hazard and factions:
            culprit = rng.choice([f for f in factions if f != act["faction_id"]] or factions)
            cnm = state["factions"][culprit]["name"]
            act["status"] = "dead"
            act["death_tick"] = tick
            act["death_cause"] = f"Killed during violent clash with {cnm}"
            out.append({
                "tick": tick, "year": y_now, "kind": "actor_killed", "source": "LIFECYCLE",
                "title": f"Casualty: {act['name']} fell in clash with {cnm}",
                "summary": act["death_cause"], "actors": [aid], "factions": [act["faction_id"], culprit],
                "severity": "major", "is_bifurcation": True,
            })
            out.extend(apply_causal_backbite(state, aid, culprit, f"clash with {cnm}"))
        elif rng.random() < 0.008 and int(act["power_tier"]) < 6:
            act["power_tier"] = int(act["power_tier"]) + 1
            act["lifespan_cap"] = compute_lifespan(meta, act["power_tier"])
            lbl = stage_label(meta, act["track"], act["power_tier"])
            out.append({
                "tick": tick, "year": y_now, "kind": "actor_breakthrough", "source": "LIFECYCLE",
                "title": f"Breakthrough: {act['name']} ascends to {lbl}",
                "summary": f"Through trials across the realms, {act['name']} reaches tier {act['power_tier']} ({lbl}).",
                "actors": [aid], "factions": [act["faction_id"]], "severity": "normal", "is_bifurcation": False,
            })
    return out


def step_world(state: dict[str, Any], rng: random.Random) -> list[dict[str, Any]]:
    """Advance the living world by one deterministic tick across all engines."""
    state["tick"] = int(state["tick"]) + 1
    dt = float(state["meta"].get("years_per_tick", 1.0))
    state["year"] = round(float(state["year"]) + dt, 3)
    state["year_int"] = int(state["year"])
    np_rng = np.random.default_rng(rng.randint(0, 2**31 - 1))

    tick_events: list[dict[str, Any]] = []
    tick_events.extend(_tick_cosmos(state, rng))
    tick_events.extend(_tick_fuses(state, rng))
    if rng.random() < 0.58:
        tick_events.extend(_tick_autonomous_gev(state, np_rng, rng))
    tick_events.extend(propagate_tott_rumors(state, rng))
    tick_events.extend(_tick_black_swan(state, np_rng, rng))
    tick_events.extend(_tick_lifecycle(state, dt, rng))
    state["events"].extend(tick_events)
    return tick_events


def _render_chronicle_markdown(state: dict[str, Any], sifted: dict[str, Any], db_meta: dict[str, Any]) -> str:
    pfx = state["calendar_prefix"]
    nm = sifted["network_metrics"]
    lines = [
        f"# {state['title']} — Living World Chronicle (`{state['run_id']}`)",
        "",
        f"> **Mode**: `{state['fate_mode']}` | **Span**: `{state['ticks_total']}` ticks ({pfx}{state['meta']['start_year']} -> {pfx}{state['year_int']}) | **SQLite**: `{db_meta['sqlite_kb']} KB` ({db_meta['event_rows']} events)",
        f"> **NetworkX**: `{nm['coalition_count']}` alliance blocs | Top bridges: `{nm['top_social_bridges'][:3]}` | **New Gods**: `{len(sifted['emergent_gods'])}` | **Living Friends**: `{sifted['emergent_friends_count']}` | **Causal Backbites**: `{len(sifted['causal_chains'])}` | **Black Swans**: `{sifted['black_swan_count']}`",
        "",
        "## 1. Major Epochal, Fuse & Causal Backbite Arcs",
    ]
    for ev in sifted["major_arcs"][:24]:
        lines.append(f"- **[T{ev['tick']:03d} · {pfx}{ev['year']} | {ev['kind']}] {ev['title']}**: {ev['summary']}")
    lines.append("\n## 2. Open-Slot Proposals (Candidate Canon Fills)")
    for pr in state["open_slot_proposals"]:
        lines.append(f"- **[T{pr['tick']:03d} · {pfx}{pr['year']} | `{pr['fuse_id']}`]** {pr['prompt']} -> **`{pr['selected_label']}`** (pool: `{', '.join(pr['candidates'])}`)")
    lines.append("\n## 3. Character Biographies & Surviving Grudges")
    for cid, bio in sifted["character_biographies"].items():
        grudge_s = f" | Grudges: {list(bio['grudges'].values())[:1]}" if bio["grudges"] else ""
        death_s = f" — {bio['death_cause']}" if bio.get("death_cause") else ""
        lines.append(f"- **{bio['name']}** (`{cid}` · {bio['race']} · {bio['status']} · age {bio['age']:.0f} · tier {bio['power_tier']} · {bio['events_count']} events){death_s}{grudge_s}")
    return "\n".join(lines) + "\n"


def run_world(
    pack_path: str | Path,
    fate_mode: str = "canon_anchored",
    ticks: int = 160,
    seed: int = 42,
    out_root: str | Path = "runs",
    run_id: str | None = None,
) -> dict[str, Any]:
    """Run one complete deterministic simulation and export SQLite, Snapshot, Sifted JSON & Chronicle."""
    pack = load_worldpack(pack_path)
    state = compile_world_state(pack, fate_mode=fate_mode, ticks=ticks, seed=seed, run_id=run_id)
    rng = random.Random(int(seed))
    for _ in range(int(ticks)):
        step_world(state, rng)

    out_dir = Path(out_root) / state["run_id"]
    out_dir.mkdir(parents=True, exist_ok=True)
    db_meta = persist_world_db_sqlite(state, out_dir / "world_db.sqlite", out_dir / "world_db_snapshot.json")
    sifted = sift_stories(out_dir / "world_db.sqlite", state)
    sifted_path = out_dir / "sifted_stories.json"
    sifted_path.write_text(json.dumps(sifted, ensure_ascii=False, indent=2), encoding="utf-8")

    fw = FirewallGuard(state["meta"].get("forbidden_terms"))
    chron_clean, fw_hits = fw.sanitize(_render_chronicle_markdown(state, sifted, db_meta))
    chron_path = out_dir / f"chronicle_{state['run_id']}.md"
    chron_path.write_text(chron_clean, encoding="utf-8")

    return {
        "run_id": state["run_id"], "pack_id": state["pack_id"], "fate_mode": fate_mode,
        "seed": seed, "ticks": ticks, "final_year": state["year_int"],
        "event_rows": db_meta["event_rows"], "sqlite_kb": db_meta["sqlite_kb"],
        "coalition_count": sifted["network_metrics"]["coalition_count"],
        "fuses_fired": sum(1 for f in state["world_db"]["attractor_fuses"].values() if f.get("fired")),
        "emergent_gods": len(sifted["emergent_gods"]), "living_friends": sifted["emergent_friends_count"],
        "unlocked_academia": len(sifted["unlocked_academia"]), "causal_backbites": len(sifted["causal_chains"]),
        "black_swans": sifted["black_swan_count"], "firewall_hits": len(fw_hits) + db_meta["firewall_hits"],
        "sqlite_path": db_meta["sqlite_path"], "chronicle_path": str(chron_path), "sifted_path": str(sifted_path),
    }


def run_multiverse(
    pack_path: str | Path,
    ticks: int = 160,
    n_runs: int = 6,
    base_seed: int = 1001,
    out_root: str | Path = "runs/multiverse",
) -> dict[str, Any]:
    """Run N parallel timelines (canon_anchored + ruthless_free) and export a comparison report."""
    out_base = Path(out_root)
    out_base.mkdir(parents=True, exist_ok=True)
    results: list[dict[str, Any]] = []
    for i in range(int(n_runs)):
        mode = "canon_anchored" if i < max(1, n_runs // 3) else "ruthless_free"
        seed = int(base_seed) + i * 17
        res = run_world(pack_path, fate_mode=mode, ticks=ticks, seed=seed, out_root=out_base, run_id=f"timeline_{i+1:02d}_{mode}_s{seed}")
        results.append(res)

    lines = [
        "# Multiverse Comparison Matrix",
        "",
        "| Timeline | Mode | Seed | Final Year | Events | Fuses | New Gods | Friends | Academia | Backbites | Black Swans |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in results:
        lines.append(f"| `{r['run_id']}` | `{r['fate_mode']}` | {r['seed']} | {r['final_year']} | {r['event_rows']} | {r['fuses_fired']} | {r['emergent_gods']} | {r['living_friends']} | {r['unlocked_academia']} | {r['causal_backbites']} | {r['black_swans']} |")
    cmp_path = out_base / "multiverse_compare.md"
    cmp_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    summary_path = out_base / "multiverse_summary.json"
    summary_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"runs": len(results), "compare_md": str(cmp_path), "summary_json": str(summary_path), "timelines": results}
