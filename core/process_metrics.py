import os
import time
from typing import Dict

if os.name == "nt":
    import ctypes
    from ctypes import wintypes

    class _FILETIME(ctypes.Structure):
        _fields_ = [
            ("dwLowDateTime", wintypes.DWORD),
            ("dwHighDateTime", wintypes.DWORD),
        ]

    class _PROCESS_MEMORY_COUNTERS(ctypes.Structure):
        _fields_ = [
            ("cb", wintypes.DWORD),
            ("PageFaultCount", wintypes.DWORD),
            ("PeakWorkingSetSize", ctypes.c_size_t),
            ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
            ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t),
            ("PeakPagefileUsage", ctypes.c_size_t),
        ]


class ProcessMetricsReader:
    """
    Lector ligero de uso de RAM y CPU del proceso actual sin dependencias externas.
    En Windows usa kernel32.GetProcessTimes y psapi.GetProcessMemoryInfo;
    en POSIX usa resource.getrusage como fallback para pruebas en CI.
    """

    def __init__(self) -> None:
        self._cpu_count = max(1, os.cpu_count() or 1)
        self._last_cpu_time_sec: float | None = None
        self._last_wall_time_sec: float | None = None

    def _read_raw_cpu_and_ram(self) -> tuple[float, float]:
        if os.name == "nt":
            try:
                kernel32 = ctypes.windll.kernel32
                psapi = ctypes.windll.psapi
                kernel32.GetCurrentProcess.restype = wintypes.HANDLE
                psapi.GetProcessMemoryInfo.argtypes = [
                    wintypes.HANDLE,
                    ctypes.POINTER(_PROCESS_MEMORY_COUNTERS),
                    wintypes.DWORD,
                ]
                psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
                kernel32.GetProcessTimes.argtypes = [
                    wintypes.HANDLE,
                    ctypes.POINTER(_FILETIME),
                    ctypes.POINTER(_FILETIME),
                    ctypes.POINTER(_FILETIME),
                    ctypes.POINTER(_FILETIME),
                ]
                kernel32.GetProcessTimes.restype = wintypes.BOOL

                h_proc = kernel32.GetCurrentProcess()

                pmc = _PROCESS_MEMORY_COUNTERS()
                pmc.cb = ctypes.sizeof(pmc)
                ram_mb = 0.0
                if psapi.GetProcessMemoryInfo(h_proc, ctypes.byref(pmc), pmc.cb):
                    ram_mb = pmc.WorkingSetSize / (1024.0 * 1024.0)

                creation, exit_t, kernel_t, user_t = _FILETIME(), _FILETIME(), _FILETIME(), _FILETIME()
                cpu_sec = 0.0
                if kernel32.GetProcessTimes(
                    h_proc,
                    ctypes.byref(creation),
                    ctypes.byref(exit_t),
                    ctypes.byref(kernel_t),
                    ctypes.byref(user_t),
                ):
                    k_100ns = (kernel_t.dwHighDateTime << 32) | kernel_t.dwLowDateTime
                    u_100ns = (user_t.dwHighDateTime << 32) | user_t.dwLowDateTime
                    cpu_sec = (k_100ns + u_100ns) / 10_000_000.0
                return cpu_sec, ram_mb
            except Exception:
                return 0.0, 0.0

        # POSIX fallback (Linux CI / macOS)
        try:
            import resource
            usage = resource.getrusage(resource.RUSAGE_SELF)
            cpu_sec = float(usage.ru_utime + usage.ru_stime)
            ram_mb = float(usage.ru_maxrss) / 1024.0
            return cpu_sec, ram_mb
        except Exception:
            return 0.0, 0.0

    def sample(self) -> Dict[str, float]:
        """Toma una muestra actualizada del uso de RAM (MB) y CPU (%)."""
        now_wall = time.perf_counter()
        cpu_sec, ram_mb = self._read_raw_cpu_and_ram()

        cpu_pct = 0.0
        if self._last_cpu_time_sec is not None and self._last_wall_time_sec is not None:
            dt_wall = now_wall - self._last_wall_time_sec
            dt_cpu = cpu_sec - self._last_cpu_time_sec
            if dt_wall > 0.05 and dt_cpu >= 0.0:
                cpu_pct = min(100.0, (dt_cpu / (dt_wall * self._cpu_count)) * 100.0)

        self._last_cpu_time_sec = cpu_sec
        self._last_wall_time_sec = now_wall

        return {
            "ram_mb": round(ram_mb, 1),
            "cpu_pct": round(cpu_pct, 1),
        }

    def format_compact(self) -> str:
        """Devuelve una cadena compacta legible para el footer del sidebar."""
        data = self.sample()
        return f"RAM {data['ram_mb']:.0f} MB · CPU {data['cpu_pct']:.1f}%"
