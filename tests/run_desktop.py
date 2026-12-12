"""Run the desktop and sync regressions in a fresh, isolated Anki profile."""
import os
import socket
import subprocess
import sys
import tempfile
from pathlib import Path

from media_sync import wait_for_server

ROOT = Path(__file__).resolve().parents[1]


def main():
    root = ROOT / ".anki-test"
    root.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root, ignore_cleanup_errors=True) as name:
        run_suite(Path(name))


def run_suite(directory):
    print("Test profile:", directory, flush=True)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    server_dir = directory / "server"
    server_dir.mkdir()
    env = {**os.environ, "CALI_PLUS_TEST_RUN": directory.name}
    server_env = {**env, "SYNC_HOST": "127.0.0.1", "SYNC_PORT": str(port),
                  "SYNC_BASE": str(server_dir), "SYNC_USER1": "cali-sync-test:fixture-password"}
    with (directory / "cleanup-sync.log").open("wb") as log:
        server = subprocess.Popen(
            [sys.executable, "-c", "from anki.syncserver import run_sync_server; run_sync_server()"],
            env=server_env, stdout=log, stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        try:
            wait_for_server(server, port)
            client_env = {**env, "CALI_PLUS_TEST_SYNC_URL": f"http://127.0.0.1:{port}/"}
            for stage in ("write", "reopen", "preview"):
                subprocess.run([sys.executable, "-X", "utf8", "-u", "tests/smoke_anki.py", stage],
                               cwd=ROOT, env=client_env, check=True, timeout=150)
                status = (directory / f"{stage}.result").read_text(encoding="utf-8")
                if status != "PASS":
                    raise AssertionError(stage + ": " + status)
                print(stage, status, flush=True)
        finally:
            server.terminate()
            server.wait(10)
    subprocess.run([sys.executable, "-X", "utf8", "-u", "tests/media_sync.py"],
                   cwd=ROOT, env=env, check=True, timeout=120)


if __name__ == "__main__":
    main()
