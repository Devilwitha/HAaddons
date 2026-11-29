"""Grafikkarten-Werte für den HA PC Agent.

NVIDIA über NVML: Die Bibliothek (Windows nvml.dll, Linux libnvidia-ml.so.1) gehört zum Grafiktreiber,
es muss nichts zusätzlich installiert werden. Angesprochen per ctypes, damit auch die .exe ohne
weitere Pakete auskommt. Ohne NVIDIA-Treiber gibt es einfach keine GPU-Sensoren.
"""
from __future__ import annotations

import ctypes
import logging
import os
import sys
import threading

log = logging.getLogger("pc-agent")

NVML_SUCCESS = 0
NVML_TEMPERATURE_GPU = 0
NVML_CLOCK_GRAPHICS = 0
NVML_CLOCK_MEM = 2
MAX_GPUS = 4

# Schlüssel, Name, Einheit, Symbol, device_class – Reihenfolge = Reihenfolge in HA
SENSORS = [
    ("gpu_load", "GPU-Auslastung", "%", "mdi:expansion-card", None),
    ("gpu_temp", "GPU-Temperatur", "°C", "mdi:thermometer", "temperature"),
    ("gpu_mem", "GPU-Speicher belegt", "%", "mdi:memory", None),
    ("gpu_mem_used", "GPU-Speicher genutzt", "GB", "mdi:memory", "data_size"),
    ("gpu_power", "GPU-Leistung", "W", "mdi:flash", "power"),
    ("gpu_fan", "GPU-Lüfter", "%", "mdi:fan", None),
    ("gpu_clock", "GPU-Takt", "MHz", "mdi:speedometer", "frequency"),
    ("gpu_mem_clock", "GPU-Speichertakt", "MHz", "mdi:speedometer", "frequency"),
]


class _Utilization(ctypes.Structure):
    _fields_ = [("gpu", ctypes.c_uint), ("memory", ctypes.c_uint)]


class _Memory(ctypes.Structure):
    _fields_ = [("total", ctypes.c_ulonglong), ("free", ctypes.c_ulonglong), ("used", ctypes.c_ulonglong)]


def _library_paths() -> list[str]:
    if sys.platform == "win32":
        # nur feste Pfade (kein bloßer DLL-Name, sonst könnte eine fremde nvml.dll aus dem Arbeitsordner laden)
        root = os.environ.get("SystemRoot", r"C:\Windows")
        pf = os.environ.get("ProgramFiles", r"C:\Program Files")
        return [os.path.join(root, "System32", "nvml.dll"),
                os.path.join(pf, "NVIDIA Corporation", "NVSMI", "nvml.dll")]
    return ["libnvidia-ml.so.1", "libnvidia-ml.so"]


def _suffix(index: int) -> tuple[str, str]:
    """(Schlüssel-Endung, Namens-Endung) – die erste Karte ohne, weitere mit Nummer."""
    return ("", "") if index == 0 else (f"_{index + 1}", f" {index + 1}")


