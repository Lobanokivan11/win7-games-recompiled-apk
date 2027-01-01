import json, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIFTER = ROOT / "ext/x86-recomp-lifter"
PCRECOMP = LIFTER / "reference/pcrecomp/tools"

def run(cmd):
    subprocess.run([sys.executable, *map(str, cmd)], check=True, cwd=ROOT)

def analyze_and_lift_game(game_id: str, game_dir: Path, modules_cfg: dict):
    work_analysis = ROOT / "analysis" / game_id
    work_analysis.mkdir(parents=True, exist_ok=True)

    # 1. Write active config/modules.json & set edition in android/game/build.json
    (ROOT / "config/modules.json").write_text(json.dumps(modules_cfg, indent=2))
    build_json_path = ROOT / "android/game/build.json"
    build_cfg = json.loads(build_json_path.read_text())
    build_cfg["edition"] = game_id
    build_cfg["library"] = f"port_{game_id}"
    build_json_path.write_text(json.dumps(build_cfg, indent=2))

    # 2. Clean generated/ and build/call-protocol so edition tags never collide
    for folder in (ROOT / "generated", ROOT / "build/call-protocol"):
        if folder.exists():
            shutil.rmtree(folder)

    # 3. Run MSVC discovery pipeline on every module in the game
    for mod in modules_cfg["modules"]:
        name = mod["name"]
        bin_path = game_dir / mod["file"]
        pe_json = work_analysis / f"{name}_pe.json"
        vtables_json = work_analysis / f"{name}_vtables.json"
        funcs_json = work_analysis / f"{name}_funcs.json"
        aug_json = work_analysis / f"{name}_funcs_aug.json"
        gaps_json = work_analysis / f"{name}_gaps.json"

        run([PCRECOMP / "pe/pe_analyze.py", bin_path, "--json", pe_json])
        run([PCRECOMP / "cpp/vtable_scan.py", bin_path, "-o", vtables_json])
        run([PCRECOMP / "disasm/disasm32.py", bin_path, "-o", funcs_json])
        run([LIFTER / "tools/augment_catalog.py", bin_path, funcs_json, vtables_json, "-o", aug_json])
        run([LIFTER / "tools/gap_seeds.py", bin_path, aug_json, "-o", gaps_json])

    # 4. Call your lift driver (using lift_game.collect_functions & emit_functions)
    # and generate PE tables + whole-program call protocol summary
    run([ROOT / "ext/android-port-build/tools/make_pe_tables.py"])
    run([LIFTER / "tools/call_protocol.py", "--out", ROOT / "build/call-protocol/summary.json"])
    run([LIFTER / "tools/call_protocol.py", "--out", ROOT / "build/call-protocol-v2/summary.json"])
