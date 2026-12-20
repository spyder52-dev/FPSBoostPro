"""
Unnecessary Background Processes & Windows Services Optimizer for FPS Boost Pro.
Focuses purely on freeing CPU, RAM, and disk I/O by suspending/stopping non-essential
background apps and Windows services while keeping all in-game graphics 100% untouched.

Safety guarantee:
- NEVER touches Windows critical processes, audio, networking, GPU drivers, or Anti-Cheat
  (EasyAntiCheat, BattlEye, Vanguard, RICOCHET).
- Supports safe SUSPEND/RESUME (pauses background processes without losing open tabs/work)
  as well as optional termination of bloatware/updaters.
- Automatically backs up every Windows service Start type before modifying it.
"""

from __future__ import annotations

import os
import subprocess
import winreg
from dataclasses import dataclass
from typing import Dict, List, Optional, Set, Tuple

import psutil

from core.backup import backup_service_start_type


@dataclass
class ProcessRule:
    exe: str           # lowercase exe name
    label: str         # friendly Italian label
    category: str      # "Browser", "Updater & Bloat", "Overlay & Extra", "Chat & Media"
    default_selected: bool


@dataclass
class DetectedProcessGroup:
    exe: str
    label: str
    category: str
    pids: List[int]
    total_ram_mb: float
    total_cpu_pct: float
    suspended_count: int
    default_selected: bool


@dataclass
class ServiceSpec:
    name: str
    display_name: str
    description: str
    default_selected: bool
    note: str = ""


@dataclass
class ServiceStatus:
    spec: ServiceSpec
    state: str          # "RUNNING", "STOPPED", "NOT_FOUND"
    start_type: int     # 2=Auto, 3=Manual, 4=Disabled, -1=Unknown


# Protected processes that must NEVER be suspended or killed
PROTECTED_EXES: Set[str] = {
    "system", "registry", "smss.exe", "csrss.exe", "wininit.exe", "services.exe",
    "lsass.exe", "svchost.exe", "winlogon.exe", "dwm.exe", "explorer.exe",
    "audiodg.exe", "nvcontainer.exe", "nvdisplay.container.exe", "msmpeng.exe",
    "securityhealthservice.exe", "easyanticheat.exe", "easyanticheat_eos.exe",
    "beservice.exe", "vgc.exe", "vgtray.exe", "fpsboostpro.exe",
}

PROCESS_RULES: List[ProcessRule] = [
    # Browser & WebView
    ProcessRule("chrome.exe", "Google Chrome", "Browser", True),
    ProcessRule("msedge.exe", "Microsoft Edge", "Browser", True),
    ProcessRule("msedgewebview2.exe", "Edge WebView2 (sfondo)", "Browser", True),
    ProcessRule("opera.exe", "Opera Browser", "Browser", True),
    ProcessRule("opera_gx.exe", "Opera GX", "Browser", True),
    ProcessRule("firefox.exe", "Mozilla Firefox", "Browser", True),
    ProcessRule("brave.exe", "Brave Browser", "Browser", True),

    # Windows & App Updaters / Background Bloat
    ProcessRule("onedrive.exe", "Microsoft OneDrive (Sync)", "Updater & Bloat", True),
    ProcessRule("widgets.exe", "Windows Widgets", "Updater & Bloat", True),
    ProcessRule("widgetservice.exe", "Windows Widget Service", "Updater & Bloat", True),
    ProcessRule("phoneexperiencehost.exe", "Collegamento al Telefono", "Updater & Bloat", True),
    ProcessRule("yourphone.exe", "Il Tuo Telefono", "Updater & Bloat", True),
    ProcessRule("teams.exe", "Microsoft Teams", "Updater & Bloat", True),
    ProcessRule("ms-teams.exe", "Microsoft Teams (New)", "Updater & Bloat", True),
    ProcessRule("epicwebhelper.exe", "Epic Games WebHelper", "Updater & Bloat", True),
    ProcessRule("steamwebhelper.exe", "Steam WebHelper", "Updater & Bloat", True),
    ProcessRule("googleupdate.exe", "Google Updater", "Updater & Bloat", True),
    ProcessRule("adobearm.exe", "Adobe Updater", "Updater & Bloat", True),
    ProcessRule("ccxprocess.exe", "Adobe Creative Cloud Background", "Updater & Bloat", True),
    ProcessRule("creative cloud.exe", "Adobe Creative Cloud", "Updater & Bloat", True),
    ProcessRule("searchindexer.exe", "Windows Search Indexer", "Updater & Bloat", True),
    ProcessRule("gamebar.exe", "Xbox Game Bar", "Updater & Bloat", True),
    ProcessRule("gamebarftserver.exe", "Xbox Game Bar Helper", "Updater & Bloat", True),
    ProcessRule("copilot.exe", "Windows Copilot", "Updater & Bloat", True),

    # Overlays, Wallpapers & Heavy RGB Software
    ProcessRule("nvidia overlay.exe", "NVIDIA App Overlay (Hook GPU)", "Overlay & Extra", True),
    ProcessRule("wallpaper32.exe", "Wallpaper Engine (32-bit)", "Overlay & Extra", True),
    ProcessRule("wallpaper64.exe", "Wallpaper Engine (64-bit)", "Overlay & Extra", True),
    ProcessRule("overwolf.exe", "Overwolf Overlay", "Overlay & Extra", True),
    ProcessRule("overwolfbrowser.exe", "Overwolf Browser", "Overlay & Extra", True),
    ProcessRule("medal.exe", "Medal TV Recorder", "Overlay & Extra", True),
    ProcessRule("medalencoder.exe", "Medal Video Encoder", "Overlay & Extra", True),
    ProcessRule("icue.exe", "Corsair iCUE", "Overlay & Extra", False),
    ProcessRule("armourycrate.exe", "ASUS Armoury Crate", "Overlay & Extra", False),
    ProcessRule("lghub_agent.exe", "Logitech G HUB", "Overlay & Extra", False),

    # Chat & Media (unchecked by default so user keeps voice chat/music unless they opt in)
    ProcessRule("spotify.exe", "Spotify", "Chat & Media", False),
    ProcessRule("discord.exe", "Discord", "Chat & Media", False),
    ProcessRule("telegram.exe", "Telegram", "Chat & Media", False),
    ProcessRule("whatsapp.exe", "WhatsApp Desktop", "Chat & Media", False),
]

