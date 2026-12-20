"""
Hardware detection and real-time telemetry for FPS Boost Pro.
Detects CPU, GPU (including NVIDIA live stats via nvidia-smi), RAM, OS,
active power plan, and administrator status.
"""

from __future__ import annotations

import ctypes
import os
import platform
import re
import subprocess
import sys
from dataclasses import dataclass
from typing import Dict, Optional, Tuple

import psutil


@dataclass
class SystemSpecs:
    os_name: str
    cpu_name: str
    cpu_cores_physical: int
    cpu_cores_logical: int
    gpu_name: str
    gpu_vendor: str  # NVIDIA, AMD, INTEL, UNKNOWN
    ram_total_gb: float
    is_admin: bool


@dataclass
class LiveMetrics:
    cpu_percent: float
    ram_percent: float
    ram_used_gb: float
    ram_total_gb: float
    gpu_percent: Optional[float]
    gpu_temp_c: Optional[float]
    gpu_vram_used_mb: Optional[float]
    gpu_vram_total_mb: Optional[float]
    process_count: int


def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def relaunch_as_admin() -> bool:
    """Relaunch the current script or frozen exe with UAC elevation."""
    try:
        if getattr(sys, "frozen", False):
            executable = sys.executable
            params = " ".join(f'"{a}"' for a in sys.argv[1:])
        else:
            executable = sys.executable
            script = os.path.abspath(sys.argv[0])
            params = f'"{script}" ' + " ".join(f'"{a}"' for a in sys.argv[1:])
        ret = ctypes.windll.shell32.ShellExecuteW(None, "runas", executable, params, None, 1)
        return ret > 32
    except Exception:
        return False


def _run_hidden(cmd: list[str], timeout: int = 8) -> Tuple[int, str]:
    try:
        res = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        return res.returncode, res.stdout.strip()
    except Exception:
        return -1, ""


def _query_wmi_single(ps_expr: str, fallback: str = "Sconosciuto") -> str:
    code, out = _run_hidden(
        ["powershell", "-NoProfile", "-Command", ps_expr],
        timeout=10,
    )
    if code == 0 and out:
        return out.splitlines()[0].strip()
    return fallback


def detect_system_specs() -> SystemSpecs:
    """Collect static hardware information once at startup."""
    ps_script = (
        "$os=(Get-CimInstance Win32_OperatingSystem).Caption;"
        "$cpu=(Get-CimInstance Win32_Processor | Select-Object -First 1).Name;"
        "$gpus=(Get-CimInstance Win32_VideoController | Select-Object -ExpandProperty Name) -join ' | ';"
        "Write-Output \"$os`n$cpu`n$gpus\""
    )
    code, out = _run_hidden(["powershell", "-NoProfile", "-Command", ps_script], timeout=12)
    lines = [line.strip() for line in out.splitlines() if line.strip()] if code == 0 else []

    os_name = lines[0] if len(lines) > 0 else f"Windows {platform.release()}"
    cpu_name = lines[1] if len(lines) > 1 else (platform.processor() or "CPU Sconosciuta")
    raw_gpu = lines[2] if len(lines) > 2 else "GPU Sconosciuta"

    # Prefer discrete GPU if multiple adapters exist
    gpu_candidates = [g.strip() for g in raw_gpu.split("|") if g.strip()]
    gpu_name = gpu_candidates[0] if gpu_candidates else "GPU Sconosciuta"
    for g in gpu_candidates:
        gl = g.lower()
        if "nvidia" in gl or "geforce" in gl or "rtx" in gl or "gtx" in gl or "radeon" in gl:
            gpu_name = g
            break

    gl = gpu_name.lower()
    if any(k in gl for k in ("nvidia", "geforce", "gtx", "rtx")):
        vendor = "NVIDIA"
    elif any(k in gl for k in ("amd", "radeon")):
        vendor = "AMD"
    elif "intel" in gl:
        vendor = "INTEL"
    else:
        vendor = "UNKNOWN"

    ram_total_gb = round(psutil.virtual_memory().total / (1024**3), 1)
    phys = psutil.cpu_count(logical=False) or 4
    logi = psutil.cpu_count(logical=True) or phys

    return SystemSpecs(
        os_name=os_name,
        cpu_name=re.sub(r"\s+", " ", cpu_name),
        cpu_cores_physical=phys,
        cpu_cores_logical=logi,
        gpu_name=gpu_name,
        gpu_vendor=vendor,
        ram_total_gb=ram_total_gb,
        is_admin=is_admin(),
    )


def get_active_power_plan() -> Tuple[str, str]:
    """Return (guid, display_name) of the currently active Windows power plan."""
    code, out = _run_hidden(["powercfg", "/getactivescheme"], timeout=5)
    if code == 0 and out:
        m = re.search(r"([0-9a-fA-F-]{36})\s*\((.+)\)", out)
        if m:
            return m.group(1).lower(), m.group(2).strip()
    return "", "Sconosciuto"


def _query_nvidia_smi() -> Tuple[Optional[float], Optional[float], Optional[float], Optional[float]]:
    code, out = _run_hidden(
        [
            "nvidia-smi",
            "--query-gpu=utilization.gpu,temperature.gpu,memory.used,memory.total",
            "--format=csv,noheader,nounits",
        ],
        timeout=3,
    )
    if code == 0 and out:
        parts = [p.strip() for p in out.splitlines()[0].split(",")]
        if len(parts) >= 4:
            try:
                return float(parts[0]), float(parts[1]), float(parts[2]), float(parts[3])
            except ValueError:
                pass
    return None, None, None, None


