"""Create cheat-marked maps, repair copies, and verify game reload/resave."""
from __future__ import annotations

import argparse
import shutil
import socket
import subprocess
import tempfile
import time
from pathlib import Path

from factorio_server_manager.achievement_flags import clear_achievement_flags
from factorio_server_manager.app import wait_for_saved_zip
from factorio_server_manager.core import ServerProfile, build_server_command, write_runtime_files
from factorio_server_manager.rcon import RconError, execute_rcon
from tests.local_smoke import check_mode, unused_port


def load_and_save(executable: Path, save: Path, mods: Path, root: Path, *, mark: bool = False) -> None:
    profile = ServerProfile(
        factorio_exe=str(executable), save_file=str(save), mods_directory=str(mods),
        public_visibility=False, lan_visibility=False,
        game_port=unused_port(socket.SOCK_DGRAM), rcon_port=unused_port(socket.SOCK_STREAM),
    )
    files = write_runtime_files(root / "runtime", profile, game_password="", factorio_token="")
    password = "local-test-only"
    command = build_server_command(profile, files, rcon_password=password, rcon_bind_local=True)
    command.extend(["--bind", "127.0.0.1"])
    log_path = root / "game.log"
    with log_path.open("w", encoding="utf-8") as log:
        process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=log,
            stderr=subprocess.STDOUT, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        def query(command: str) -> str:
            return execute_rcon("127.0.0.1", profile.rcon_port, password, command, timeout=2)
        try:
            deadline = time.monotonic() + 120
            while True:
                if process.poll() is not None:
                    raise RuntimeError("Game exited: " + log_path.read_text(encoding="utf-8", errors="replace"))
                try:
                    query("/players online")
                    break
                except (OSError, RconError):
                    if time.monotonic() > deadline:
                        raise RuntimeError("Timed out waiting for test server")
                    time.sleep(0.2)
            if mark:
                # First invocation can set the confirmation tick without executing.
                response = ""
                for _ in range(2):
                    response = query('/sc rcon.print("achievement-regression")')
                if "achievement-regression" not in response:
                    raise RuntimeError("Lua test command did not execute")
            previous = save.stat().st_mtime_ns
            query("/server-save")
            wait_for_saved_zip(save, previous)
        finally:
            if process.poll() is None:
                process.terminate()
            process.wait(timeout=15)


def verify_repair(executable: Path, save: Path, mods: Path, root: Path) -> None:
    result = clear_achievement_flags(save)
    if not result.changed or not result.command_was_set:
        raise RuntimeError("Expected a cheat-marked test save")
    if clear_achievement_flags(save).changed:
        raise RuntimeError("Repair was not idempotent")
    load_and_save(executable, save, mods, root)
    if clear_achievement_flags(save).changed:
        raise RuntimeError("Game resave restored the cheat flags")
    print("Repair, game reload, RCON resave and clean-flag verification passed", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--factorio-exe", required=True, type=Path)
    parser.add_argument("--source-save", type=Path)
    parser.add_argument("--mods-directory", type=Path)
    args = parser.parse_args()
    executable = args.factorio_exe.resolve()
    if args.source_save and not args.mods_directory:
        parser.error("--source-save requires --mods-directory")
    with tempfile.TemporaryDirectory(prefix="factorio-achievement-test-") as directory:
        root = Path(directory)
        if args.source_save:
            save = root / "test-save.zip"
            shutil.copy2(args.source_save, save)
            mods = root / "mods"
            shutil.copytree(args.mods_directory, mods)
            verify_repair(executable, save, mods, root)
        else:
            for mode in ("base", "space-age"):
                case = root / mode
                case.mkdir()
                check_mode(executable, case, mode == "space-age")
                save, mods = case / "test-save.zip", case / "mods"
                load_and_save(executable, save, mods, case, mark=True)
                verify_repair(executable, save, mods, case)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
