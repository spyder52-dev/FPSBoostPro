r"""
Zero-Visual-Loss Game Profiles for FPS Boost Pro.
Supports Fortnite, Call of Duty: Warzone, Rainbow Six Siege, Minecraft, and custom games.

IMPORTANT GUARANTEE:
- NEVER modifies, lowers, or touches any in-game graphical settings, resolution, shadows,
  textures, or visual quality config files.
- Only applies OS-level performance registrations:
  1. Registers game executables on Windows High Performance GPU (DirectX\UserGpuPreferences).
  2. Links games to the Live Process & Service Booster so background bloat is suspended
     automatically during gameplay.
  3. Provides optional Minecraft JVM Garbage Collector arguments (zero visual change,
     eliminates Java RAM lag spikes).
- 100% safe for EasyAntiCheat, BattlEye, RICOCHET, and Vanguard.
"""

from __future__ import annotations

import glob
import os
import winreg
from dataclasses import dataclass
from pathlib import Path
from typing import List, Tuple

from core.backup import backup_registry_value
from core.system_info import SystemSpecs


@dataclass
class GameProfileStatus:
    game_id: str
    name: str
    subtitle: str
    anti_cheat: str
    exe_paths: List[Path]
    tracked_exes: List[str]
    installed: bool
    summary_changes: List[str]
    extra_tip: str


def _env_path(var: str, *parts: str) -> Path:
    base = os.environ.get(var, "")
    return Path(base, *parts) if base else Path(*parts)


def register_high_perf_gpu(exe_path: Path) -> Tuple[bool, str]:
    """Tell Windows Graphics Settings to always run this game on the High Performance GPU."""
    subkey = r"Software\Microsoft\DirectX\UserGpuPreferences"
    exe_str = str(exe_path.resolve())
    backup_registry_value("HKCU", subkey, exe_str)
    try:
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, subkey, 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, exe_str, 0, winreg.REG_SZ, "GpuPreference=2;")
        return True, f"GPU Alte Prestazioni assegnata a {exe_path.name} (grafica in-game intatta)."
    except OSError as exc:
        return False, f"Errore registrazione GPU: {exc}"


def _find_common_exes(patterns: List[str]) -> List[Path]:
    found: List[Path] = []
    seen = set()
    for d in ("C:", "D:", "E:", "F:"):
        if not Path(d + "\\").exists():
            continue
        for rel in patterns:
            full = Path(d + "\\" + rel)
            if full.exists():
                key = str(full).lower()
                if key not in seen:
                    seen.add(key)
                    found.append(full)
    return found


def get_minecraft_jvm_args(specs: SystemSpecs) -> str:
    """Compute tuned G1GC JVM arguments based on installed RAM (zero visual changes)."""
    if specs.ram_total_gb >= 24:
        alloc = 8
    elif specs.ram_total_gb >= 14:
        alloc = 6
    elif specs.ram_total_gb >= 7:
        alloc = 4
    else:
        alloc = 2
    return (
        f"-Xmx{alloc}G -Xms{alloc}G -XX:+UnlockExperimentalVMOptions "
        f"-XX:+UseG1GC -XX:G1NewSizePercent=20 -XX:G1ReservePercent=20 "
        f"-XX:MaxGCPauseMillis=50 -XX:G1HeapRegionSize=32M"
    )


def scan_fortnite() -> GameProfileStatus:
    exes = _find_common_exes([
        r"Program Files\Epic Games\Fortnite\FortniteGame\Binaries\Win64\FortniteClient-Win64-Shipping.exe",
        r"Games\Fortnite\FortniteGame\Binaries\Win64\FortniteClient-Win64-Shipping.exe",
        r"Epic Games\Fortnite\FortniteGame\Binaries\Win64\FortniteClient-Win64-Shipping.exe",
    ])
    return GameProfileStatus(
        game_id="fortnite",
        name="Fortnite",
        subtitle="Qualità Visiva 100% Intatta — Solo Priorità GPU & Sospensione Processi",
        anti_cheat="EasyAntiCheat / BattlEye (100% Sicuro)",
        exe_paths=exes,
        tracked_exes=["fortniteclient-win64-shipping.exe"],
        installed=bool(exes),
        summary_changes=[
            "NESSUNA modifica a risoluzione, texture, ombre o preset grafici di Fortnite",
            "Registra FortniteClient-Win64-Shipping.exe su GPU dedicata Alte Prestazioni",
            "Attiva il Game Booster automatico: sospende browser/updater/servizi inutili appena avvii il gioco",
        ],
        extra_tip="Tieni attivo il Game Booster Live: mentre giochi a Fortnite sospende Chrome, Edge, OneDrive, Widgets e servizi superflui lasciando la grafica identica.",
    )


