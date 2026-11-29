"""Selbst-Update des HA PC Agent über GitHub Releases.

Jedes Release heißt „pcagent-v<Version>“ (Workflow pc-agent-release.yml, sobald version.py auf main
geändert wird). Updater dürfen nie „releases/latest“ benutzen – im Repository liegen auch Releases
anderer Programme.

- Windows-.exe: lädt die neue .exe und tauscht sich aus (ein kleines Batch wartet, bis der laufende
  Prozess beendet ist, kopiert die neue Datei über die alte und startet sie neu).
- Aus dem Quelltext (Raspberry Pi/Linux über install_pi.sh, Steam Deck über install_linux.sh, Windows
  über install.ps1): lädt das Quelltext-Archiv zum Release-Tag, ersetzt die Dateien im Programmordner,
  installiert bei geänderter requirements.txt die Pakete nach und startet sich neu. Ausgenommen ist ein
  Entwicklungsordner (Programmordner liegt in einem Git-Checkout, der nicht von install_pi.sh stammt).
"""
from __future__ import annotations

import json
import logging
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path, PurePosixPath

import osbackend as osb

log = logging.getLogger("pc-agent")

REPO = "Devilwitha/HAaddons"
TAG_PREFIX = "pcagent-v"
ASSET_NAME = "HA PC Agent.exe"
_UA = {"User-Agent": "HA-PC-Agent-Updater", "Accept": "application/vnd.github+json"}
APP_DIR = Path(__file__).resolve().parent
SOURCE_MARKER = ".auto-update"            # von den Installern angelegt: Quelltext-Updates erlaubt
REQUIRED_FILES = {"agent.py", "osbackend.py", "updater.py", "version.py", "apptracker.py", "single_instance.py",
                  "gpu.py", "deps.py", "requirements.txt"}
MAX_ARCHIVE = 200 * 1024 * 1024


def parse_version(s: str) -> tuple[int, ...]:
    nums = re.findall(r"\d+", s or "")
    return tuple(int(n) for n in nums[:4]) or (0,)


def _is_newer(remote: tuple[int, ...], local: tuple[int, ...]) -> bool:
    return remote > local


