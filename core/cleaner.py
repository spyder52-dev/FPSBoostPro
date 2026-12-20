"""
Safe System Cleaner & RAM Optimizer for FPS Boost Pro.
Scans and removes temporary files, shader caches, and flushes DNS / working sets.
"""

from __future__ import annotations

import ctypes
import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple

import psutil


@dataclass
class CleanTarget:
    id: str
    label: str
    description: str
    paths: List[Path]
    selected_default: bool = True


def get_clean_targets() -> List[CleanTarget]:
    local_app = Path(os.environ.get("LOCALAPPDATA", ""))
    temp_user = Path(os.environ.get("TEMP", ""))
    win_dir = Path(os.environ.get("WINDIR", r"C:\Windows"))

    return [
        CleanTarget(
            id="user_temp",
            label="File Temporanei Utente (%TEMP%)",
            description="Residui di installazioni, launcher e programmi temporanei.",
            paths=[temp_user] if temp_user.exists() else [],
            selected_default=True,
        ),
        CleanTarget(
            id="win_temp",
            label="File Temporanei Windows (C:\\Windows\\Temp)",
            description="File temporanei di sistema non più in uso.",
            paths=[win_dir / "Temp"],
            selected_default=True,
        ),
        CleanTarget(
            id="dx_cache",
            label="Cache Shader DirectX (D3DSCache)",
            description="Pulisce vecchi shader corrotti che causano stuttering nei giochi.",
            paths=[local_app / "D3DSCache"],
            selected_default=True,
        ),
        CleanTarget(
            id="nvidia_cache",
            label="Cache Shader NVIDIA (DXCache / GLCache)",
            description="Ricompila shader puliti al prossimo avvio del gioco (risolve micro-lag dopo aggiornamenti driver).",
            paths=[local_app / "NVIDIA" / "DXCache", local_app / "NVIDIA" / "GLCache"],
            selected_default=False,
        ),
        CleanTarget(
            id="crash_dumps",
            label="Crash Dumps & Log Errori",
            description="Vecchi dump di crash di giochi e applicazioni.",
            paths=[local_app / "CrashDumps"],
            selected_default=True,
        ),
    ]


def _folder_size_bytes(path: Path) -> Tuple[int, int]:
    total = 0
    files = 0
    if not path.exists():
        return 0, 0
    for root, _, filenames in os.walk(path, onerror=lambda _: None):
        for fn in filenames:
            try:
                fp = os.path.join(root, fn)
                total += os.path.getsize(fp)
                files += 1
            except OSError:
                pass
    return total, files


def scan_cleanable_space() -> Dict[str, Tuple[float, int]]:
    """Return mapping target_id -> (size_mb, file_count)."""
    results: Dict[str, Tuple[float, int]] = {}
    for target in get_clean_targets():
        tot_b = 0
        tot_f = 0
        for p in target.paths:
            b, f = _folder_size_bytes(p)
            tot_b += b
            tot_f += f
        results[target.id] = (round(tot_b / (1024 * 1024), 2), tot_f)
    return results


def clean_targets(target_ids: List[str]) -> Tuple[float, int, List[str]]:
    """Safely delete non-locked files inside selected targets. Returns (freed_mb, deleted_files, logs)."""
    targets = {t.id: t for t in get_clean_targets()}
    freed_bytes = 0
    deleted_files = 0
    logs: List[str] = []

    for tid in target_ids:
        t = targets.get(tid)
        if not t:
            continue
        t_bytes = 0
        t_files = 0
        for base in t.paths:
            if not base.exists():
                continue
            try:
                entries = list(base.iterdir())
            except OSError:
                continue
            for item in entries:
                try:
                    if item.is_file() or item.is_symlink():
                        sz = item.stat().st_size
                        item.unlink(missing_ok=True)
                        t_bytes += sz
                        t_files += 1
                    elif item.is_dir():
                        sz, cnt = _folder_size_bytes(item)
                        shutil.rmtree(item, ignore_errors=True)
                        if not item.exists():
                            t_bytes += sz
                            t_files += cnt
                except OSError:
                    # Skip locked files currently in use by Windows or apps
                    pass
        freed_bytes += t_bytes
        deleted_files += t_files
        logs.append(f"{t.label}: liberati {round(t_bytes / (1024*1024), 2)} MB ({t_files} file).")

    return round(freed_bytes / (1024 * 1024), 2), deleted_files, logs


def flush_dns_cache() -> Tuple[bool, str]:
    try:
        res = subprocess.run(
            ["ipconfig", "/flushdns"],
            capture_output=True,
            text=True,
            timeout=8,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        if res.returncode == 0:
            return True, "Cache DNS svuotata con successo."
        return False, "Errore nello svuotamento cache DNS."
    except Exception as exc:
        return False, f"Errore DNS flush: {exc}"


def optimize_ram_working_sets() -> Tuple[float, str]:
    """
    Ask Windows to trim unused working sets of user-accessible background processes.
    100% safe Win32 EmptyWorkingSet call; never kills any process.
    """
    before_avail = psutil.virtual_memory().available
    psapi = ctypes.windll.psapi
    kernel32 = ctypes.windll.kernel32
    PROCESS_SET_QUOTA = 0x0100
    PROCESS_QUERY_INFORMATION = 0x0400

    trimmed = 0
    my_pid = os.getpid()
    for proc in psutil.process_iter(["pid"]):
        pid = proc.info["pid"]
        if pid <= 4 or pid == my_pid:
            continue
        handle = kernel32.OpenProcess(PROCESS_SET_QUOTA | PROCESS_QUERY_INFORMATION, False, pid)
        if handle:
            try:
                if psapi.EmptyWorkingSet(handle):
                    trimmed += 1
            finally:
                kernel32.CloseHandle(handle)

    after_avail = psutil.virtual_memory().available
    freed_mb = max(0.0, round((after_avail - before_avail) / (1024 * 1024), 1))
    return freed_mb, f"RAM ottimizzata su {trimmed} processi (liberati ~{freed_mb} MB di memoria attiva)."