def scan_warzone(specs: SystemSpecs) -> GameProfileStatus:
    exes = _find_common_exes([
        r"Program Files (x86)\Call of Duty\_retail_\cod.exe",
        r"Program Files (x86)\Steam\steamapps\common\Call of Duty HQ\cod.exe",
        r"Games\Call of Duty\_retail_\cod.exe",
    ])
    return GameProfileStatus(
        game_id="warzone",
        name="Call of Duty: Warzone",
        subtitle="Qualità Visiva 100% Intatta — Liberazione RAM & Processi Background",
        anti_cheat="RICOCHET Anti-Cheat (100% Sicuro)",
        exe_paths=exes,
        tracked_exes=["cod.exe", "modernwarfare.exe"],
        installed=bool(exes),
        summary_changes=[
            "NESSUNA modifica ai file grafici o alla qualità visiva di Warzone",
            "Registra cod.exe su GPU dedicata Alte Prestazioni",
            "Sospende app pesanti e servizi disco (SysMain/WSearch) per evitare cali di FPS su RAM da "
            f"{specs.ram_total_gb} GB",
        ],
        extra_tip="Warzone usa molta RAM e CPU: sospendere browser, overlay e servizi Windows inutili aumenta gli FPS stabili senza toccare la grafica.",
    )


def scan_r6() -> GameProfileStatus:
    exes = _find_common_exes([
        r"Program Files (x86)\Ubisoft\Ubisoft Game Launcher\games\Tom Clancy's Rainbow Six Siege\RainbowSix.exe",
        r"Program Files (x86)\Ubisoft\Ubisoft Game Launcher\games\Tom Clancy's Rainbow Six Siege\RainbowSix_DX12.exe",
        r"Program Files (x86)\Steam\steamapps\common\Tom Clancy's Rainbow Six Siege\RainbowSix.exe",
        r"Program Files (x86)\Steam\steamapps\common\Tom Clancy's Rainbow Six Siege\RainbowSix_DX12.exe",
    ])
    return GameProfileStatus(
        game_id="r6",
        name="Rainbow Six Siege",
        subtitle="Qualità Visiva 100% Intatta — Priorità Sistema & Zero Background Lag",
        anti_cheat="BattlEye (100% Sicuro)",
        exe_paths=exes,
        tracked_exes=["rainbowsix.exe", "rainbowsix_dx12.exe", "rainbowsix_vulkan.exe"],
        installed=bool(exes),
        summary_changes=[
            "NESSUNA modifica a GameSettings.ini o qualità visiva di Rainbow Six Siege",
            "Registra RainbowSix.exe su GPU dedicata Alte Prestazioni",
            "Sospende automaticamente processi e servizi inutili per frametime stabili e latenza minima",
        ],
        extra_tip="Attivando il Game Booster Live, tutte le risorse CPU della tua macchina restano dedicate a Rainbow Six Siege senza toccare le impostazioni video.",
    )


def scan_minecraft(specs: SystemSpecs) -> GameProfileStatus:
    exes = _find_common_exes([
        r"Program Files (x86)\Minecraft Launcher\MinecraftLauncher.exe",
        r"XboxGames\Minecraft Launcher\Content\Minecraft.exe",
    ])
    runtime_glob = glob.glob(
        str(_env_path("LOCALAPPDATA", "Packages", "Microsoft.4297127D64EC6*", "LocalCache", "Local", "runtime", "*", "windows-x64", "*", "bin", "javaw.exe"))
    )
    runtime_glob += glob.glob(
        r"C:\Program Files (x86)\Minecraft Launcher\runtime\*\windows-x64\*\bin\javaw.exe"
    )
    for j in runtime_glob:
        p = Path(j)
        if p.exists():
            exes.append(p)

    return GameProfileStatus(
        game_id="minecraft",
        name="Minecraft (Java & Launcher)",
        subtitle="Qualità Visiva 100% Intatta — GPU Dedicata per Java & Gestione RAM",
        anti_cheat="100% Sicuro",
        exe_paths=exes,
        tracked_exes=["javaw.exe", "minecraft.windows.exe"],
        installed=bool(exes),
        summary_changes=[
            "NESSUNA modifica a options.txt, render distance, particelle o grafica di Minecraft",
            "Registra javaw.exe (runtime di Minecraft) su GPU dedicata Alte Prestazioni",
            f"Fornisce argomenti JVM G1GC su misura ({specs.ram_total_gb} GB RAM) per eliminare micro-lag senza toccare la grafica",
        ],
        extra_tip="Gli argomenti JVM ottimizzano solo come Java gestisce la memoria RAM (Zero impatto sulla qualità visiva).",
    )


def scan_all_games(specs: SystemSpecs) -> List[GameProfileStatus]:
    return [
        scan_fortnite(),
        scan_warzone(specs),
        scan_r6(),
        scan_minecraft(specs),
    ]


def optimize_game_os_only(status: GameProfileStatus) -> Tuple[bool, str]:
    """Apply ONLY OS-level GPU High Performance registration (never edits in-game graphics)."""
    if not status.exe_paths:
        return (
            False,
            f"Eseguibile di {status.name} non trovato nelle cartelle standard. "
            "Usa 'Seleziona file .exe del gioco' in fondo per registrarlo su GPU Alte Prestazioni.",
        )
    logs: List[str] = []
    for exe in status.exe_paths:
        ok, msg = register_high_perf_gpu(exe)
        if ok:
            logs.append(msg)
    if not logs:
        return False, f"Impossibile registrare {status.name} su GPU Alte Prestazioni."
    return True, " | ".join(logs)
