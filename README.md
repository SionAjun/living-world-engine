# Living World Engine (`lwe`)

**Schema-First Emergent Multiverse & Narrative World Simulation Engine**
面向**长篇小说、同人二创、TRPG 战役与游戏世界观原型**的开源活世界演化内核。

> **Core Philosophy — A Living World, Not a Stage Play（让世界自己活起来，而不是围着主角演舞台剧）**
> Plug in any custom **WorldPack** (realms, factions, races, sapient beast clans, pantheon ceilings, shadow triads, characters, secrets & open-slot plot fuses), run single or parallel multiverse timelines, and inspect the resulting **9-table SQLite world database**, **NetworkX social/diplomacy graphs**, **causal backbite chains**, and **Felt-style sifted character biographies**.

---

## Architecture / 核心架构

```mermaid
flowchart LR
    WP["WorldPack JSON\n(Novel / Fanfic / Game IP)"] --> COMP["Pydantic v2 Compiler\n(Zero Hardcoded Lore)"]
    COMP --> SIM["Multi-Scale Tick Loop"]
    SIM --> GEV["McFadden Nested-GEV\n+ Contextual Bandit Weights"]
    SIM --> FRECHET["Fréchet Heavy-Tail GEV\n(Black Swans & Miracles)"]
    SIM --> GRAPH["NetworkX Graph Engine\n(Coalitions + TotT Rumors)"]
    SIM --> CAUSAL["Causal Backbite Engine\n+ Combinatorial Synthesis"]
    SIM --> DB["9-Table SQLite DB\n+ Game JSON Snapshot"]
    DB --> SIFT["Felt-Style SQLite Story Sifter\n(Chronicles + Character Bios)"]
```

### Why It Feels Alive (6 Core Pillars)
1. **100% Pluggable `WorldPack` Schema (`models.py`)** — Zero hardcoded characters or settings. Swap one JSON file to simulate dark-fantasy multiverses, anime/game fanfiction, or tabletop RPG campaigns.
2. **McFadden Nested-GEV Discrete Choice + Online Bandit Adaptation (`gev_choice.py`)** — Relaxes rigid IIA across correlated strategic nests (diplomacy, faction/shadow politics, knowledge/faith, open emergence) while agents continuously adapt utility weights from outcomes.
3. **Fréchet Heavy-Tail Black-Swan Channel (`gev_choice.py`)** — Generates genuinely rare heavy-tail absurdities, coincidences, and miracles ($\xi > 0$) instead of uniform random noise.
4. **NetworkX Diplomacy Coalitions & Era-Gated Talk-of-the-Town Rumors (`world_graph.py`)** — Detects live multi-species alliance blocs and small-world social bridges (`betweenness_centrality`); secrets spread along trusted social edges with a 25% distortion rate into `false_belief` and strict era-gating (zero premature spoilers).
5. **Causal Backbite & Combinatorial Entity Synthesis (`causal_engine.py`)** — No static SSR card pools: new local deities and multi-race living friends are combinatorially grounded in live realm laws & crises (while `cosmic_ceiling` gods obey `direct_appearance: false`). Violent deaths permanently mutate survivors' `vengeance` utility weights and create grudge-driven causal chains.
6. **9-Table Event-Sourced SQLite DB & Felt-Style Story Sifter (`database.py`)** — Every run persists `realms`, `topology`, `races_domains`, `ecology_beasts`, `pantheon_faiths`, `factions_shadows`, `academia_craft`, `actors_social`, and `event_ledger` to `world_db.sqlite` + `world_db_snapshot.json`, then queries SQL to sift multi-thread arcs and independent biographies.

---

## 30-Second Quickstart / 30 秒快速上手

Requires **Python 3.10+**.

```bash
git clone https://github.com/SionAjun/living-world-engine.git
cd living-world-engine
pip install -e .
```

### 1. Run the Built-In Multi-Realm Demo (`aetheria_realms`)
```bash
lwe run --pack worldpacks/aetheria_realms --ticks 160 --seed 42
```

### 2. Run a 6-Timeline Parallel Multiverse Comparison (`canon_anchored` vs `ruthless_free`)
```bash
lwe multiverse --pack worldpacks/aetheria_realms --ticks 160 --runs 6 --base-seed 1001
```
Inspect `runs/multiverse/multiverse_compare.md` plus each timeline's `world_db.sqlite`, `world_db_snapshot.json`, `sifted_stories.json`, and `chronicle_*.md`.

### 3. Run Your Own Fanfic or Game World in 3 Minutes / 3 分钟接入同人或游戏世界观
```bash
# Scaffold a clean starter pack from the built-in fanfic/academy template
lwe init-pack my_world

# Edit my_world/worldpack.json (swap in your characters, factions, secrets & fuses)
lwe validate my_world

# Simulate 8 parallel universes!
lwe multiverse --pack my_world --ticks 120 --runs 8
```

---

## WorldPack Anatomy (`worldpack.json`)

| Section | Purpose |
|---|---|
| `meta` | Pack title, calendar prefix, `years_per_tick`, lifespan scaling, power tracks, `forbidden_terms` firewall, initial macro clocks |
| `realms` & `topology` | Multi-realm natural laws, scheduled undiscovered realms (`discovered: false`), live-map versions & cross-realm cut-ins |
| `races`, `sapient_beast_clans`, `wild_species` | Non-human evolutionary roots + **sapient beast nations with real diplomacy pacts** |
| `pantheon_faiths` | `cosmic_ceiling` gods (`direct_appearance: false`) + regional faiths + combinatorial new-god synthesis |
| `factions`, `shadow_triads`, `diplomacy_edges` | Surface powers + underground syndicates with **white / gray / black internal fault lines** |
| `academia_craft` | Research & craft evolution tree with world-clock unlock effects |
| `actors`, `social_edges`, `epistemic_propositions` | Independent character arcs, multi-node social graphs & 3-layer epistemic secrets (`world_truth` vs `knows / suspects / false_belief / blind_to`) |
| `attractor_fuses` | Declarative condition-driven dramatic milestones with **`open_slots`** filled dynamically from live state |
| `emergent_grammar` & `black_swan_seeds` | Combinatorial naming/vocation grammar + custom heavy-tail absurdity seeds |

---

## Dual Fate Modes

- **`canon_anchored`**: Preserves core-protected protagonists while letting offscreen factions, alliances, open slots, new gods, living friends, and black swans branch organically.
- **`ruthless_free`**: Removes all protagonist protection. Core heroes can die in tick 10 — the rest of the world keeps evolving autonomously, triggering survivor grudges, regime shifts, and completely new histories.

## Testing

```bash
python -m unittest discover -s tests -v
```

## License

MIT — fork it, plug in your favorite worlds, and break the stage play.
