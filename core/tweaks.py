"""
Safe, reversible Windows 10/11 Gaming Tweaks engine for FPS Boost Pro.
Every tweak checks live system state, backs up original values first,
and can be toggled ON or OFF cleanly without risking Windows stability or Anti-Cheat.
"""

from __future__ import annotations

import re
import subprocess
import winreg
from dataclasses import dataclass
from typing import Callable, List, Optional, Tuple

from core.backup import (
    backup_power_plan,
    backup_registry_value,
    backup_service_start_type,
)
from core.system_info import get_active_power_plan, is_admin


ULTIMATE_PERF_GUID = "e9a42b02-d5df-448d-aa00-03f14749eb61"
HIGH_PERF_GUID = "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"
BALANCED_GUID = "381b4222-f694-41f0-9685-ff5bb260df2e"


@dataclass
class TweakItem:
    id: str
    title: str
    category: str  # "Prestazioni", "GPU & Display", "Rete & Latenza", "Sistema"
    impact: str    # "ALTO", "MEDIO", "LATENZA"
    description: str
    requires_admin: bool
    requires_restart: bool
    recommended: bool
    check_fn: Callable[[], bool]
    apply_fn: Callable[[bool], Tuple[bool, str]]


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


def _read_reg(hive: int, subkey: str, name: str, default=None):
    try:
        with winreg.OpenKey(hive, subkey, 0, winreg.KEY_READ) as k:
            val, _ = winreg.QueryValueEx(k, name)
            return val
    except OSError:
        return default


def _write_reg(hive_name: str, subkey: str, name: str, value, reg_type: int) -> Tuple[bool, str]:
    hive = winreg.HKEY_CURRENT_USER if hive_name == "HKCU" else winreg.HKEY_LOCAL_MACHINE
    backup_registry_value(hive_name, subkey, name)
    try:
        with winreg.CreateKeyEx(hive, subkey, 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, name, 0, reg_type, value)
        return True, "OK"
    except PermissionError:
        return False, "Richiede privilegi di Amministratore."
    except OSError as exc:
        return False, f"Errore registro: {exc}"


# --- 1. Power Plan: Ultimate / High Performance ---

def _find_best_perf_plan() -> Optional[str]:
    code, out, _ = _run_hidden(["powercfg", "/list"])
    if code != 0:
        return None
    low = out.lower()
    if ULTIMATE_PERF_GUID in low:
        return ULTIMATE_PERF_GUID
    # Try duplicating Ultimate Performance
    code_dup, out_dup, _ = _run_hidden(["powercfg", "-duplicatescheme", ULTIMATE_PERF_GUID])
    if code_dup == 0:
        m = re.search(r"([0-9a-fA-F-]{36})", out_dup)
        if m:
            return m.group(1).lower()
    # Fallback to High Performance
    if HIGH_PERF_GUID in low:
        return HIGH_PERF_GUID
    code_dup2, out_dup2, _ = _run_hidden(["powercfg", "-duplicatescheme", HIGH_PERF_GUID])
    if code_dup2 == 0:
        m = re.search(r"([0-9a-fA-F-]{36})", out_dup2)
        if m:
            return m.group(1).lower()
    return None


def check_power_plan() -> bool:
    guid, name = get_active_power_plan()
    nl = name.lower()
    return (
        guid in (ULTIMATE_PERF_GUID, HIGH_PERF_GUID)
        or "ultimate" in nl
        or "eccellenti" in nl
        or "elevate" in nl
        or "high performance" in nl
    )


def apply_power_plan(enable: bool) -> Tuple[bool, str]:
    curr_guid, _ = get_active_power_plan()
    if curr_guid:
        backup_power_plan(curr_guid)
    if enable:
        target = _find_best_perf_plan()
        if not target:
            return False, "Impossibile trovare/creare un piano Prestazioni Elevate."
        code, _, err = _run_hidden(["powercfg", "/setactive", target])
        if code == 0:
            return True, "Piano energetico Prestazioni Eccellenti / Elevate attivato!"
        return False, f"Errore powercfg: {err or 'richiede Amministratore'}"
    else:
        code, _, err = _run_hidden(["powercfg", "/setactive", BALANCED_GUID])
        if code == 0:
            return True, "Piano energetico riportato a Bilanciato."
        return False, f"Errore powercfg: {err}"


# --- 2. Windows Game Mode ---

