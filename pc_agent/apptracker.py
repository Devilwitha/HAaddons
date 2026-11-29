"""Programm- und Spielzeit-Erfassung des HA PC Agent.

Alle TICK Sekunden: Welches Programm ist im Vordergrund, läuft ein Spiel, ist der Benutzer aktiv
(Maus/Tastatur) und ist der Bildschirm gesperrt? Daraus entstehen Tageswerte (Bildschirmzeit,
Spielzeit, Zeit pro Programm), gespeichert in usage.json im Datenordner, mit Verlauf der letzten Tage.

Gezählt wird:
  - Programm im Vordergrund: solange nicht gesperrt und der Benutzer aktiv ist (Leerlauf unter
    idle_minutes) – bei Spielen auch ohne Maus/Tastatur (Gamepad zählt unter Windows nicht als Eingabe).
  - Spiel: solange es läuft, nicht gesperrt ist und es im Vordergrund ist oder der Benutzer aktiv ist.

Ein Spiel erkennt der Agent an Steam („RunningAppID“) oder am Installationsordner der bekannten
Spiele-Launcher (steamapps/common, Epic Games, GOG, Ubisoft, Xbox, EA …). Programme, die über Steam
laufen, aber keine Spiele sind (Wallpaper Engine …), stehen in NOT_GAMES; eigene Ausnahmen kommen aus
der Einstellung „Keine Spiele“ (app_tracking.ignore_games).
"""
from __future__ import annotations

import datetime as dt
import json
import logging
import os
import re
import threading
import time
from pathlib import Path

import psutil

import osbackend as osb

log = logging.getLogger("pc-agent")

TICK = 5                      # Sekunden zwischen zwei Messungen
SAVE_EVERY = 60               # usage.json höchstens so oft schreiben
HISTORY_DAYS = 31
TOP_APPS = 10

# Ordner, unter denen Spiele installiert sind (klein, mit / als Trenner)
GAME_DIRS = ("/steamapps/common/", "/epic games/", "/gog galaxy/games/", "/gog games/",
             "/ubisoft game launcher/games/", "/xboxgames/", "/ea games/", "/origin games/",
             "/battle.net/games/", "/heroic/", "/games/lutris/")
# Hilfsprogramme in Spieleordnern, die selbst kein Spiel sind
NOT_GAME_WORDS = ("launcher", "crash", "anticheat", "redist", "setup", "unins", "helper",
                  "service", "updater", "report", "vc_redist", "dxsetup", "steamerrorreporter")
# Programme aus Spieleordnern bzw. von Steam, die keine Spiele sind (Name oder Ordner, Vergleich ohne
# Groß-/Kleinschreibung, Leer- und Sonderzeichen: „wallpaper_engine“ = „Wallpaper Engine“)
NOT_GAMES = ("Wallpaper Engine", "Lossless Scaling", "Soundpad", "OBS Studio", "SteamVR",
             "Steamworks Common Redistributables", "Steam Linux Runtime")
NOT_GAME_STEAM_IDS = {431960, 993090, 629520, 1905180, 250820, 228980}
IGNORE_FOREGROUND = {"lockapp.exe", "logonui.exe", "searchhost.exe", "shellexperiencehost.exe",
                     "startmenuexperiencehost.exe", "textinputhost.exe"}


def _today() -> str:
    return dt.date.today().isoformat()


def _iso(ts: float) -> str:
    return dt.datetime.fromtimestamp(ts).astimezone().isoformat(timespec="seconds")


def _minutes(sec: float) -> int:
    return int(round(sec / 60.0))


def _norm(path: str) -> str:
    return path.replace("\\", "/").lower()


def _key(text: str) -> str:
    return re.sub(r"[^0-9a-z]", "", str(text).lower())


def _game_folder(path: str) -> "tuple[str, str] | None":
    """(Marker, Ordnername direkt unter dem Spieleordner) oder None."""
    low = _norm(path)
    for marker in GAME_DIRS:
        i = low.find(marker)
        if i >= 0:
            rest = path.replace("\\", "/")[i + len(marker):]
            folder = rest.split("/", 1)[0]
            if folder:
                return marker, folder
    return None


