"""Runs the real program, including a crash and a second launch."""

import os
import signal
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

BACKEND = Path(__file__).parents[1]


@pytest.fixture
def launch(tmp_path):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = os.environ | {"ALMANAC_PORT": str(port), "ALMANAC_DATA_DIR": str(tmp_path / "data")}
    started = []

    def start(*args, wait=True):
        process = subprocess.Popen(
            [sys.executable, "-m", "app", *args],
            cwd=BACKEND,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        started.append(process)
        if wait:
            for _ in range(100):
                try:
                    urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=1)
                    return process
                except OSError:
                    time.sleep(0.1)
            raise AssertionError("server did not start")
        return process

    yield start
    for process in started:
        if process.poll() is None:
            process.kill()
        process.communicate()


def test_crash_restart_second_launch_and_clean_stop(launch):
    first = launch("serve", "--no-browser")
    first.kill()  # simulated power loss
    first.wait()
    second = launch("serve", "--no-browser")
    duplicate = launch("serve", "--no-browser", wait=False)
    assert "already running" in duplicate.communicate(timeout=10)[0]
    refused = launch("restore", "x.db", wait=False)
    assert "Stop Almanac first" in refused.communicate(timeout=10)[0]
    second.send_signal(signal.SIGINT)
    assert second.wait(timeout=10) in (0, -signal.SIGINT)


def test_damaged_database_explains_recovery(launch, tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "almanac.db").write_bytes(b"garbage" * 1000)
    process = launch("serve", "--no-browser", wait=False)
    output = process.communicate(timeout=10)[0]
    assert process.returncode == 1
    assert "To recover" in output and "Traceback" not in output


def test_start_script_restores_from_the_folder_you_are_in(tmp_path):
    env = os.environ | {"ALMANAC_PORT": "8799", "ALMANAC_DATA_DIR": str(tmp_path / "data")}
    script = BACKEND.parent / "start.command"

    def run(*args):
        result = subprocess.run(
            [script, *args], cwd=tmp_path, env=env, capture_output=True, text=True, timeout=60
        )
        assert result.returncode == 0, result.stdout + result.stderr
        return result.stdout

    run("backup")
    saved = next((tmp_path / "data" / "backups").glob("*.db"))
    saved.rename(tmp_path / "my backup.db")
    assert "Restored" in run("restore", "my backup.db")
