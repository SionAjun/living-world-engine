"""NetworkX Complex Graph Engine: Diplomacy Coalitions, Social Bridges & Era-Gated Talk-of-the-Town Rumors."""
from __future__ import annotations

import random
from typing import Any

import networkx as nx


def build_diplomacy_graph(state: dict[str, Any]) -> nx.Graph:
    """Build live undirected diplomacy graph over factions and sapient beast/non-human clans."""
    g = nx.Graph()
    wdb = state["world_db"]
    for fid, f in state["factions"].items():
        if f.get("status") == "active":
            g.add_node(fid, kind="faction", name=f["name"], power=float(f.get("power", 50.0)))
    for cid, c in (wdb["ecology_beasts"].get("sapient_clans") or {}).items():
        if c.get("status") == "active":
            g.add_node(cid, kind="sapient_clan", name=c["name"], power=float(c.get("power", 60.0)))
    for d in wdb["factions_shadows"].get("diplomacy_edges") or []:
        s, t = d["source"], d["target"]
        if s in g and t in g:
            g.add_edge(s, t, relation=d["relation"], trust=float(d.get("trust", 0.5)), trade=float(d.get("trade", 0.3)))
    return g


def analyze_world_networks(state: dict[str, Any]) -> dict[str, Any]:
    """Compute alliance coalition blocs and actor betweenness-centrality bridges via NetworkX."""
    dg = build_diplomacy_graph(state)
    ally_edges = [
        (u, v) for u, v, d in dg.edges(data=True)
        if d.get("relation") in ("allied_pact", "autonomous_ally", "sect_pillar", "coalition")
    ]
    ally_sub = dg.edge_subgraph(ally_edges)
    coalitions = [sorted(list(comp)) for comp in nx.connected_components(ally_sub)] if ally_sub.number_of_nodes() else []

    sg = nx.Graph()
    for e in (state["world_db"]["actors_social"].get("social_edges") or {}).values():
        pair = e.get("pair") or []
        if len(pair) == 2:
            sg.add_edge(pair[0], pair[1], kind=e.get("kind", "ally"), trust=float(e.get("trust", 0.5)))
    centrality = nx.betweenness_centrality(sg) if sg.number_of_nodes() >= 3 else {}
    top_bridges = sorted(centrality.items(), key=lambda kv: kv[1], reverse=True)[:6]

    return {
        "diplomacy_nodes": dg.number_of_nodes(),
        "diplomacy_edges": dg.number_of_edges(),
        "coalition_count": len(coalitions),
        "active_coalition_blocs": coalitions,
        "social_nodes": sg.number_of_nodes(),
        "social_edges": sg.number_of_edges(),
        "top_social_bridges": [{"actor_id": k, "centrality": round(v, 3)} for k, v in top_bridges],
    }


def propagate_tott_rumors(state: dict[str, Any], rng: random.Random) -> list[dict[str, Any]]:
    """Talk-of-the-Town style rumor propagation with strict era gating & 25% distortion into false_belief."""
    wdb = state["world_db"]
    ep_graph = wdb["epistemic_graph"]
    actors = state["actors"]
    y_now = int(state["year_int"])

    sg = nx.Graph()
    for e in (wdb["actors_social"].get("social_edges") or {}).values():
        pair = e.get("pair") or []
        if len(pair) == 2 and float(e.get("trust", 0.0)) >= 0.42:
            sg.add_edge(pair[0], pair[1], trust=float(e["trust"]))

    if sg.number_of_edges() == 0 or rng.random() > 0.16:
        return []

    active_props = [
        p for p in ep_graph.values()
        if p.get("active") and not p.get("resolved") and y_now >= int(p.get("min_year", y_now))
    ]
    if not active_props:
        return []

    pr = rng.choice(active_props)
    cstates = pr.setdefault("character_states", {})
    knowers = [
        aid for aid, st in cstates.items()
        if st in ("knows", "suspects") and aid in sg and actors.get(aid, {}).get("status") == "active"
    ]
    rng.shuffle(knowers)
    for src in knowers:
        for dst in sg.neighbors(src):
            if actors.get(dst, {}).get("status") != "active":
                continue
            if cstates.get(dst, "blind_to") == "blind_to":
                new_st = "false_belief" if rng.random() < 0.25 else "suspects"
                cstates[dst] = new_st
                s_nm, d_nm = actors[src]["name"], actors[dst]["name"]
                tag = "Rumor Distortion" if new_st == "false_belief" else "Whispered Lead"
                return [{
                    "tick": int(state["tick"]), "year": y_now,
                    "kind": "tott_rumor_spread", "source": "SOCIAL_GRAPH",
                    "prop_id": pr["id"],
                    "title": f"{tag}: {s_nm} leaks '{pr['topic'][:36]}' to {d_nm}",
                    "summary": f"Along a live social edge, {d_nm}'s epistemic state on '{pr['topic']}' shifts from blind_to -> {new_st}.",
                    "actors": [src, dst], "factions": [actors[dst]["faction_id"]],
                    "severity": "normal", "is_bifurcation": False,
                }]
    return []
