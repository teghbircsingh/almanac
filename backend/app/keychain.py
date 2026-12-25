"""Keys live in the macOS Keychain, never in the database, logs or project files."""

import re
import subprocess

TOOL = "/usr/bin/security"
SERVICE = "Almanac"
NOT_FOUND = 44


class KeychainError(RuntimeError):
    """The message is safe to show: it never contains the key."""


def _run(arguments: list[str], stdin: str | None = None) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            [TOOL, *arguments], input=stdin, capture_output=True, text=True, timeout=30
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise KeychainError("The macOS Keychain did not answer.") from error


def _check(name: str, value: str = "x") -> None:
    # Strict on purpose: these are placed in a command read by the `security` tool.
    if not re.fullmatch(r"[a-z-]{1,40}", name) or not re.fullmatch(r"[A-Za-z0-9]{1,200}", value):
        raise KeychainError("That does not look like a key. Copy it again, without spaces.")


def save(name: str, value: str) -> None:
    _check(name, value)
    # Sent through standard input so the key never appears in the list of running programs.
    _run(["-i"], f"add-generic-password -U -s {SERVICE} -a {name} -w {value}\n")
    if read(name) != value:
        raise KeychainError("The macOS Keychain did not save the key.")


def read(name: str) -> str | None:
    _check(name)
    result = _run(["find-generic-password", "-s", SERVICE, "-a", name, "-w"])
    if result.returncode == NOT_FOUND:
        return None
    if result.returncode != 0:
        raise KeychainError("macOS did not allow Almanac to read its key from the Keychain.")
    return result.stdout.rstrip("\n")


def delete(name: str) -> None:
    _check(name)
    result = _run(["delete-generic-password", "-s", SERVICE, "-a", name])
    if result.returncode not in (0, NOT_FOUND):
        raise KeychainError("macOS did not allow Almanac to remove its key.")
