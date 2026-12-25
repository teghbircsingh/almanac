"""Command line: `python -m app [serve|backup|restore FILE]`."""

import argparse
import json
import socket
import sqlite3
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

import uvicorn

from . import db
from .config import Config, load_config
from .main import create_app


def is_running(config: Config) -> bool:
    try:
        url = f"http://{config.host}:{config.port}/api/health"
        with urllib.request.urlopen(url, timeout=1) as response:
            return json.load(response).get("app") == "almanac"
    except (OSError, ValueError):
        return False


def port_taken(config: Config) -> bool:
    with socket.socket() as probe:
        probe.settimeout(1)
        return probe.connect_ex((config.host, config.port)) == 0


def open_when_ready(config: Config) -> None:
    for _ in range(60):
        if is_running(config):
            webbrowser.open(f"http://{config.host}:{config.port}")
            return
        time.sleep(0.25)


def serve(config: Config, open_browser: bool) -> int:
    url = f"http://{config.host}:{config.port}"
    if is_running(config):
        print(f"Almanac is already running at {url}")
        if open_browser:
            webbrowser.open(url)
        return 0
    if port_taken(config):
        print(
            f"Another program is using port {config.port}. Try: ALMANAC_PORT=8766 ./start.command"
        )
        return 1
    db.migrate(config)  # report database problems plainly before starting anything
    if open_browser:
        threading.Thread(target=open_when_ready, args=(config,), daemon=True).start()
    print(f"Almanac is running at {url}\nPress Control-C to stop it.")
    uvicorn.run(
        create_app(config),
        host=config.host,
        port=config.port,
        log_level="warning",
        access_log=False,
        timeout_graceful_shutdown=5,
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="almanac")
    commands = parser.add_subparsers(dest="command")
    run = commands.add_parser("serve", help="start the app")
    run.add_argument("--no-browser", action="store_true")
    commands.add_parser("backup", help="save a verified copy of the database")
    commands.add_parser("restore", help="replace the database with a backup").add_argument(
        "file", type=Path
    )
    args = parser.parse_args()
    config = load_config()
    try:
        if args.command == "backup":
            db.migrate(config)
            print(f"Saved {db.backup(config)}")
            return 0
        if args.command == "restore":
            if is_running(config):
                print("Stop Almanac first, then restore.")
                return 1
            safety = db.restore(config, args.file)
            print("Restored." + (f" Your previous database is at {safety}" if safety else ""))
            return 0
        return serve(config, open_browser=not getattr(args, "no_browser", False))
    except db.DatabaseError as error:
        print(f"Problem: {error}")
        return 1
    except sqlite3.DatabaseError:
        print(f"The database at {config.db_path} is damaged or locked. Nothing was changed.")
        for path in db.list_backups(config)[:3]:
            print(f"  Backup: {path}")
        print("To recover: ./start.command restore BACKUP_FILE")
        return 1


if __name__ == "__main__":
    sys.exit(main())