def _get_json(url: str, timeout: float = 10):
    req = urllib.request.Request(url, headers=_UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def _asset_matches(name: str) -> bool:
    # GitHub ersetzt Leerzeichen in Dateinamen beim Hochladen durch Punkte („HA.PC.Agent.exe“)
    norm = lambda s: re.sub(r"[ ._-]+", ".", s.lower())     # noqa: E731
    return norm(name) == norm(ASSET_NAME)


def latest_release() -> "tuple[tuple[int, ...], str, str | None] | None":
    """Neuestes passendes Release: (Version, Tag, Download-URL der .exe oder None) oder None."""
    try:
        data = _get_json(f"https://api.github.com/repos/{REPO}/releases?per_page=50")
    except Exception:
        log.debug("Update-Prüfung: GitHub nicht erreichbar", exc_info=True)
        return None
    best = None
    for rel in data if isinstance(data, list) else []:
        tag = rel.get("tag_name", "")
        if not tag.startswith(TAG_PREFIX) or rel.get("draft") or rel.get("prerelease"):
            continue
        ver = parse_version(tag[len(TAG_PREFIX):])
        asset = next((a for a in rel.get("assets", []) if _asset_matches(a.get("name", ""))), None)
        if best is None or ver > best[0]:
            best = (ver, tag, asset["browser_download_url"] if asset else None)
    return best


def _download(url: str, suffix: str, limit: int = MAX_ARCHIVE) -> Path:
    fd, tmp = tempfile.mkstemp(suffix=suffix, prefix="ha-pc-agent-upd-")
    os.close(fd)
    req = urllib.request.Request(url, headers={"User-Agent": "HA-PC-Agent-Updater"})
    size = 0
    with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as f:
        while True:
            chunk = r.read(262144)
            if not chunk:
                break
            size += len(chunk)
            if size > limit:
                raise ValueError("Download zu groß")
            f.write(chunk)
    return Path(tmp)


def download(url: str) -> Path:
    return _download(url, ".exe")


# --------------------------------------------------------------------------- Windows-.exe
def exe_dir_writable() -> bool:
    """Darf die .exe ersetzt werden? (z. B. nicht unter „C:\\Programme“ ohne Administratorrechte)"""
    try:
        fd, probe = tempfile.mkstemp(prefix=".ha-pc-agent-probe-", dir=os.path.dirname(os.path.abspath(sys.executable)))
        os.close(fd)
        os.remove(probe)
        return True
    except OSError:
        return False


def _spawn_swapper(new_exe: Path, tag: str = ""):
    """Batch startet, wartet auf Prozess-Ende, ersetzt die .exe, startet sie neu und prüft nach 15 s, ob sie läuft
    (sonst zweiter Startversuch). Jeder Schritt landet in update.log im Datenordner."""
    cur = os.path.abspath(sys.executable)
    proc_name = os.path.splitext(os.path.basename(cur))[0].replace("'", "''")
    ulog = osb.data_dir() / "update.log"
    try:
        if ulog.exists() and ulog.stat().st_size > 64_000:
            ulog.write_text("", encoding="utf-8")
    except OSError:
        pass
    pids = [os.getpid()]
    # onefile: der Starter-Prozess (Elternprozess, gleiche .exe) hält die Datei offen und räumt _MEI… erst danach auf
    try:
        import psutil
        parent = psutil.Process().parent()
        if parent and os.path.normcase(parent.exe()) == os.path.normcase(cur):
            pids.append(parent.pid)
    except Exception:
        pass
    bat = Path(tempfile.gettempdir()) / "ha-pc-agent-update.bat"
    clear = "".join(f"set {k}=\r\n" for k in osb._PYI_VARS)
    log_line = f'>>"{ulog}" echo %date% %time%'
    # Keine Klammer-Blöcke: Pfade wie „Program Files (x86)“ würden sie zerbrechen
    # write_bytes: write_text würde unter Windows aus jedem \r\n ein \r\r\n machen
    bat.write_bytes((
        "@echo off\r\n"
        "chcp 65001 >nul\r\n"
        "set PYINSTALLER_RESET_ENVIRONMENT=1\r\n" + clear +
        f"{log_line} Update {tag}: warte auf Ende von PID {' '.join(map(str, pids))}\r\n"
        f'powershell -NoProfile -NonInteractive -Command "Wait-Process -Id {",".join(map(str, pids))} -Timeout 60 '
        '-ErrorAction SilentlyContinue"\r\n'
        "set n=0\r\n"
        ":copy\r\n"
        f'copy /Y "{new_exe}" "{cur}" >nul 2>&1\r\n'
        "if not errorlevel 1 goto copied\r\n"
        "set /a n+=1\r\n"
        "if %n% geq 20 goto copyfail\r\n"
        "ping 127.0.0.1 -n 2 >nul\r\n"
        "goto copy\r\n"
        ":copyfail\r\n"
        f"{log_line} Kopieren fehlgeschlagen - starte die bisherige Version\r\n"
        "goto start\r\n"
        ":copied\r\n"
        f"{log_line} neue Version kopiert\r\n"
        ":start\r\n"
        f'start "" "{cur}" --wait-lock\r\n'
        f"{log_line} gestartet\r\n"
        "ping 127.0.0.1 -n 16 >nul\r\n"
        f"powershell -NoProfile -NonInteractive -Command \"if (Get-Process -Name '{proc_name}' -ErrorAction SilentlyContinue) "
        "{ exit 0 } else { exit 1 }\"\r\n"
        "if not errorlevel 1 goto running\r\n"
        f"{log_line} laeuft nicht - zweiter Startversuch\r\n"
        f'start "" "{cur}" --wait-lock\r\n'
        "goto done\r\n"
        ":running\r\n"
        f"{log_line} laeuft\r\n"
        ":done\r\n"
        f'del "{new_exe}" >nul 2>&1\r\n'
        '(goto) 2>nul & del "%~f0"\r\n'
    ).encode("utf-8"))
    env = dict(os.environ)
    for k in osb._PYI_VARS:
        env.pop(k, None)
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    DETACHED = 0x00000008
    subprocess.Popen(["cmd", "/c", str(bat)], env=env,
                     creationflags=osb.CREATE_NO_WINDOW | DETACHED,
                     close_fds=True)


# --------------------------------------------------------------------------- Quelltext
def _in_git_checkout(d: Path) -> bool:
    return any((p / ".git").exists() for p in (d, *d.parents))


def can_update_source() -> bool:
    """Quelltext-Installation, die sich selbst ersetzen darf (kein Entwicklungsordner)."""
    if osb.is_frozen():
        return False
    if (APP_DIR / SOURCE_MARKER).exists():
        return True
    if not _in_git_checkout(APP_DIR):
        return True                                   # kopierter Ordner (install_linux.sh / install.ps1)
    default = Path.home() / ".local/share/ha-pc-agent" / "pc_agent"   # install_pi.sh (ältere Versionen ohne Marker)
    try:
        return APP_DIR == default.resolve()
    except OSError:
        return False


def _source_files(archive: Path, version: str) -> "dict[str, tuple[bytes, int]]":
    """Dateien unter pc_agent/ aus dem Archiv: {relativer Pfad: (Inhalt, Modus)} – geprüft."""
    files: dict[str, tuple[bytes, int]] = {}
    with tarfile.open(archive, "r:gz") as tar:
        for m in tar:
            parts = PurePosixPath(m.name).parts
            if len(parts) < 3 or parts[1] != "pc_agent" or not m.isfile():
                continue
            rel = parts[2:]
            if any(x in ("..", "") or x.startswith("/") for x in rel) or rel[0] in ("venv", "dist", "build"):
                continue
            f = tar.extractfile(m)
            if f is None:
                continue
            files["/".join(rel)] = (f.read(), m.mode)
    missing = REQUIRED_FILES - set(files)
    if missing:
        raise ValueError(f"Archiv unvollständig ({', '.join(sorted(missing))} fehlt)")
    ver_txt = files["version.py"][0].decode("utf-8", "replace")
    m = re.search(r'__version__\s*=\s*"([^"]+)"', ver_txt)
    if not m or m.group(1) != version:
        raise ValueError(f"Archiv hat Version {m.group(1) if m else '?'} statt {version}")
    for name, (data, _mode) in files.items():
        if name.endswith(".py"):
            compile(data, name, "exec")               # kaputte Datei nicht einspielen
    return files


def apply_source_update(tag: str) -> bool:
    version = tag[len(TAG_PREFIX):]
    url = f"https://codeload.github.com/{REPO}/tar.gz/refs/tags/{tag}"
    archive = _download(url, ".tar.gz")
    try:
        files = _source_files(archive, version)
    finally:
        try:
            archive.unlink()
        except OSError:
            pass
    req_path = APP_DIR / "requirements.txt"
    old_req = req_path.read_bytes() if req_path.exists() else b""
    for rel, (data, mode) in files.items():
        target = APP_DIR / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists() and target.read_bytes() == data:
            continue
        tmp = target.with_name(target.name + ".upd")
        tmp.write_bytes(data)
        if not osb.IS_WINDOWS:
            os.chmod(tmp, (mode & 0o777) or 0o644)
        os.replace(tmp, target)
    log.info("Quelltext auf %s aktualisiert (%d Dateien geprüft).", version, len(files))
    if files["requirements.txt"][0] != old_req:
        log.info("requirements.txt geändert – installiere Pakete …")
        r = subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "-r", str(req_path)],
                           capture_output=True, text=True, timeout=900, creationflags=osb._flags())
        if r.returncode != 0:
            log.warning("pip install fehlgeschlagen: %s", (r.stderr or r.stdout)[-800:])
    return True


