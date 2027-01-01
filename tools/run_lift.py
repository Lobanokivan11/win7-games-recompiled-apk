import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ext/x86-recomp-lifter/tools"))
from lift_game import collect_functions, emit_functions, emit_dispatch


def parse_addr(val):
    if isinstance(val, int):
        return val
    if isinstance(val, str):
        return int(val, 16) if val.lower().startswith("0x") else int(val)
    raise ValueError(f"Unsupported address value: {val!r}")


def load_catalog(path: Path) -> list[dict]:
    if not path.exists():
        return []
    raw = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(raw, dict):
        items = raw.get("functions", raw.get("entries", []))
    else:
        items = raw
    catalog = []
    for item in items:
        addr = parse_addr(item["address"] if isinstance(item, dict) else item)
        catalog.append({"address": addr})
    return catalog


def load_gap_seeds(path: Path) -> set[int]:
    if not path.exists():
        return set()
    raw = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(raw, dict):
        items = raw.get("seeds", raw.get("addresses", raw.get("functions", [])))
    else:
        items = raw
    seeds = set()
    for item in items:
        addr = parse_addr(item["address"] if isinstance(item, dict) else item)
        seeds.add(addr)
    return seeds


def main():
    if len(sys.argv) < 2:
        print("Usage: python tools/run_lift.py <game_dir>", file=sys.stderr)
        sys.exit(1)

    game_dir = Path(sys.argv[1]).resolve()
    modules_cfg = json.loads((ROOT / "config/modules.json").read_text(encoding="utf-8"))
    build_cfg = json.loads((ROOT / "android/game/build.json").read_text(encoding="utf-8"))
    game_id = build_cfg.get("edition", game_dir.name)
    analysis_dir = ROOT / "analysis" / game_id
    generated_dir = ROOT / "generated"
    generated_dir.mkdir(parents=True, exist_ok=True)

    jobs = max(1, os.cpu_count() or 1)
    collected = []
    all_live_addresses = set()

    # 1. Collect functions across every module in this game
    for mod in modules_cfg["modules"]:
        mname = mod["name"]
        bin_path = game_dir / mod["file"]
        catalog = load_catalog(analysis_dir / f"{mname}_aug.json")
        extra_seeds = load_gap_seeds(analysis_dir / f"{mname}_gaps.json")

        info, imports, decoder, functions, rejected = collect_functions(
            bin_path,
            catalog,
            extra_entries=extra_seeds,
            label=f"{game_id}:{mname}",
            compact=True,
            jobs=jobs,
        )
        collected.append((mod, info, imports, decoder, functions))
        all_live_addresses.update(functions.keys())

    # 2. Emit per-module C files & headers (passing all_live_addresses for cross-module calls)
    headers = []
    manifest = {"edition": game_id, "modules": {}}

    for mod, info, imports, decoder, functions in collected:
        mname = mod["name"]
        header_name = f"recomp_{mname}.h"
        headers.append(header_name)
        cross_module_entries = all_live_addresses - set(functions.keys())

        stats = emit_functions(
            generated_dir,
            imports,
            decoder,
            functions,
            label=f"{game_id}:{mname}",
            header_name=header_name,
            chunk_prefix=f"recomp_{mname}",
            additional_entries=cross_module_entries,
            jobs=jobs,
        )
        manifest["modules"][mname] = {
            "file": mod["file"],
            "exe": mod["exe"],
            "header": header_name,
            **stats,
        }

    # 3. Emit the merged global dispatch table across all modules in the game
    emit_dispatch(generated_dir / "recomp_dispatch.c", sorted(all_live_addresses), headers)
    (generated_dir / "lift_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Lifted {len(all_live_addresses)} total functions for {game_id} into {generated_dir}")


if __name__ == "__main__":
    main()
