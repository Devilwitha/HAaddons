"""Nur eine laufende Instanz des HA PC Agent.

Zwei Instanzen würden sich mit derselben MQTT-Client-ID gegenseitig vom Broker werfen und HA mit doppelten
Meldungen verwirren. Die erste Instanz hält eine Sperre (Windows: benannter Mutex, Linux: flock auf
agent.lock im Datenordner) und lauscht auf 127.0.0.1 (Port in instance.port). Eine zweite Instanz schickt
dort „show“ – die erste holt ihr Fenster nach vorn – und beendet sich.
"""
from __future__ import annotations

import logging
import os
import socket
import threading
import time

import osbackend as osb

log = logging.getLogger("pc-agent")

MUTEX_NAME = "Global\\HA-PC-Agent-Einzelinstanz"
_handle = None          # Mutex-Handle bzw. Datei der Sperre – muss bis zum Ende offen bleiben
_server: socket.socket | None = None


def _port_file():
    return osb.data_dir() / "instance.port"


def _try_lock() -> bool:
    global _handle
    if osb.IS_WINDOWS:
        import ctypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateMutexW.restype = ctypes.c_void_p
        h = k32.CreateMutexW(None, False, MUTEX_NAME)
        err = ctypes.get_last_error()
        if not h:
            log.warning("Mutex nicht anlegbar (%s) – Einzelinstanz nicht geprüft", err)
            return True
        if err == 183:                                   # ERROR_ALREADY_EXISTS
            k32.CloseHandle(ctypes.c_void_p(h))
            return False
        _handle = h
        return True
    import fcntl
    f = open(osb.data_dir() / "agent.lock", "a+")
    try:
        fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        f.close()
        return False
    f.seek(0)
    f.truncate()
    f.write(str(os.getpid()))
    f.flush()
    _handle = f
    return True


def acquire(wait: float = 0.0) -> bool:
    """Sperre holen; mit wait > 0 so lange erneut versuchen (z. B. nach einem Update-Neustart)."""
    end = time.monotonic() + wait
    while True:
        if _try_lock():
            return True
        if time.monotonic() >= end:
            return False
        time.sleep(0.5)


def notify_running() -> bool:
    """Der laufenden Instanz sagen, dass sie ihr Fenster zeigen soll. True, wenn sie erreichbar war."""
    try:
        port = int(_port_file().read_text().strip())
        with socket.create_connection(("127.0.0.1", port), timeout=2) as s:
            s.sendall(b"show\n")
            return s.recv(16).startswith(b"ok")
    except (OSError, ValueError):
        return False


def serve(on_show):
    """Auf „show“ von späteren Starts warten (nur mit Fenster sinnvoll)."""
    global _server
    try:
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.bind(("127.0.0.1", 0))
        srv.listen(2)
        _port_file().write_text(str(srv.getsockname()[1]))
    except OSError:
        log.exception("Einzelinstanz-Kanal nicht verfügbar")
        return
    _server = srv

    def loop():
        while True:
            try:
                conn, _addr = srv.accept()
            except OSError:
                return
            with conn:
                try:
                    conn.settimeout(2)
                    if conn.recv(16).startswith(b"show"):
                        conn.sendall(b"ok\n")
                        on_show()
                except OSError:
                    pass
    threading.Thread(target=loop, daemon=True, name="einzelinstanz").start()