def restart_self():
    """Programm mit denselben Argumenten neu starten (nach einem Quelltext-Update)."""
    # --wait-lock: die neue Instanz wartet, bis diese ihre Einzelinstanz-Sperre freigegeben hat
    args = [sys.executable, *[a for a in sys.argv if a != "--wait-lock"], "--wait-lock"]
    if osb.IS_WINDOWS:
        subprocess.Popen(args, creationflags=0x00000008 | osb.CREATE_NO_WINDOW, close_fds=True)
        os._exit(0)
    os.execv(sys.executable, args)


# --------------------------------------------------------------------------- Einstieg
def maybe_update(current: str, apply: bool = True,
                 on_apply=None) -> "str | None":
    """Prüft auf ein neueres Release.

    Rückgabe:
      None        – kein Update / nicht erreichbar
      "<tag>"     – Update verfügbar, aber hier nicht selbst anwendbar oder apply=False
      "applying"  – .exe geladen, Austausch wurde angestoßen (Aufrufer beenden)
      "restart"   – Quelltext ersetzt (Aufrufer startet mit restart_self() neu)
    """
    info = latest_release()
    if not info:
        return None
    ver, tag, url = info
    if not _is_newer(ver, parse_version(current)):
        return None
    log.info("Update verfügbar: %s (aktuell %s)", tag, current)
    if not apply:
        return tag
    if osb.is_frozen() and osb.IS_WINDOWS:
        if not url:
            return tag                                # .exe wird evtl. noch gebaut
        if not exe_dir_writable():
            log.warning("Update %s: kein Schreibrecht im Ordner der .exe (%s) – bitte die .exe in einen eigenen "
                        "Ordner legen, z. B. unter Dokumente, oder das Update von Hand installieren.",
                        tag, os.path.dirname(sys.executable))
            return tag
        try:
            path = download(url)
        except Exception:
            log.exception("Update-Download fehlgeschlagen")
            return tag
        log.info("Update geladen – wird beim Neustart angewendet.")
        if on_apply:
            try:
                on_apply()
            except Exception:
                pass
        _spawn_swapper(path, tag)
        return "applying"
    if not can_update_source():
        return tag
    try:
        apply_source_update(tag)
    except Exception:
        log.exception("Quelltext-Update fehlgeschlagen")
        return tag
    if on_apply:
        try:
            on_apply()
        except Exception:
            pass
    return "restart"
