"""Opt-in integration test using new, isolated base and Space Age maps."""
from __future__ import annotations

import argparse
import json
import secrets
import socket
import subprocess
import tempfile
import time
import zipfile
from pathlib import Path

from factorio_server_manager.app import detect_factorio_version, wait_for_saved_zip
from factorio_server_manager.core import ServerProfile, build_server_command, write_runtime_files
from factorio_server_manager.rcon import RconError, execute_rcon
from factorio_server_manager.shortcuts import build_online_players_query, parse_online_players


def unused_port(kind: int) -> int:
    with socket.socket(socket.AF_INET, kind) as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def check_mode(executable: Path, root: Path, space_age: bool) -> None:
    mods = root / "mods"
    mods.mkdir()
    official = ["base", "elevated-rails", "quality", "recycler", "space-age"]
    (mods / "mod-list.json").write_text(json.dumps({"mods": [
        {"name": name, "enabled": name == "base" or space_age}
        for name in official
    ]}), encoding="utf-8")
    profile = ServerProfile(
        factorio_exe=str(executable), save_file=str(root / "test-save.zip"),
        mods_directory=str(mods), server_name="Local compatibility test",
        game_port=unused_port(socket.SOCK_DGRAM), rcon_port=unused_port(socket.SOCK_STREAM),
        public_visibility=False, lan_visibility=False,
    )
    files = write_runtime_files(root / "runtime", profile, game_password="", factorio_token="")
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    create = subprocess.run([
        str(executable), "--config", str(files.config), "--mod-directory", str(mods),
        "--create", profile.save_file, "--map-gen-seed", "2828",
    ], stdin=subprocess.DEVNULL, capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=120, creationflags=flags)
    if create.returncode not in (0, 1) or not Path(profile.save_file).is_file():
        raise RuntimeError(f"Map creation failed:\n{create.stdout}\n{create.stderr}")
    with zipfile.ZipFile(profile.save_file) as archive:
        if archive.testzip() is not None:
            raise RuntimeError("Created map failed ZIP integrity check")
    profile.validate()
    password = secrets.token_urlsafe(24)
    command = build_server_command(profile, files, rcon_password=password, rcon_bind_local=True)
    command.extend(["--bind", "127.0.0.1"])
    with (root / "server-output.log").open("w", encoding="utf-8") as output:
        process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=output,
            stderr=subprocess.STDOUT, creationflags=flags)
        try:
            deadline = time.monotonic() + 90
            while True:
                if process.poll() is not None:
                    raise RuntimeError("Server exited before RCON was ready")
                try:
                    response = execute_rcon("127.0.0.1", profile.rcon_port, password,
                        build_online_players_query(), timeout=1)
                    if not response.strip().startswith("Online players (0)"):
                        raise RuntimeError(f"Unexpected player response: {response!r}")
                    if parse_online_players(response):
                        raise RuntimeError("A new test map must have no online players")
                    break
                except (OSError, RconError):
                    if time.monotonic() >= deadline:
                        raise RuntimeError("Timed out waiting for local RCON")
                    time.sleep(0.25)
            previous_mtime_ns = Path(profile.save_file).stat().st_mtime_ns
            execute_rcon("127.0.0.1", profile.rcon_port, password, "/server-save")
            wait_for_saved_zip(Path(profile.save_file), previous_mtime_ns)
            # Match the manager's save-before-terminate Windows shutdown flow.
            process.terminate()
            process.wait(timeout=15)
        finally:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=15)
    log = (root / "server-output.log").read_text(encoding="utf-8", errors="replace")
    for name in (["base", "space-age", "elevated-rails", "quality", "recycler"] if space_age else ["base"]):
        if f"Loading mod {name} " not in log:
            raise RuntimeError(f"Expected mod was not loaded: {name}")
    if not space_age and "Loading mod space-age " in log:
        raise RuntimeError("Space Age was unexpectedly enabled for the base test")
    if "Hosting game at" not in log:
        raise RuntimeError("Server did not reach the hosting state")
    print(f"{'SPACE_AGE' if space_age else 'BASE'}: startup, RCON, save and ZIP integrity passed", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--factorio-exe", required=True, type=Path)
    args = parser.parse_args()
    executable = args.factorio_exe.resolve()
    print(f"Factorio {detect_factorio_version(str(executable))}", flush=True)
    for space_age in (False, True):
        with tempfile.TemporaryDirectory(prefix="factorio-manager-smoke-") as directory:
            root = Path(directory)
            try:
                check_mode(executable, root, space_age)
            except Exception:
                log = root / "server-output.log"
                if log.is_file():
                    print(log.read_text(encoding="utf-8", errors="replace"), flush=True)
                raise
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