RULE_MAP: Dict[str, ProcessRule] = {r.exe: r for r in PROCESS_RULES}


SAFE_SERVICES: List[ServiceSpec] = [
    ServiceSpec(
        name="DiagTrack",
        display_name="Telemetria Windows (DiagTrack)",
        description="Raccoglie e invia dati diagnostici a Microsoft in background causando picchi di CPU e rete.",
        default_selected=True,
    ),
    ServiceSpec(
        name="SysMain",
        display_name="SysMain (ex Superfetch)",
        description="Pre-carica app in RAM e legge continuamente il disco; fermarlo riduce stutter e libera RAM.",
        default_selected=True,
    ),
    ServiceSpec(
        name="WSearch",
        display_name="Windows Search (Indicizzazione)",
        description="Indicizza file sul disco in background; fermarlo durante il gioco evita cali di FPS da disco.",
        default_selected=True,
    ),
    ServiceSpec(
        name="WerSvc",
        display_name="Segnalazione Errori Windows",
        description="Invia report di crash a Microsoft in background.",
        default_selected=True,
    ),
    ServiceSpec(
        name="MapsBroker",
        display_name="Gestione Mappe Scaricate",
        description="Aggiorna mappe offline di Windows inutili per il gaming.",
        default_selected=True,
    ),
    ServiceSpec(
        name="PcaSvc",
        display_name="Assistente Compatibilità Programmi",
        description="Monitora i vecchi programmi in background consumando cicli CPU inutili.",
        default_selected=False,
    ),
    ServiceSpec(
        name="Spooler",
        display_name="Spooler di Stampa",
        description="Gestisce le stampanti. Puoi fermarlo durante il gioco se non devi stampare.",
        default_selected=False,
    ),
    ServiceSpec(
        name="Fax",
        display_name="Servizio Fax Windows",
        description="Servizio fax legacy inutile sui PC moderni.",
        default_selected=True,
    ),
    ServiceSpec(
        name="XblGameSave",
        display_name="Salvataggio Giochi Xbox Live",
        description="Sincronizzazione cloud Xbox. Lascialo attivo se giochi a giochi Xbox Game Pass / Minecraft Bedrock.",
        default_selected=False,
        note="Lascia attivo se usi Game Pass",
    ),
]


def _run_hidden(cmd: list[str], timeout: int = 10) -> Tuple[int, str, str]:
    try:
        res = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        return res.returncode, res.stdout.strip(), res.stderr.strip()
    except Exception as exc:
        return -1, "", str(exc)


