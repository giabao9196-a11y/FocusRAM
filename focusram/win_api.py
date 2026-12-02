"""Windows native API helpers via ctypes and winreg."""

from __future__ import annotations

import ctypes
import sys
from ctypes import wintypes
from dataclasses import dataclass
from typing import List

import psutil

WM_CLOSE = 0x0010
PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_SET_QUOTA = 0x0100


@dataclass
class MemoryStatus:
    total_mb: float
    available_mb: float
    used_mb: float
    percent: float


class _MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", wintypes.DWORD),
        ("dwMemoryLoad", wintypes.DWORD),
        ("ullTotalPhys", ctypes.c_uint64),
        ("ullAvailPhys", ctypes.c_uint64),
        ("ullTotalPageFile", ctypes.c_uint64),
        ("ullAvailPageFile", ctypes.c_uint64),
        ("ullTotalVirtual", ctypes.c_uint64),
        ("ullAvailVirtual", ctypes.c_uint64),
        ("ullAvailExtendedVirtual", ctypes.c_uint64),
    ]


def get_memory_status() -> MemoryStatus:
    """Query exact physical memory metrics via Windows GlobalMemoryStatusEx."""
    if sys.platform == "win32":
        try:
            stat = _MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(_MEMORYSTATUSEX)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                total_mb = stat.ullTotalPhys / (1024 * 1024)
                avail_mb = stat.ullAvailPhys / (1024 * 1024)
                used_mb = max(0.0, total_mb - avail_mb)
                return MemoryStatus(
                    total_mb=total_mb,
                    available_mb=avail_mb,
                    used_mb=used_mb,
                    percent=float(stat.dwMemoryLoad),
                )
        except Exception:
            pass

    vm = psutil.virtual_memory()
    total_mb = vm.total / (1024 * 1024)
    avail_mb = vm.available / (1024 * 1024)
    used_mb = max(0.0, total_mb - avail_mb)
    return MemoryStatus(
        total_mb=total_mb,
        available_mb=avail_mb,
        used_mb=used_mb,
        percent=float(vm.percent),
    )


def send_wm_close_to_pids(pids: List[int]) -> int:
    """Send WM_CLOSE to top-level windows belonging to given PIDs for graceful shutdown."""
    if sys.platform != "win32" or not pids:
        return 0

    pid_set = set(pids)
    sent_count = 0
    user32 = ctypes.windll.user32

    WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def _callback(hwnd: int, _lparam: int) -> bool:
        nonlocal sent_count
        proc_id = wintypes.DWORD(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(proc_id))
        if proc_id.value in pid_set:
            if user32.IsWindowVisible(hwnd) or user32.GetWindowTextLengthW(hwnd) > 0:
                user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
                sent_count += 1
        return True

    try:
        user32.EnumWindows(WNDENUMPROC(_callback), 0)
    except Exception:
        pass
    return sent_count


def trim_process_working_set(pid: int) -> bool:
    """Ask Windows to safely trim unused pages from a process's working set."""
    if sys.platform != "win32":
        return False
    try:
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.OpenProcess(
            PROCESS_QUERY_INFORMATION | PROCESS_SET_QUOTA, False, int(pid)
        )
        if not handle:
            return False
        try:
            # Passing -1, -1 to SetProcessWorkingSetSize trims pages safely
            res = kernel32.SetProcessWorkingSetSize(
                handle, ctypes.c_size_t(-1), ctypes.c_size_t(-1)
            )
            return bool(res)
        finally:
            kernel32.CloseHandle(handle)
    except Exception:
        return False


def set_windows_startup(enabled: bool, app_name: str = "FocusRAM") -> bool:
    """Register or unregister unpackaged Windows startup via HKCU Run key.

    Note: When packaged as MSIX for Microsoft Store, StartupTask in AppxManifest.xml
    handles startup natively.
    """
    if sys.platform != "win32":
        return False
    try:
        import winreg

        key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                if getattr(sys, "frozen", False):
                    cmd = f'"{sys.executable}" --minimized'
                else:
                    main_py = sys.argv[0]
                    cmd = f'"{sys.executable}" "{main_py}" --minimized'
                winreg.SetValueEx(key, app_name, 0, winreg.REG_SZ, cmd)
            else:
                try:
                    winreg.DeleteValue(key, app_name)
                except FileNotFoundError:
                    pass
        return True
    except Exception:
        return False
