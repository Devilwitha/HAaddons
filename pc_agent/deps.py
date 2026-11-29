"""Fehlende Python-Pakete beim Start selbst nachinstallieren (nur Quelltext-Installation).

Läuft vor allen anderen Imports von agent.py. Die .exe bringt alles mit und wird übersprungen.
Fehlt ein Paket aus requirements.txt (z. B. nach einem Update mit neuer Abhängigkeit oder bei
einer kaputten venv), wird `pip install -r requirements.txt` ausgeführt; fehlt pip, vorher ensurepip.
Meldungen landen in NOTES und werden von main() ins agent.log geschrieben.
"""
from __future__ import annotations

import importlib.metadata
import platform
import re
import subprocess
import sys
from pathlib import Path

NOTES: list[str] = []
REQUIREMENTS = Path(__file__).with_name("requirements.txt")


def _wanted(line: str) -> "str | None":
    """Paketname der Zeile, falls sie auf diesem System gilt."""
    line = line.split("#", 1)[0].strip()
    if not line:
        return None
    spec, _, marker = line.partition(";")
    m = re.search(r"platform_system\s*==\s*['\"]([^'\"]+)['\"]", marker)
    if m and m.group(1) != platform.system():
        return None
    name = re.match(r"[A-Za-z0-9_.\-]+", spec.strip())
    return name.group(0) if name else None


def missing() -> list[str]:
    try:
        lines = REQUIREMENTS.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    out = []
    for line in lines:
        name = _wanted(line)
        if not name:
            continue
        try:
            importlib.metadata.distribution(name)
        except importlib.metadata.PackageNotFoundError:
            out.append(name)
    return out


def _run(args: list[str]) -> subprocess.CompletedProcess:
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return subprocess.run([sys.executable, *args], capture_output=True, text=True, timeout=900,
                          creationflags=flags)


def ensure():
    if getattr(sys, "frozen", False):
        return
    need = missing()
    if not need:
        return
    NOTES.append("Fehlende Pakete: " + ", ".join(need) + " – werden installiert")
    print("HA PC Agent: installiere fehlende Pakete:", ", ".join(need), file=sys.stderr)
    try:
        r = _run(["-m", "pip", "install", "--quiet", "-r", str(REQUIREMENTS)])
        if r.returncode != 0 and "No module named pip" in (r.stderr or ""):
            _run(["-m", "ensurepip", "--upgrade"])
            r = _run(["-m", "pip", "install", "--quiet", "-r", str(REQUIREMENTS)])
    except (OSError, subprocess.SubprocessError) as e:
        NOTES.append(f"Pakete konnten nicht installiert werden: {e}")
        return
    if r.returncode == 0:
        importlib.invalidate_caches()
        NOTES.append("Pakete installiert")
    else:
        NOTES.append("pip install fehlgeschlagen: " + (r.stderr or r.stdout or "")[-800:])