# ============================================================
# PROCESS SCANNING, SUSPEND, RESUME, TERMINATE
# ============================================================

def scan_unnecessary_processes() -> List[DetectedProcessGroup]:
    """Find running background processes matching PROCESS_RULES and aggregate RAM/CPU."""
    grouped: Dict[str, DetectedProcessGroup] = {}
    my_pid = os.getpid()

    for proc in psutil.process_iter(["pid", "name", "memory_info", "status"]):
        try:
            pid = proc.info["pid"]
            if pid <= 4 or pid == my_pid:
                continue
            name = (proc.info["name"] or "").lower()
            if name in PROTECTED_EXES or name not in RULE_MAP:
                continue

            rule = RULE_MAP[name]
            mem = proc.info.get("memory_info")
            ram_mb = (mem.rss / (1024 * 1024)) if mem else 0.0
            st = (proc.info.get("status") or "").lower()
            is_susp = 1 if st == "stopped" else 0

            if name not in grouped:
                grouped[name] = DetectedProcessGroup(
                    exe=name,
                    label=rule.label,
                    category=rule.category,
                    pids=[pid],
                    total_ram_mb=round(ram_mb, 1),
                    total_cpu_pct=0.0,
                    suspended_count=is_susp,
                    default_selected=rule.default_selected,
                )
            else:
                g = grouped[name]
                g.pids.append(pid)
                g.total_ram_mb = round(g.total_ram_mb + ram_mb, 1)
                g.suspended_count += is_susp
        except (psutil.NoSuchProcess, psutil.AccessDenied, OSError):
            continue

    return sorted(grouped.values(), key=lambda g: g.total_ram_mb, reverse=True)


def suspend_processes_by_exe(exe_names: Set[str]) -> Tuple[int, List[int], List[str]]:
    """
    Safely SUSPEND (pause) all processes matching exe_names without killing them.
    Returns (count_suspended, list_of_suspended_pids, logs).
    """
    clean_targets = {e.lower() for e in exe_names if e.lower() not in PROTECTED_EXES}
    suspended_pids: List[int] = []
    logs: List[str] = []
    my_pid = os.getpid()
    by_name: Dict[str, int] = {}

    for proc in psutil.process_iter(["pid", "name", "status"]):
        try:
            pid = proc.info["pid"]
            name = (proc.info["name"] or "").lower()
            if pid <= 4 or pid == my_pid or name not in clean_targets:
                continue
            if (proc.info.get("status") or "").lower() == "stopped":
                continue
            proc.suspend()
            suspended_pids.append(pid)
            by_name[name] = by_name.get(name, 0) + 1
        except (psutil.NoSuchProcess, psutil.AccessDenied, OSError):
            continue

    for nm, cnt in by_name.items():
        lbl = RULE_MAP[nm].label if nm in RULE_MAP else nm
        logs.append(f"Sospeso {lbl} ({cnt} processi in pausa — zero consumo CPU).")

    if not suspended_pids:
        logs.append("Nessun processo attivo da sospendere tra quelli selezionati.")
    return len(suspended_pids), suspended_pids, logs


def resume_processes_by_pids(pids: Optional[List[int]] = None) -> Tuple[int, List[str]]:
    """Resume previously suspended processes (or all currently suspended tracked processes if pids is None)."""
    resumed = 0
    logs: List[str] = []
    if pids is not None:
        for pid in pids:
            try:
                p = psutil.Process(pid)
                p.resume()
                resumed += 1
            except (psutil.NoSuchProcess, psutil.AccessDenied, OSError):
                continue
    else:
        for proc in psutil.process_iter(["pid", "name", "status"]):
            try:
                name = (proc.info["name"] or "").lower()
                if name in RULE_MAP and (proc.info.get("status") or "").lower() == "stopped":
                    proc.resume()
                    resumed += 1
            except (psutil.NoSuchProcess, psutil.AccessDenied, OSError):
                continue

    logs.append(
        f"Ripresi {resumed} processi precedentemente sospesi."
        if resumed
        else "Nessun processo sospeso da riprendere."
    )
    return resumed, logs