class AppTracker:
    def __init__(self, data_dir: Path, idle_minutes: float = 10, on_change=None, ignore_games=()):
        self.path = data_dir / "usage.json"
        self.idle_limit = max(1.0, float(idle_minutes)) * 60
        self.on_change = on_change                 # Aufruf bei Wechsel von Programm/Spiel/Aktivität
        self.ignore = {k for k in map(_key, tuple(NOT_GAMES) + tuple(ignore_games or ())) if k}
        self.lock = threading.Lock()
        self._save_lock = threading.Lock()
        self.data = self._load()
        self._drop_ignored()
        self.snapshot: dict = {}
        self._steam: dict = {"t": 0.0, "by_id": {}, "by_dir": {}}
        self._game_seen: dict[str, float] = {}     # Spielname -> Startzeit (falls kein Prozess bekannt)
        self._fg_key = None
        self._fg_since = time.time()
        self._last_tick = None
        self._last_save = 0.0
        self.idle_ok = osb.idle_supported()
        self.lock_ok = osb.lock_supported()
        self.windows_ok = osb.window_list_supported()

    # ------------------------------------------------------------------ Speicher
    def _empty_day(self, day: str) -> dict:
        return {"date": day, "screen": 0.0, "games_total": 0.0, "apps": {}, "games": {}}

    def _load(self) -> dict:
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(d, dict) and isinstance(d.get("today"), dict):
                d.setdefault("history", [])
                return d
        except FileNotFoundError:
            pass
        except Exception:
            log.warning("usage.json unlesbar – beginne neu")
        return {"today": self._empty_day(_today()), "history": []}

    def _drop_ignored(self):
        """Bereits gezählte Zeit von Programmen entfernen, die inzwischen nicht mehr als Spiel gelten."""
        for day in [self.data["today"]] + list(self.data.get("history") or []):
            games = day.get("games") or {}
            for name in [n for n in games if self._ignored(n)]:
                day["games_total"] = max(0, day.get("games_total", 0) - games.pop(name))
                log.info("%s zählt nicht als Spiel – aus Spielzeit %s entfernt", name, day.get("date"))

    def _ignored(self, *names) -> bool:
        return any(_key(n) in self.ignore for n in names if n)

    def save(self):
        with self.lock:
            text = json.dumps(self.data, ensure_ascii=False, indent=1)
        # Nur ein Thread schreibt (Tracker-Thread und Beenden speichern sonst gleichzeitig über dieselbe
        # Zwischendatei → WinError 32). Kurz gesperrte Dateien (Virenscanner, Indexdienst) erneut versuchen.
        with self._save_lock:
            tmp = self.path.with_suffix(".tmp")
            for attempt in range(5):
                try:
                    tmp.write_text(text, encoding="utf-8")
                    os.replace(tmp, self.path)
                    break
                except PermissionError:
                    if attempt == 4:
                        log.warning("usage.json gesperrt – wird beim nächsten Mal gespeichert")
                    else:
                        time.sleep(0.2)
                except OSError:
                    log.exception("usage.json schreiben")
                    break
        self._last_save = time.monotonic()

    def _roll_day(self):
        day = _today()
        t = self.data["today"]
        if t.get("date") == day:
            return
        top = sorted(t["apps"].values(), key=lambda a: -a["sec"])[:TOP_APPS]
        self.data["history"].append({
            "date": t.get("date"), "screen": round(t["screen"]), "games_total": round(t["games_total"]),
            "top": [[a["name"], round(a["sec"])] for a in top],
            "games": {k: round(v) for k, v in t["games"].items()},
        })
        self.data["history"] = self.data["history"][-HISTORY_DAYS:]
        self.data["today"] = self._empty_day(day)

    # ------------------------------------------------------------------ Spiele
    def _steam_maps(self):
        if time.monotonic() - self._steam["t"] > 600:
            try:
                games = osb.steam_games()
            except Exception:
                games = []
            self._steam = {"t": time.monotonic(),
                           "by_id": {int(g["appid"]): g["name"] for g in games},
                           "by_dir": {g["installdir"].lower(): (g["name"], int(g["appid"]))
                                      for g in games if g.get("installdir")}}
        return self._steam

    def _game_from_process(self, exe: str, name: str, cmdline: str = "") -> "tuple[str, int] | None":
        """(Spielname, Steam-AppID oder 0), wenn der Prozess aus einem Spieleordner kommt."""
        low = name.lower()
        if any(w in low for w in NOT_GAME_WORDS):
            return None
        hit = _game_folder(exe) or (_game_folder(cmdline) if cmdline else None)
        if not hit:
            return None
        marker, folder = hit
        if self._ignored(folder):
            return None
        if marker == "/steamapps/common/":
            by_dir = self._steam_maps()["by_dir"]
            if folder.lower() in by_dir:
                gname, appid = by_dir[folder.lower()]
                if appid in NOT_GAME_STEAM_IDS or self._ignored(gname):
                    return None
                return gname, appid
            if folder.lower().startswith(("proton", "steam linux runtime", "steamworks")):
                return None
        return folder, 0

    def _find_game(self) -> "dict | None":
        steam_id = osb.steam_running_appid()
        steam_name = self._steam_maps()["by_id"].get(steam_id) if steam_id else None
        if steam_id in NOT_GAME_STEAM_IDS or self._ignored(steam_name):
            # z. B. Wallpaper Engine über Steam gestartet: kein Spiel, und echte Spiele nicht ausfiltern
            steam_id, steam_name = 0, None
        found = None
        attrs = ["pid", "name", "exe", "create_time"] + ([] if osb.IS_WINDOWS else ["cmdline"])
        for p in psutil.process_iter(attrs):
            info = p.info
            exe = info.get("exe") or ""
            cmd = " ".join(info.get("cmdline") or []) if not osb.IS_WINDOWS else ""
            if not exe and not cmd:
                continue
            g = self._game_from_process(exe, info.get("name") or "", cmd)
            if not g:
                continue
            gname, appid = g
            if steam_name and gname != steam_name and appid != steam_id:
                continue
            if found is None or (info.get("create_time") or 0) < found["started"]:
                found = {"name": gname, "appid": appid or steam_id, "pid": info["pid"],
                         "started": info.get("create_time") or time.time()}
        if found is None and steam_name:
            started = self._game_seen.setdefault(steam_name, time.time())
            found = {"name": steam_name, "appid": steam_id, "pid": None, "started": started}
        if found:
            self._game_seen.setdefault(found["name"], found["started"])
        else:
            self._game_seen.clear()
        return found

    # ------------------------------------------------------------------ Messung
    def _foreground(self) -> "dict | None":
        pid = osb.foreground_pid()
        if not pid or pid == os.getpid():
            return None
        try:
            p = psutil.Process(pid)
            name = p.name()
            if name.lower() in IGNORE_FOREGROUND:
                return None
            try:
                exe = p.exe()
            except (psutil.AccessDenied, OSError):
                exe = ""
            return {"pid": pid, "key": name.lower(), "exe": exe, "proc": name,
                    "name": osb.program_name(exe, name), "started": p.create_time()}
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            return None

    def tick(self):
        now = time.time()
        delta = 0.0 if self._last_tick is None else min(now - self._last_tick, TICK * 3)
        self._last_tick = now

        locked = osb.screen_locked() if self.lock_ok else None
        idle = osb.idle_seconds() if self.idle_ok else None
        fg = None if locked else self._foreground()
        game = self._find_game()
        if game and fg and (game["pid"] == fg["pid"] or self._game_from_process(fg["exe"], fg["proc"])):
            game["foreground"] = True
            fg["name"] = game["name"]
        active = (idle is None or idle < self.idle_limit) and not locked
        if fg and fg.get("key") != self._fg_key:
            self._fg_key, self._fg_since = fg["key"], now
        elif not fg and self._fg_key is not None:
            self._fg_key, self._fg_since = None, now

        with self.lock:
            self._roll_day()
            t = self.data["today"]
            counts_fg = fg and not locked and (active or (game and game.get("foreground")))
            if counts_fg:
                a = t["apps"].setdefault(fg["key"], {"name": fg["name"], "sec": 0.0})
                a["name"] = fg["name"]
                a["sec"] += delta
                t["screen"] += delta
            if game and not locked and (active or game.get("foreground")):
                t["games"][game["name"]] = t["games"].get(game["name"], 0.0) + delta
                t["games_total"] += delta
            snap = self._build_snapshot(now, fg, game, idle, locked, active)
        changed = (self.snapshot.get("active_app") != snap["active_app"]
                   or self.snapshot.get("game") != snap["game"]
                   or self.snapshot.get("user_active") != snap["user_active"]
                   or self.snapshot.get("locked") != snap["locked"])
        self.snapshot = snap
        if time.monotonic() - self._last_save > SAVE_EVERY:
            self.save()
        if changed and self.on_change:
            self.on_change()

    def _build_snapshot(self, now, fg, game, idle, locked, active) -> dict:
        t = self.data["today"]
        hist = self.data["history"]
        yesterday = hist[-1] if hist and hist[-1].get("date") == (dt.date.today() - dt.timedelta(days=1)).isoformat() else None
        top = sorted(t["apps"].values(), key=lambda a: -a["sec"])[:TOP_APPS]
        s: dict = {
            "active_app": fg["name"] if fg else "—",
            "active_app_attr": {},
            "active_app_runtime": _minutes(now - fg["started"]) if fg else 0,
            "game": game["name"] if game else "—",
            "game_attr": {},
            "game_runtime": _minutes(now - game["started"]) if game else 0,
            "gaming": "ON" if game else "OFF",
            "game_today": _minutes(t["games_total"]),
            "game_today_attr": {"spiele_min": {k: _minutes(v) for k, v in
                                               sorted(t["games"].items(), key=lambda kv: -kv[1])},
                                "gestern_min": _minutes(yesterday["games_total"]) if yesterday else None},
            "screen_today": _minutes(t["screen"]),
            "screen_today_attr": {"gestern_min": _minutes(yesterday["screen"]) if yesterday else None,
                                  "verlauf_min": {h["date"]: _minutes(h["screen"]) for h in hist[-7:]}},
            "top_app": top[0]["name"] if top and top[0]["sec"] >= 60 else "—",
            "top_app_attr": {"programme": [{"name": a["name"], "minuten": _minutes(a["sec"])}
                                           for a in top if a["sec"] >= 60]},
            "user_active": "ON" if active else "OFF",
            "locked": "ON" if locked else "OFF",
            "idle": _minutes(idle) if idle is not None else None,
        }
        if fg:
            s["active_app_attr"] = {
                "programm": fg["proc"], "pfad": fg["exe"], "pid": fg["pid"],
                "gestartet": _iso(fg["started"]), "laufzeit_min": s["active_app_runtime"],
                "im_vordergrund_seit": _iso(self._fg_since), "im_vordergrund_min": _minutes(now - self._fg_since),
                "heute_min": _minutes(t["apps"].get(fg["key"], {}).get("sec", 0.0)),
            }
        if game:
            s["game_attr"] = {"gestartet": _iso(game["started"]), "laufzeit_min": s["game_runtime"],
                              "heute_min": _minutes(t["games"].get(game["name"], 0.0)),
                              "steam_appid": game["appid"] or None,
                              "im_vordergrund": bool(game.get("foreground"))}
        if self.windows_ok:
            s.update(self._running_apps(now))
        return s

    def _running_apps(self, now) -> dict:
        apps: dict[str, dict] = {}
        for pid, title in osb.window_pids().items():
            if pid == os.getpid():
                continue
            try:
                p = psutil.Process(pid)
                name = p.name()
                if name.lower() in IGNORE_FOREGROUND or name.lower() == "applicationframehost.exe":
                    continue
                try:
                    exe = p.exe()
                except (psutil.AccessDenied, OSError):
                    exe = ""
                started = p.create_time()
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
            key = name.lower()
            if key not in apps or started < apps[key]["started"]:
                apps[key] = {"name": osb.program_name(exe, name), "started": started, "fenster": title}
        lst = sorted(apps.values(), key=lambda a: a["started"])
        return {"running_apps": len(lst),
                "running_apps_attr": {"programme": [{"name": a["name"], "laufzeit_min": _minutes(now - a["started"]),
                                                     "gestartet": _iso(a["started"]), "fenster": a["fenster"]}
                                                    for a in lst]}}

    def run(self, stop: threading.Event):
        while not stop.is_set():
            try:
                self.tick()
            except Exception:
                log.exception("Programm-Erfassung")
            stop.wait(TICK)
        self.save()
