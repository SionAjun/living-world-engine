"""Command-Line Interface for Living World Engine (`lwe`)."""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from .models import load_worldpack
from .simulator import run_multiverse, run_world


def _default_pack_dir() -> Path:
    here = Path(__file__).resolve().parents[2]
    return here / "worldpacks" / "aetheria_realms"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="lwe", description="Living World Engine — Pluggable Emergent World Simulator")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_run = sub.add_parser("run", help="Run a single living-world timeline")
    p_run.add_argument("--pack", default=str(_default_pack_dir()), help="Path to WorldPack directory or JSON file")
    p_run.add_argument("--fate-mode", choices=("canon_anchored", "ruthless_free"), default="canon_anchored")
    p_run.add_argument("--ticks", type=int, default=160, help="Number of simulation ticks")
    p_run.add_argument("--seed", type=int, default=42)
    p_run.add_argument("--out", default="runs", help="Output directory")
    p_run.add_argument("--run-id", default=None)

    p_mv = sub.add_parser("multiverse", help="Run N parallel timelines and export comparison matrix")
    p_mv.add_argument("--pack", default=str(_default_pack_dir()), help="Path to WorldPack directory or JSON file")
    p_mv.add_argument("--ticks", type=int, default=160)
    p_mv.add_argument("--runs", type=int, default=6, help="Total parallel timelines (mixes canon_anchored & ruthless_free)")
    p_mv.add_argument("--base-seed", type=int, default=1001)
    p_mv.add_argument("--out", default="runs/multiverse")

    p_val = sub.add_parser("validate", help="Validate a WorldPack JSON against Pydantic v2 schema")
    p_val.add_argument("pack", help="Path to WorldPack directory or JSON file")

    p_init = sub.add_parser("init-pack", help="Scaffold a new WorldPack from the built-in fanfic/game template")
    p_init.add_argument("dest", help="Destination directory for your new WorldPack")

    args = parser.parse_args(argv)

    if args.cmd == "validate":
        pack = load_worldpack(args.pack)
        print(json.dumps({
            "valid": True, "pack_id": pack.meta.pack_id, "title": pack.meta.title,
            "realms": len(pack.realms), "factions": len(pack.factions),
            "actors": len(pack.actors), "fuses": len(pack.attractor_fuses),
        }, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "init-pack":
        src = Path(__file__).resolve().parents[2] / "worldpacks" / "fanfic_academy_template"
        dst = Path(args.dest)
        if dst.exists():
            raise SystemExit(f"Destination already exists: {dst}")
        shutil.copytree(src, dst)
        print(f"Created new WorldPack template at: {dst.resolve()}")
        return 0

    if args.cmd == "run":
        res = run_world(args.pack, fate_mode=args.fate_mode, ticks=args.ticks, seed=args.seed, out_root=args.out, run_id=args.run_id)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    if args.cmd == "multiverse":
        res = run_multiverse(args.pack, ticks=args.ticks, n_runs=args.runs, base_seed=args.base_seed, out_root=args.out)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