def terminate_processes_by_exe(exe_names: Set[str]) -> Tuple[int, float, List[str]]:
    """
    Gracefully terminate selected unnecessary background processes to immediately free RAM.
    Returns (count_terminated, freed_ram_mb, logs).
    """
    clean_targets = {e.lower() for e in exe_names if e.lower() not in PROTECTED_EXES}
    my_pid = os.getpid()
    killed = 0
    freed_mb = 0.0
    by_name: Dict[str, int] = {}
    logs: List[str] = []

    for proc in psutil.process_iter(["pid", "name", "memory_info"]):
        try:
            pid = proc.info["pid"]
            name = (proc.info["name"] or "").lower()
            if pid <= 4 or pid == my_pid or name not in clean_targets:
                continue
            mem = proc.info.get("memory_info")
            ram = (mem.rss / (1024 * 1024)) if mem else 0.0
            proc.terminate()
            killed += 1
            freed_mb += ram
            by_name[name] = by_name.get(name, 0) + 1
        except (psutil.NoSuchProcess, psutil.AccessDenied, OSError):
            continue

    for nm, cnt in by_name.items():
        lbl = RULE_MAP[nm].label if nm in RULE_MAP else nm
        logs.append(f"Chiuso {lbl} ({cnt} processi terminati).")

    if not killed:
        logs.append("Nessun processo attivo chiuso tra quelli selezionati.")
    return killed, round(freed_mb, 1), logs


# ============================================================
# SAFE WINDOWS SERVICES MANAGEMENT
# ============================================================

def _get_service_start_type(service_name: str) -> int:
    subkey = f"SYSTEM\\CurrentControlSet\\Services\\{service_name}"
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, subkey, 0, winreg.KEY_READ) as k:
            val, _ = winreg.QueryValueEx(k, "Start")
            return int(val)
    except OSError:
        return -1


def scan_safe_services() -> List[ServiceStatus]:
    """Query live state and Start type of every safe-to-pause Windows service."""
    statuses: List[ServiceStatus] = []
    for spec in SAFE_SERVICES:
        start_type = _get_service_start_type(spec.name)
        if start_type == -1:
            statuses.append(ServiceStatus(spec=spec, state="NOT_FOUND", start_type=-1))
            continue
        try:
            svc = psutil.win_service_get(spec.name)
            st = svc.status().upper()  # 'RUNNING', 'STOPPED', etc.
        except Exception:
            code, out, _ = _run_hidden(["sc", "query", spec.name], timeout=5)
            if code == 0 and "RUNNING" in out.upper():
                st = "RUNNING"
            elif code == 0:
                st = "STOPPED"
            else:
                st = "NOT_FOUND"
        statuses.append(ServiceStatus(spec=spec, state=st, start_type=start_type))
    return statuses


def stop_service_temporarily(service_name: str) -> Tuple[bool, str]:
    """Stop a Windows service temporarily without permanently disabling it."""
    backup_service_start_type(service_name)
    code, out, err = _run_hidden(["sc", "stop", service_name], timeout=12)
    if code == 0 or "1062" in out or "not been started" in out.lower():
        return True, f"Servizio {service_name} fermato temporaneamente."
    if "5" in out or "access is denied" in (out + err).lower() or "accesso negato" in (out + err).lower():
        return False, f"Permesso negato su {service_name} (riavvia come Amministratore)."
    return False, f"Impossibile fermare {service_name}: {(err or out).strip()}"


def start_service(service_name: str) -> Tuple[bool, str]:
    code, out, err = _run_hidden(["sc", "start", service_name], timeout=12)
    if code == 0 or "1056" in out or "already running" in out.lower():
        return True, f"Servizio {service_name} avviato."
    if "5" in out or "access is denied" in (out + err).lower() or "accesso negato" in (out + err).lower():
        return False, f"Permesso negato su {service_name} (riavvia come Amministratore)."
    return False, f"Impossibile avviare {service_name}: {(err or out).strip()}"


def set_service_disabled(service_name: str, disable: bool) -> Tuple[bool, str]:
    """Disable (Start=4 + stop) or restore to Manual/Auto a safe service (with automatic backup)."""
    backup_service_start_type(service_name)
    subkey = f"SYSTEM\\CurrentControlSet\\Services\\{service_name}"
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, subkey, 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, "Start", 0, winreg.REG_DWORD, 4 if disable else 3)
    except PermissionError:
        return False, f"Richiede privilegi di Amministratore per modificare {service_name}."
    except OSError as exc:
        return False, f"Errore registro su {service_name}: {exc}"

    if disable:
        _run_hidden(["sc", "stop", service_name], timeout=10)
        return True, f"Servizio {service_name} fermato e disattivato (backup salvato)."
    else:
        _run_hidden(["sc", "start", service_name], timeout=10)
        return True, f"Servizio {service_name} riabilitato."