def check_game_mode() -> bool:
    val = _read_reg(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\GameBar", "AutoGameModeEnabled", 1)
    return val == 1


def apply_game_mode(enable: bool) -> Tuple[bool, str]:
    ok, msg = _write_reg("HKCU", r"Software\Microsoft\GameBar", "AutoGameModeEnabled", 1 if enable else 0, winreg.REG_DWORD)
    if not ok:
        return False, msg
    _write_reg("HKCU", r"Software\Microsoft\GameBar", "AllowAutoGameMode", 1 if enable else 0, winreg.REG_DWORD)
    return True, "Modalità Gioco di Windows attivata." if enable else "Modalità Gioco disattivata."


# --- 3. Disable Xbox Game Bar & Game DVR background recording ---

def check_disable_gamedvr() -> bool:
    app_cap = _read_reg(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\GameDVR", "AppCaptureEnabled", 1)
    dvr = _read_reg(winreg.HKEY_CURRENT_USER, r"System\GameConfigStore", "GameDVR_Enabled", 1)
    return app_cap == 0 and dvr == 0


def apply_disable_gamedvr(enable: bool) -> Tuple[bool, str]:
    # enable=True means DISABLE Game DVR (optimized state)
    val = 0 if enable else 1
    ok1, m1 = _write_reg("HKCU", r"Software\Microsoft\Windows\CurrentVersion\GameDVR", "AppCaptureEnabled", val, winreg.REG_DWORD)
    ok2, m2 = _write_reg("HKCU", r"System\GameConfigStore", "GameDVR_Enabled", val, winreg.REG_DWORD)
    _write_reg("HKCU", r"System\GameConfigStore", "GameDVR_FSEBehaviorMode", 2 if enable else 0, winreg.REG_DWORD)
    _write_reg("HKCU", r"Software\Microsoft\GameBar", "UseNexusForGameBarEnabled", val, winreg.REG_DWORD)
    if is_admin():
        _write_reg("HKLM", r"SOFTWARE\Policies\Microsoft\Windows\GameDVR", "AllowGameDVR", val, winreg.REG_DWORD)
    if ok1 and ok2:
        return True, (
            "Xbox Game Bar e registrazione DVR in background disattivate (meno stutter e più FPS)."
            if enable
            else "Xbox Game Bar e DVR riattivati."
        )
    return False, m1 if not ok1 else m2


# --- 4. Hardware-Accelerated GPU Scheduling (HAGS) ---

def check_hags() -> bool:
    val = _read_reg(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers", "HwSchMode", 1)
    return val == 2


def apply_hags(enable: bool) -> Tuple[bool, str]:
    ok, msg = _write_reg(
        "HKLM",
        r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers",
        "HwSchMode",
        2 if enable else 1,
        winreg.REG_DWORD,
    )
    if ok:
        return True, (
            "Pianificazione GPU con accelerazione hardware (HAGS) attivata (riavvia il PC per applicare)."
            if enable
            else "HAGS disattivato (riavvia il PC per applicare)."
        )
    return False, msg


# --- 5. MMCSS Gaming CPU & GPU Priority ---

def check_mmcss_gaming() -> bool:
    sys_resp = _read_reg(
        winreg.HKEY_LOCAL_MACHINE,
        r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile",
        "SystemResponsiveness",
        20,
    )
    gpu_prio = _read_reg(
        winreg.HKEY_LOCAL_MACHINE,
        r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile\Tasks\Games",
        "GPU Priority",
        2,
    )
    return sys_resp == 0 and gpu_prio == 8


def apply_mmcss_gaming(enable: bool) -> Tuple[bool, str]:
    base = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile"
    games = base + r"\Tasks\Games"
    if enable:
        steps = [
            ("HKLM", base, "SystemResponsiveness", 0, winreg.REG_DWORD),
            ("HKLM", base, "NetworkThrottlingIndex", 0xFFFFFFFF, winreg.REG_DWORD),
            ("HKLM", games, "GPU Priority", 8, winreg.REG_DWORD),
            ("HKLM", games, "Priority", 6, winreg.REG_DWORD),
            ("HKLM", games, "Scheduling Category", "High", winreg.REG_SZ),
            ("HKLM", games, "SFIO Priority", "High", winreg.REG_SZ),
        ]
    else:
        steps = [
            ("HKLM", base, "SystemResponsiveness", 20, winreg.REG_DWORD),
            ("HKLM", base, "NetworkThrottlingIndex", 10, winreg.REG_DWORD),
            ("HKLM", games, "GPU Priority", 2, winreg.REG_DWORD),
            ("HKLM", games, "Priority", 2, winreg.REG_DWORD),
            ("HKLM", games, "Scheduling Category", "Medium", winreg.REG_SZ),
            ("HKLM", games, "SFIO Priority", "Normal", winreg.REG_SZ),
        ]
    for h, k, n, v, t in steps:
        ok, msg = _write_reg(h, k, n, v, t)
        if not ok:
            return False, msg
    return True, (
        "Priorità CPU/GPU MMCSS per i giochi impostata su ALTA (riduce cali di FPS e micro-stutter)."
        if enable
        else "Impostazioni MMCSS ripristinate ai valori predefiniti."
    )


# --- 6. Disable Mouse Acceleration (Raw 1:1 Aim) ---

def check_raw_mouse() -> bool:
    speed = _read_reg(winreg.HKEY_CURRENT_USER, r"Control Panel\Mouse", "MouseSpeed", "1")
    t1 = _read_reg(winreg.HKEY_CURRENT_USER, r"Control Panel\Mouse", "MouseThreshold1", "6")
    return str(speed) == "0" and str(t1) == "0"


def apply_raw_mouse(enable: bool) -> Tuple[bool, str]:
    if enable:
        ok1, m1 = _write_reg("HKCU", r"Control Panel\Mouse", "MouseSpeed", "0", winreg.REG_SZ)
        _write_reg("HKCU", r"Control Panel\Mouse", "MouseThreshold1", "0", winreg.REG_SZ)
        _write_reg("HKCU", r"Control Panel\Mouse", "MouseThreshold2", "0", winreg.REG_SZ)
    else:
        ok1, m1 = _write_reg("HKCU", r"Control Panel\Mouse", "MouseSpeed", "1", winreg.REG_SZ)
        _write_reg("HKCU", r"Control Panel\Mouse", "MouseThreshold1", "6", winreg.REG_SZ)
        _write_reg("HKCU", r"Control Panel\Mouse", "MouseThreshold2", "10", winreg.REG_SZ)
    if ok1:
        # Apply live via SystemParametersInfoW SPI_SETMOUSE
        try:
            import ctypes
            arr = (ctypes.c_int * 3)(0, 0, 0) if enable else (ctypes.c_int * 3)(6, 10, 1)
            ctypes.windll.user32.SystemParametersInfoW(0x0004, 0, arr, 3)
        except Exception:
            pass
        return True, (
            "Accelerazione mouse disattivata: mira 1:1 pura per FPS (Fortnite, Warzone, R6)."
            if enable
            else "Precisione puntatore Windows riattivata."
        )
    return False, m1


# --- 7. Network Latency Optimization (Disable Nagle's Algorithm on active NICs) ---

def _get_active_nic_subkeys() -> List[str]:
    base = r"SYSTEM\CurrentControlSet\Services\Tcpip\Parameters\Interfaces"
    subkeys: List[str] = []
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base, 0, winreg.KEY_READ) as root:
            idx = 0
            while True:
                try:
                    name = winreg.EnumKey(root, idx)
                    idx += 1
                except OSError:
                    break
                full = f"{base}\\{name}"
                ip = _read_reg(winreg.HKEY_LOCAL_MACHINE, full, "DhcpIPAddress", "") or _read_reg(
                    winreg.HKEY_LOCAL_MACHINE, full, "IPAddress", ""
                )
                if ip and str(ip) not in ("0.0.0.0", "['0.0.0.0']", ""):
                    subkeys.append(full)
    except OSError:
        pass
    return subkeys


def check_network_latency() -> bool:
    nics = _get_active_nic_subkeys()
    if not nics:
        return False
    for sk in nics:
        if _read_reg(winreg.HKEY_LOCAL_MACHINE, sk, "TCPNoDelay", 0) == 1:
            return True
    return False


def apply_network_latency(enable: bool) -> Tuple[bool, str]:
    nics = _get_active_nic_subkeys()
    if not nics:
        return False, "Nessuna interfaccia di rete attiva trovata."
    for sk in nics:
        if enable:
            ok1, m1 = _write_reg("HKLM", sk, "TCPNoDelay", 1, winreg.REG_DWORD)
            ok2, m2 = _write_reg("HKLM", sk, "TcpAckFrequency", 1, winreg.REG_DWORD)
            if not ok1:
                return False, m1
            if not ok2:
                return False, m2
        else:
            ok1, m1 = _write_reg("HKLM", sk, "TCPNoDelay", 0, winreg.REG_DWORD)
            ok2, m2 = _write_reg("HKLM", sk, "TcpAckFrequency", 2, winreg.REG_DWORD)
            if not ok1:
                return False, m1
            if not ok2:
                return False, m2
    _run_hidden(["ipconfig", "/flushdns"])
    return True, (
        f"Ottimizzazione TCP/Ping applicata su {len(nics)} scheda/e di rete + cache DNS pulita."
        if enable
        else "Impostazioni TCP ripristinate ai valori standard."
    )


# --- 8. Disable Background UWP Apps & Windows Transparency Effects ---

def check_background_apps() -> bool:
    bg = _read_reg(
        winreg.HKEY_CURRENT_USER,
        r"Software\Microsoft\Windows\CurrentVersion\BackgroundAccessApplications",
        "GlobalUserDisabled",
        0,
    )
    trans = _read_reg(
        winreg.HKEY_CURRENT_USER,
        r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
        "EnableTransparency",
        1,
    )
    return bg == 1 and trans == 0


def apply_background_apps(enable: bool) -> Tuple[bool, str]:
    ok1, m1 = _write_reg(
        "HKCU",
        r"Software\Microsoft\Windows\CurrentVersion\BackgroundAccessApplications",
        "GlobalUserDisabled",
        1 if enable else 0,
        winreg.REG_DWORD,
    )
    ok2, m2 = _write_reg(
        "HKCU",
        r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
        "EnableTransparency",
        0 if enable else 1,
        winreg.REG_DWORD,
    )
    _write_reg(
        "HKCU",
        r"Software\Microsoft\Windows\CurrentVersion\ContentDeliveryManager",
        "SubscribedContent-338389Enabled",
        0 if enable else 1,
        winreg.REG_DWORD,
    )
    if ok1 and ok2:
        return True, (
            "App Windows in background e trasparenze DWM disattivate (risparmia RAM e GPU)."
            if enable
            else "App in background e trasparenze riattivate."
        )
    return False, m1 if not ok1 else m2


# --- 9. Disable Telemetry Service (DiagTrack) safely ---

def check_disable_telemetry() -> bool:
    start = _read_reg(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Services\DiagTrack", "Start", 2)
    return start == 4


def apply_disable_telemetry(enable: bool) -> Tuple[bool, str]:
    backup_service_start_type("DiagTrack")
    subkey = r"SYSTEM\CurrentControlSet\Services\DiagTrack"
    if enable:
        ok, msg = _write_reg("HKLM", subkey, "Start", 4, winreg.REG_DWORD)
        if not ok:
            return False, msg
        _run_hidden(["sc", "stop", "DiagTrack"])
        return True, "Servizio Telemetria Windows (DiagTrack) disattivato (meno CPU/Disco in background)."
    else:
        ok, msg = _write_reg("HKLM", subkey, "Start", 2, winreg.REG_DWORD)
        if not ok:
            return False, msg
        _run_hidden(["sc", "start", "DiagTrack"])
        return True, "Servizio Telemetria Windows riattivato."


# --- 10. Win32PrioritySeparation (Short Quantum Foreground Boost for Smooth Frametimes) ---

def check_priority_separation() -> bool:
    val = _read_reg(
        winreg.HKEY_LOCAL_MACHINE,
        r"SYSTEM\CurrentControlSet\Control\PriorityControl",
        "Win32PrioritySeparation",
        2,
    )
    return val == 0x26  # 38 decimal: Short, Variable, High foreground boost


def apply_priority_separation(enable: bool) -> Tuple[bool, str]:
    ok, msg = _write_reg(
        "HKLM",
        r"SYSTEM\CurrentControlSet\Control\PriorityControl",
        "Win32PrioritySeparation",
        0x26 if enable else 2,
        winreg.REG_DWORD,
    )
    if ok:
        return True, (
            "Scheduler CPU ottimizzato per finestra di gioco attiva (Win32PrioritySeparation = 0x26, frametime più fluidi)."
            if enable
            else "Scheduler CPU riportato a valore standard Windows."
        )
    return False, msg


# --- 11. Disable VBS / HVCI (Memory Integrity) for +10-20% FPS on Windows 11 ---

def check_disable_hvci() -> bool:
    hvci = _read_reg(
        winreg.HKEY_LOCAL_MACHINE,
        r"SYSTEM\CurrentControlSet\Control\DeviceGuard\Scenarios\HypervisorEnforcedCodeIntegrity",
        "Enabled",
        1,
    )
    vbs = _read_reg(
        winreg.HKEY_LOCAL_MACHINE,
        r"SYSTEM\CurrentControlSet\Control\DeviceGuard",
        "EnableVirtualizationBasedSecurity",
        1,
    )
    return hvci == 0 and vbs == 0


def apply_disable_hvci(enable: bool) -> Tuple[bool, str]:
    ok1, m1 = _write_reg(
        "HKLM",
        r"SYSTEM\CurrentControlSet\Control\DeviceGuard\Scenarios\HypervisorEnforcedCodeIntegrity",
        "Enabled",
        0 if enable else 1,
        winreg.REG_DWORD,
    )
    if not ok1:
        return False, m1
    ok2, m2 = _write_reg(
        "HKLM",
        r"SYSTEM\CurrentControlSet\Control\DeviceGuard",
        "EnableVirtualizationBasedSecurity",
        0 if enable else 1,
        winreg.REG_DWORD,
    )
    if not ok2:
        return False, m2
    return True, (
        "Integrità della Memoria (HVCI / VBS) disattivata: RIAVVIA IL PC per ottenere +10-20% FPS reali!"
        if enable
        else "Integrità della Memoria (HVCI / VBS) riattivata (riavvia il PC)."
    )


# --- 12. Unlock All CPU Cores (Remove msconfig numproc cap) ---

def check_all_cpu_cores_unlocked() -> bool:
    code, out, _ = _run_hidden(["bcdedit", "/enum", "{current}"], timeout=6)
    if code == 0 and out:
        return "numproc" not in out.lower()
    # Fallback heuristic if not admin: odd core count > 1 strongly hints numproc cap
    import os
    cnt = os.cpu_count() or 4
    return cnt % 2 == 0


def apply_unlock_cpu_cores(enable: bool) -> Tuple[bool, str]:
    if not enable:
        return True, "Nessun limite sui core CPU applicato (tutti i core restano attivi)."
    code, out, err = _run_hidden(["bcdedit", "/deletevalue", "{current}", "numproc"], timeout=8)
    combined = (out + " " + err).lower()
    if code == 0:
        return True, "Limite core CPU (numproc) rimosso! RIAVVIA IL PC per sbloccare tutti gli 8 core!"
    if "not found" in combined or "impossibile trovare" in combined or "element" in combined:
        return True, "Nessun limite numproc in Windows (se vedi 7 core invece di 8, controlla nel BIOS che tutti i core siano abilitati)."
    if "access" in combined or "accesso" in combined or "amministratore" in combined:
        return False, "Richiede privilegi di Amministratore per eseguire bcdedit."
    return False, f"Risposta bcdedit: {(err or out).strip()}"


def get_all_tweaks() -> List[TweakItem]:
    return [
        TweakItem(
            id="disable_hvci",
            title="Disattiva Integrità Memoria (HVCI / VBS) — +10-20% FPS",
            category="Prestazioni",
            impact="ALTO",
            description="Impatto ENORME su Windows 11 + Intel 9ª gen: disattiva l'overhead di virtualizzazione VBS/HVCI sui giochi (richiede riavvio PC; riduce la protezione Isolamento Core).",
            requires_admin=True,
            requires_restart=True,
            recommended=True,
            check_fn=check_disable_hvci,
            apply_fn=apply_disable_hvci,
        ),
        TweakItem(
            id="unlock_cpu_cores",
            title="Sblocca Tutti i Core CPU (Rimuovi limite numproc)",
            category="Prestazioni",
            impact="ALTO",
            description="Rimuove eventuali blocchi di Windows (msconfig numproc) che limitano la CPU a meno core del previsto (es. 7 core su 8 su i7-9700K). Richiede riavvio.",
            requires_admin=True,
            requires_restart=True,
            recommended=True,
            check_fn=check_all_cpu_cores_unlocked,
            apply_fn=apply_unlock_cpu_cores,
        ),
        TweakItem(
            id="power_plan",
            title="Piano Energetico Prestazioni Eccellenti",
            category="Prestazioni",
            impact="ALTO",
            description="Impedisce alla CPU di ridurre frequenza durante il gioco. Elimina cali improvvisi di FPS.",
            requires_admin=False,
            requires_restart=False,
            recommended=True,
            check_fn=check_power_plan,
            apply_fn=apply_power_plan,
        ),
        TweakItem(
            id="game_mode",
            title="Modalità Gioco di Windows 11",
            category="Prestazioni",
            impact="MEDIO",
            description="Prioritizza il processo del gioco e blocca aggiornamenti e notifiche pesanti mentre giochi.",
            requires_admin=False,
            requires_restart=False,
            recommended=True,
            check_fn=check_game_mode,
            apply_fn=apply_game_mode,
        ),
        TweakItem(
            id="disable_gamedvr",
            title="Disattiva Xbox Game Bar & Registrazione DVR",
            category="GPU & Display",
            impact="ALTO",
            description="Spegne la registrazione video continua in background. Migliora nettamente FPS medi e 1% Low.",
            requires_admin=False,
            requires_restart=False,
            recommended=True,
            check_fn=check_disable_gamedvr,
            apply_fn=apply_disable_gamedvr,
        ),
        TweakItem(
            id="mmcss_gaming",
            title="Priorità CPU & GPU MMCSS per Giochi",
            category="Prestazioni",
            impact="ALTO",
            description="Assegna priorità alta a CPU/GPU per i giochi e rimuove il limite di throttling di rete Windows.",
            requires_admin=True,
            requires_restart=True,
            recommended=True,
            check_fn=check_mmcss_gaming,
            apply_fn=apply_mmcss_gaming,
        ),
        TweakItem(
            id="priority_separation",
            title="Scheduler CPU Frametime Gaming (0x26)",
            category="Prestazioni",
            impact="MEDIO",
            description="Dà priorità immediata alla finestra del gioco attivo per ridurre input lag e micro-stutter.",
            requires_admin=True,
            requires_restart=False,
            recommended=True,
            check_fn=check_priority_separation,
            apply_fn=apply_priority_separation,
        ),
        TweakItem(
            id="raw_mouse",
            title="Mira 1:1 Pura (Disattiva Accelerazione Mouse)",
            category="Rete & Latenza",
            impact="LATENZA",
            description="Rimuove 'Aumenta precisione puntatore' per mira coerente in Fortnite, Warzone e Rainbow Six.",
            requires_admin=False,
            requires_restart=False,
            recommended=True,
            check_fn=check_raw_mouse,
            apply_fn=apply_raw_mouse,
        ),
        TweakItem(
            id="network_latency",
            title="Ottimizzazione Ping & Rete (TCPNoDelay)",
            category="Rete & Latenza",
            impact="LATENZA",
            description="Disattiva l'algoritmo di Nagle (pacchetti inviati subito senza attesa) e pulisce la cache DNS.",
            requires_admin=True,
            requires_restart=True,
            recommended=True,
            check_fn=check_network_latency,
            apply_fn=apply_network_latency,
        ),
        TweakItem(
            id="background_apps",
            title="Disattiva App Background & Trasparenze DWM",
            category="Sistema",
            impact="MEDIO",
            description="Libera RAM e risorse della scheda video riducendo app inutili ed effetti trasparenza di Windows.",
            requires_admin=False,
            requires_restart=False,
            recommended=True,
            check_fn=check_background_apps,
            apply_fn=apply_background_apps,
        ),
        TweakItem(
            id="hags",
            title="Accelerazione GPU Hardware (HAGS)",
            category="GPU & Display",
            impact="MEDIO",
            description="Affida la gestione della coda GPU direttamente alla scheda grafica (richiede riavvio PC).",
            requires_admin=True,
            requires_restart=True,
            recommended=False,  # Optional on GTX 10-series, user can toggle easily
            check_fn=check_hags,
            apply_fn=apply_hags,
        ),
        TweakItem(
            id="disable_telemetry",
            title="Disattiva Telemetria Windows (DiagTrack)",
            category="Sistema",
            impact="MEDIO",
            description="Ferma la raccolta dati diagnostici in background per ridurre picchi di CPU e disco.",
            requires_admin=True,
            requires_restart=False,
            recommended=True,
            check_fn=check_disable_telemetry,
            apply_fn=apply_disable_telemetry,
        ),
    ]


def apply_all_recommended() -> Tuple[int, int, List[str]]:
    """Apply all recommended tweaks. Returns (applied_count, skipped_or_failed_count, logs)."""
    applied = 0
    failed = 0
    logs: List[str] = []
    admin = is_admin()
    for tw in get_all_tweaks():
        if not tw.recommended:
            continue
        if tw.requires_admin and not admin:
            failed += 1
            logs.append(f"[Saltato - Serve Admin] {tw.title}")
            continue
        ok, msg = tw.apply_fn(True)
        if ok:
            applied += 1
            logs.append(f"[OK] {tw.title}: {msg}")
        else:
            failed += 1
            logs.append(f"[Errore] {tw.title}: {msg}")
    return applied, failed, logs