class Nvidia:
    def __init__(self):
        self.lib = None
        self.handles: list[ctypes.c_void_p] = []
        self.names: list[str] = []
        self.driver = ""
        self.lock = threading.Lock()
        try:
            self._open()
        except Exception:
            log.exception("NVML")
            self.lib, self.handles, self.names = None, [], []

    def _open(self):
        for path in _library_paths():
            if os.path.isabs(path) and not os.path.isfile(path):
                continue
            try:
                lib = ctypes.CDLL(path)
                init = getattr(lib, "nvmlInit_v2", None) or lib.nvmlInit
                rc = init()
            except (OSError, AttributeError):
                continue
            if rc == NVML_SUCCESS:
                self.lib = lib
                break
            log.info("NVML (%s) meldet Fehler %s – keine GPU-Werte", path, rc)
        if not self.lib:
            return
        count = ctypes.c_uint()
        get_count = getattr(self.lib, "nvmlDeviceGetCount_v2", None) or self.lib.nvmlDeviceGetCount
        get_handle = (getattr(self.lib, "nvmlDeviceGetHandleByIndex_v2", None)
                      or self.lib.nvmlDeviceGetHandleByIndex)
        if get_count(ctypes.byref(count)) != NVML_SUCCESS:
            return
        for i in range(min(count.value, MAX_GPUS)):
            h = ctypes.c_void_p()
            if get_handle(ctypes.c_uint(i), ctypes.byref(h)) != NVML_SUCCESS:
                continue
            buf = ctypes.create_string_buffer(96)
            name = "NVIDIA"
            if self.lib.nvmlDeviceGetName(h, buf, ctypes.c_uint(96)) == NVML_SUCCESS:
                name = buf.value.decode("utf-8", "replace")
            self.handles.append(h)
            self.names.append(name)
        buf = ctypes.create_string_buffer(80)
        if self.lib.nvmlSystemGetDriverVersion(buf, ctypes.c_uint(80)) == NVML_SUCCESS:
            self.driver = buf.value.decode("utf-8", "replace")
        if self.handles:
            log.info("Grafikkarte: %s (Treiber %s)", ", ".join(self.names), self.driver or "?")

    def _uint(self, fn, h, *args) -> "int | None":
        v = ctypes.c_uint()
        try:
            return v.value if fn(h, *args, ctypes.byref(v)) == NVML_SUCCESS else None
        except Exception:
            return None

    def read(self) -> list[dict]:
        """Je Karte {Schlüssel ohne Endung: Wert}; nicht unterstützte Werte fehlen."""
        out = []
        if not self.lib:
            return out
        lib = self.lib
        with self.lock:
            for h in self.handles:
                d: dict = {}
                t = self._uint(lib.nvmlDeviceGetTemperature, h, ctypes.c_int(NVML_TEMPERATURE_GPU))
                if t is not None:
                    d["gpu_temp"] = t
                u = _Utilization()
                if lib.nvmlDeviceGetUtilizationRates(h, ctypes.byref(u)) == NVML_SUCCESS:
                    d["gpu_load"] = u.gpu
                m = _Memory()
                if lib.nvmlDeviceGetMemoryInfo(h, ctypes.byref(m)) == NVML_SUCCESS and m.total:
                    d["gpu_mem"] = round(m.used * 100.0 / m.total, 1)
                    d["gpu_mem_used"] = round(m.used / 1024 ** 3, 2)
                p = self._uint(lib.nvmlDeviceGetPowerUsage, h)
                if p is not None:
                    d["gpu_power"] = round(p / 1000.0, 1)
                f = self._uint(lib.nvmlDeviceGetFanSpeed, h)
                if f is not None:
                    d["gpu_fan"] = f
                c = self._uint(lib.nvmlDeviceGetClockInfo, h, ctypes.c_int(NVML_CLOCK_GRAPHICS))
                if c is not None:
                    d["gpu_clock"] = c
                c = self._uint(lib.nvmlDeviceGetClockInfo, h, ctypes.c_int(NVML_CLOCK_MEM))
                if c is not None:
                    d["gpu_mem_clock"] = c
                out.append(d)
        return out

    def info(self, index: int) -> dict:
        """Merkmale für das Diagnose-Attribut der Karte."""
        lib, h = self.lib, self.handles[index]
        d = {"name": self.names[index], "treiber": self.driver}
        m = _Memory()
        if lib.nvmlDeviceGetMemoryInfo(h, ctypes.byref(m)) == NVML_SUCCESS:
            d["speicher_gb"] = round(m.total / 1024 ** 3, 1)
        limit = self._uint(lib.nvmlDeviceGetEnforcedPowerLimit, h)
        if limit is not None:
            d["leistungsgrenze_w"] = round(limit / 1000.0)
        return d


_nvidia: "Nvidia | None" = None
_nvidia_lock = threading.Lock()


def nvidia() -> Nvidia:
    global _nvidia
    with _nvidia_lock:
        if _nvidia is None:
            _nvidia = Nvidia()
        return _nvidia


def values() -> dict:
    """Alle GPU-Sensorwerte als {Schlüssel mit Endung: Wert} (leer ohne NVIDIA-Karte)."""
    data = {}
    for i, d in enumerate(nvidia().read()):
        key_sfx, _ = _suffix(i)
        for k, v in d.items():
            data[k + key_sfx] = v
        data["gpu_name" + key_sfx] = nvidia().names[i]
    return data


def entities() -> "tuple[list[tuple], list[str]]":
    """(vorhandene Sensoren als (obj, name, unit, icon, device_class), nicht vorhandene Schlüssel)."""
    present, missing = [], []
    readings = nvidia().read()
    for i in range(MAX_GPUS):
        key_sfx, name_sfx = _suffix(i)
        got = readings[i] if i < len(readings) else {}
        for key, name, unit, icon, dclass in SENSORS:
            if key in got:
                present.append((key + key_sfx, name + name_sfx, unit, icon, dclass))
            else:
                missing.append(key + key_sfx)
        if i < len(readings):
            present.append(("gpu_name" + key_sfx, "Grafikkarte" + name_sfx, None, "mdi:expansion-card", None))
        else:
            missing.append("gpu_name" + key_sfx)
    return present, missing
