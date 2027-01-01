import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD_TOOLS = ROOT / "ext/android-port-build/tools"
ANDROID_BUILD_DIR = ROOT / "build/android"
STAGED_LIBS_DIR = ROOT / "build/multi_libs"
ASSETS_GAMES_DIR = ROOT / "android/app/assets/games"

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

def run_py(script: Path, *args, env=None):
    cmd = [sys.executable, str(script), *map(str, args)]
    print("+", " ".join(cmd))
    subprocess.run(cmd, check=True, cwd=ROOT, env=env)

def sync_dir(src: Path, dst: Path):
    if dst.exists():
        shutil.rmtree(dst)
    if src.exists():
        shutil.copytree(src, dst)

def build_single_library(game: dict):
    gid = game["id"]
    lib_name = game["lib"]
    cache = ROOT / "lifted_cache" / gid

    print(f"\n=== Building native library for {gid} (lib{lib_name}.so) ===")

    # 1. Restore this game's lifted C, call-protocol/x87 plans, modules.json, and pe_tables.inc
    sync_dir(cache / "generated", ROOT / "generated")
    sync_dir(cache / "build" / "call-protocol", ROOT / "build/call-protocol")
    sync_dir(cache / "build" / "call-protocol-v2", ROOT / "build/call-protocol-v2")
    shutil.copy2(cache / "modules.json", ROOT / "config/modules.json")
    shutil.copy2(cache / "pe_tables.inc", ROOT / "android/game/pe_tables.inc")

    # 2. Update android/game/build.json with this game's edition and library name
    build_json_path = ROOT / "android/game/build.json"
    build_cfg = json.loads(build_json_path.read_text(encoding="utf-8"))
    build_cfg["edition"] = gid
    build_cfg["library"] = lib_name
    build_cfg["apk"] = "win7games.apk"
    build_json_path.write_text(json.dumps(build_cfg, indent=2), encoding="utf-8")

    # 3. Pass per-game C macros via CFLAGS so port_game.h compiles with this game's exe & logs
    game_cflags = " ".join([
        f'-DPORT_GAME_NAME=\\"{game["title"]}\\"',
        f'-DPORT_LOG_TAG=\\"{gid}\\"',
        f'-DPORT_LOG_FILE=\\"{gid}.log\\"',
        f'-DPORT_CRASH_FILE=\\"{gid}-crash.txt\\"',
        f'-DPORT_GAME_ROOT=\\"C:\\\\\\\\Games\\\\\\\\{gid}\\"',
        f'-DPORT_GAME_EXE=\\"{game["exe"]}\\"',
        f'-DPORT_GAME_STORAGE=\\"/sdcard/win7games/{gid}\\"',
    ])
    env = os.environ.copy()
    env["CFLAGS"] = f"{env.get('CFLAGS', '')} {game_cflags}".strip()
    env["CXXFLAGS"] = f"{env.get('CXXFLAGS', '')} {game_cflags}".strip()

    # 4. Run build_android.py to compile libport_<id>.so
    run_py(BUILD_TOOLS / "build_android.py", env=env)

    # 5. Copy the resulting .so into build/multi_libs/ so the next iteration doesn't overwrite/clean it
    built_so = ANDROID_BUILD_DIR / f"lib{lib_name}.so"
    if not built_so.exists():
        # Check CMake output subdirectories if build_android.py places it deeper
        matches = list(ANDROID_BUILD_DIR.rglob(f"lib{lib_name}.so"))
        if not matches:
            raise FileNotFoundError(f"Expected {built_so} after build_android.py, but it was not found.")
        built_so = matches[0]

    STAGED_LIBS_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(built_so, STAGED_LIBS_DIR / f"lib{lib_name}.so")

def stage_all_assets():
    print("\n=== Staging all 11 games' assets into android/app/assets/games/ ===")
    ASSETS_GAMES_DIR.mkdir(parents=True, exist_ok=True)
    for game in GAMES:
        gid = game["id"]
        src_dir = BASE_FILES / game["src_sub"]
        dst_dir = ASSETS_GAMES_DIR / gid
        if not src_dir.exists():
            raise FileNotFoundError(f"Missing PC game folder: {src_dir}")
        sync_dir(src_dir, dst_dir)

def build_final_apk():
    print("\n=== Restoring all 11 .so libraries and building win7games.apk ===")
    # Copy all 11 staged .so files into build/android/ (and wherever build_apk.py stages JNI libs)
    for so_file in STAGED_LIBS_DIR.glob("libport_*.so"):
        shutil.copy2(so_file, ANDROID_BUILD_DIR / so_file.name)

    # Run build_apk.py (skipping native rebuild if supported, or packaging all staged libs)
    run_py(BUILD_TOOLS / "build_apk.py")

if __name__ == "__main__":
    if STAGED_LIBS_DIR.exists():
        shutil.rmtree(STAGED_LIBS_DIR)

    for game in GAMES:
        build_single_library(game)

    stage_all_assets()
    build_final_apk()
    print("\nDone! APK built at build/apk/win7games.apk")