def get_live_metrics(has_nvidia: bool = True) -> LiveMetrics:
    """Gather lightweight live CPU, RAM, GPU, and process statistics."""
    cpu_pct = psutil.cpu_percent(interval=None)
    vm = psutil.virtual_memory()
    ram_used_gb = round(vm.used / (1024**3), 2)
    ram_total_gb = round(vm.total / (1024**3), 1)

    gpu_pct = gpu_temp = vram_used = vram_total = None
    if has_nvidia:
        gpu_pct, gpu_temp, vram_used, vram_total = _query_nvidia_smi()

    try:
        proc_count = len(psutil.pids())
    except Exception:
        proc_count = 0

    return LiveMetrics(
        cpu_percent=cpu_pct,
        ram_percent=vm.percent,
        ram_used_gb=ram_used_gb,
        ram_total_gb=ram_total_gb,
        gpu_percent=gpu_pct,
        gpu_temp_c=gpu_temp,
        gpu_vram_used_mb=vram_used,
        gpu_vram_total_mb=vram_total,
        process_count=proc_count,
    )


def detect_hardware_bottlenecks(specs: SystemSpecs) -> list[str]:
    """Detect real high-impact hardware/OS bottlenecks on this PC without lowering game graphics."""
    alerts: list[str] = []

    # 1. Check VBS / HVCI (Memory Integrity)
    code, out = _run_hidden(
        [
            "powershell", "-NoProfile", "-Command",
            "(Get-CimInstance -ClassName Win32_DeviceGuard -Namespace root\\Microsoft\\Windows\\DeviceGuard -ErrorAction SilentlyContinue).VirtualizationBasedSecurityStatus"
        ],
        timeout=6,
    )
    if code == 0 and out.strip() == "2":
        alerts.append(
            "COLLO DI BOTTIGLIA CRITICO (-10/20% FPS): 'Integrità della Memoria (HVCI / VBS)' è ATTIVA su Windows 11! "
            "Attiva il tweak 'Disattiva Integrità Memoria (HVCI / VBS)' nella scheda Ottimizzazioni Windows e riavvia il PC."
        )

    # 2. Check odd/capped CPU core count (e.g., 7 cores on an 8-core i7-9700K)
    if specs.cpu_cores_physical > 1 and specs.cpu_cores_physical % 2 == 1:
        alerts.append(
            f"COLLO DI BOTTIGLIA CPU (-12% potenza): La tua CPU mostra {specs.cpu_cores_physical} core attivi (numero dispari anomalo!). "
            "Usa il tweak 'Sblocca Tutti i Core CPU' oppure controlla 'msconfig -> Opzioni di avvio -> Avanzate' (togli la spunta da Numero di processori) e il BIOS."
        )

    # 3. Check RAM clock speed (XMP disabled check)
    code_r, out_r = _run_hidden(
        [
            "powershell", "-NoProfile", "-Command",
            "(Get-CimInstance Win32_PhysicalMemory | Measure-Object -Property ConfiguredClockSpeed -Minimum).Minimum"
        ],
        timeout=6,
    )
    try:
        ram_mhz = int(out_r.strip())
        if 0 < ram_mhz <= 2400:
            alerts.append(
                f"COLLO DI BOTTIGLIA RAM (+10-15% 1% Low FPS disponibili): La RAM gira a soli {ram_mhz} MHz! "
                "Entra nel BIOS all'avvio del PC e attiva il profilo XMP (es. 3000/3200 MHz) senza toccare la grafica dei giochi."
            )
    except ValueError:
        pass

    # 4. Check idle GPU temperature on NVIDIA
    if specs.gpu_vendor == "NVIDIA":
        gpu_pct, gpu_temp, _, _ = _query_nvidia_smi()
        if gpu_temp is not None and gpu_pct is not None and gpu_pct < 35 and gpu_temp >= 60:
            alerts.append(
                f"ATTENZIONE TEMPERATURA GPU: La tua {specs.gpu_name} è già a {gpu_temp:.0f}°C con solo {gpu_pct:.0f}% di carico! "
                "In gioco potrebbe scaldare oltre 83°C e tagliare i MHz (thermal throttling). Aumenta la curva ventole (MSI Afterburner) o pulisci polvere/pasta termica."
            )

    return alerts


def get_recommended_hardware_tips(specs: SystemSpecs) -> list[str]:
    """Generate personalized OS-level optimization advice (zero visual quality loss)."""
    tips = detect_hardware_bottlenecks(specs)
    if specs.gpu_vendor == "NVIDIA":
        tips.append(
            f"GPU rilevata: {specs.gpu_name}. Nel Pannello di Controllo NVIDIA imposta "
            "'Modalità gestione alimentazione -> Preferisci prestazioni massime', 'Modalità bassa latenza -> Ultra' "
            "e disattiva l'Overlay NVIDIA nell'app NVIDIA se non registri clip."
        )
    tips.append(
        "IMPORTANTE: dopo aver applicato le ottimizzazioni di sistema (HVCI, core CPU, MMCSS, rete), "
        "RIAVVIA IL PC prima di misurare i nuovi FPS — Windows applica quelle modifiche solo al riavvio!"
    )
    return tips
