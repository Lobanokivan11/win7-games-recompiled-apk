import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIFTER = ROOT / "ext/x86-recomp-lifter"
PCRECOMP = LIFTER / "reference/pcrecomp/tools"
BUILD_TOOLS = ROOT / "ext/android-port-build/tools"

BASE_FILES = ROOT / "base-files/win7games32"

GAMES = [
    {"id": "Backgammon",      "title": "Backgammon",       "lib": "port_backgammon",      "exe": "bckgzm.exe",          "src_sub": "Multiplayer/Backgammon"},
    {"id": "Checkers",        "title": "Checkers",         "lib": "port_checkers",        "exe": "chkrzm.exe",          "src_sub": "Multiplayer/Checkers"},
    {"id": "Chess",           "title": "Chess",            "lib": "port_chess",           "exe": "chess.exe",           "src_sub": "Chess"},
    {"id": "FreeCell",        "title": "FreeCell",         "lib": "port_freeCell",        "exe": "FreeCell.exe",        "src_sub": "FreeCell"},
    {"id": "Hearts",          "title": "Hearts",           "lib": "port_hearts",          "exe": "Hearts.exe",          "src_sub": "Hearts"},
    {"id": "Mahjong",         "title": "Mahjong",          "lib": "port_mahjong",         "exe": "Mahjong.exe",         "src_sub": "Mahjong"},
    {"id": "Minesweeper",     "title": "Minesweeper",      "lib": "port_minesweeper",     "exe": "Minesweeper.exe",     "src_sub": "Minesweeper"},
    {"id": "Purble_Place",    "title": "Purble Place",     "lib": "port_purble_place",    "exe": "PurblePlace.exe",     "src_sub": "Purble Place"},
    {"id": "Solitaire",       "title": "Solitaire",        "lib": "port_solitaire",       "exe": "Solitaire.exe",       "src_sub": "Solitaire"},
    {"id": "Spades",          "title": "Spades",           "lib": "port_spades",          "exe": "shvlzm.exe",          "src_sub": "Multiplayer/Spades"},
    {"id": "SpiderSolitaire", "title": "Spider Solitaire", "lib": "port_spiderSolitaire", "exe": "SpiderSolitaire.exe", "src_sub": "SpiderSolitaire"},
]

def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def run_py(script: Path, *args):
    cmd = [sys.executable, str(script), *map(str, args)]
    print("+", " ".join(cmd))
    subprocess.run(cmd, check=True, cwd=ROOT)

def generate_modules_json(game_dir: Path, exe_name: str) -> dict:
    modules = []
    used_names = set()
    for p in sorted(game_dir.iterdir()):
        if p.suffix.lower() not in (".exe", ".dll"):
            continue
        is_exe = p.name.lower() == exe_name.lower()
        base_name = p.stem.lower()
        if base_name in used_names:
            base_name = f"{base_name}_{p.suffix.lower().lstrip('.')}"
        used_names.add(base_name)

        pe_tmp = ROOT / "build/tmp_pe.json"
        pe_tmp.parent.mkdir(parents=True, exist_ok=True)
        run_py(PCRECOMP / "pe/pe_analyze.py", p, "--json", pe_tmp)
        pe_info = json.loads(pe_tmp.read_text(encoding="utf-8"))
        image_base = hex(pe_info.get("image_base", 0x400000))
        has_code = any(
            sec.get("is_code") or (sec.get("characteristics", 0) & 0x20)
            for sec in pe_info.get("sections", [])
        )
        if not is_exe and (not has_code or pe_info.get("code_size", 1) == 0):
            print(f"Skipping resource-only DLL (no code to lift): {p.name}")
            continue
        modules.append({
            "name": base_name,
            "file": p.name,
            "sha256": sha256_file(p),
            "base": image_base,
            "exe": is_exe,
        })
    return {"modules": modules}

def lift_game_to_cache(game: dict):
    gid = game["id"]
    exe_name = game["exe"]
    game_dir = BASE_FILES / game["src_sub"]
    if not game_dir.is_dir():
        raise FileNotFoundError(f"Missing game folder: {game_dir}")
    if (ROOT / "lifted_cache" / gid / "pe_tables.inc").exists():
        print(f"\n=== Skipping {gid} (already cached in lifted_cache/{gid}) ===")
        return
    print(f"\n=== Analyzing & Lifting {gid} ===")
    for d in (ROOT / "generated", ROOT / "build/call-protocol", ROOT / "analysis" / gid):
        if d.exists():
            shutil.rmtree(d)
    (ROOT / "analysis" / gid).mkdir(parents=True, exist_ok=True)

    # 1. Build modules.json & set edition in build.json
    modules_cfg = generate_modules_json(game_dir, exe_name)
    (ROOT / "config/modules.json").write_text(json.dumps(modules_cfg, indent=2), encoding="utf-8")

    build_json = ROOT / "android/game/build.json"
    bcfg = json.loads(build_json.read_text(encoding="utf-8"))
    bcfg["edition"] = gid
    bcfg["library"] = f"port_{gid.lower()}"
    build_json.write_text(json.dumps(bcfg, indent=2), encoding="utf-8")

    # 2. Run function discovery + lift for each module
    for mod in modules_cfg["modules"]:
        bin_path = game_dir / mod["file"]
        mname = mod["name"]
        adir = ROOT / "analysis" / gid
        vtables = adir / f"{mname}_vtables.json"
        funcs = adir / f"{mname}_funcs.json"
        aug = adir / f"{mname}_aug.json"
        gaps = adir / f"{mname}_gaps.json"

        run_py(PCRECOMP / "cpp/vtable_scan.py", bin_path, "-o", vtables)
        run_py(PCRECOMP / "disasm/disasm32.py", bin_path, "-o", funcs)
        run_py(LIFTER / "tools/augment_catalog.py", bin_path, funcs, vtables, "-o", aug)
        run_py(LIFTER / "tools/gap_seeds.py", bin_path, aug, "-o", gaps)

    # 3. Run your lift driver (emits C into generated/), then make_pe_tables & call_protocol
    run_py(ROOT / "tools/run_lift.py", game_dir)
    run_py(BUILD_TOOLS / "make_pe_tables.py")
    run_py(LIFTER / "tools/call_protocol.py", "--out", ROOT / "build/call-protocol/summary.json")
    run_py(LIFTER / "tools/call_protocol.py", "--out", ROOT / "build/call-protocol-v2/summary.json")

    # 4. Save everything into lifted_cache/<gid>/
    cache = ROOT / "lifted_cache" / gid
    if cache.exists():
        shutil.rmtree(cache)
    cache.mkdir(parents=True)
    shutil.copytree(ROOT / "generated", cache / "generated")
    if (ROOT / "build/call-protocol").exists():
        shutil.copytree(ROOT / "build/call-protocol", cache / "build/call-protocol")
    if (ROOT / "build/call-protocol-v2").exists():
        shutil.copytree(ROOT / "build/call-protocol-v2", cache / "build/call-protocol-v2")
    shutil.copy2(ROOT / "config/modules.json", cache / "modules.json")
    shutil.copy2(ROOT / "android/game/pe_tables.inc", cache / "pe_tables.inc")

if __name__ == "__main__":
    for g in GAMES:
        lift_game_to_cache(g)
