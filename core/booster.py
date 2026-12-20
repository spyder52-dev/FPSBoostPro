"""
Live Game Booster background monitor for FPS Boost Pro.
Detects when a supported (or custom) game launches and automatically:
1. Suspends unnecessary background processes (browsers, updaters, widgets, overlays)
   so they consume 0% CPU without losing open tabs or work.
2. Temporarily stops selected safe Windows background services (SysMain, WSearch, DiagTrack, etc.)
   when running as Administrator.
3. Switches to Ultimate Performance power plan & optimizes RAM working sets.
4. Automatically RESUMES all suspended processes and restarts temporarily stopped services
   the moment the game closes!

Zero impact on in-game visual quality.
"""

from __future__ import annotations

import threading
import time
from typing import Callable, Dict, List, Optional, Set

import psutil

from core.cleaner import optimize_ram_working_sets
from core.processes import (
    PROCESS_RULES,
    SAFE_SERVICES,
    resume_processes_by_pids,
    start_service,
    stop_service_temporarily,
    suspend_processes_by_exe,
)
from core.system_info import get_active_power_plan, is_admin
from core.tweaks import apply_power_plan


DEFAULT_TRACKED_GAMES: Dict[str, str] = {
    "fortniteclient-win64-shipping.exe": "Fortnite",
    "cod.exe": "Call of Duty: Warzone",
    "modernwarfare.exe": "Call of Duty: Warzone",
    "rainbowsix.exe": "Rainbow Six Siege",
    "rainbowsix_dx12.exe": "Rainbow Six Siege (DX12)",
    "rainbowsix_vulkan.exe": "Rainbow Six Siege (Vulkan)",
    "javaw.exe": "Minecraft Java",
    "minecraft.windows.exe": "Minecraft Bedrock",
    "valorant-win64-shipping.exe": "VALORANT",
    "cs2.exe": "Counter-Strike 2",
    "r5apex.exe": "Apex Legends",
    "gta5.exe": "GTA V",
    "rocketleague.exe": "Rocket League",
    "overwatch.exe": "Overwatch 2",
}


class LiveGameBooster:
    def __init__(
        self,
        on_status_change: Optional[Callable[[bool, Optional[str], str], None]] = None,
    ) -> None:
        self.on_status_change = on_status_change
        self.tracked_games: Dict[str, str] = dict(DEFAULT_TRACKED_GAMES)

        # User-configurable process & service lists
        self.target_processes: Set[str] = {r.exe for r in PROCESS_RULES if r.default_selected}
        self.target_services: Set[str] = {s.name for s in SAFE_SERVICES if s.default_selected}

        self.auto_suspend_processes: bool = True
        self.auto_stop_services: bool = True
        self.auto_ram_boost: bool = True
        self.auto_power_plan: bool = True

        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._active_game: Optional[str] = None
        self._previous_power_guid: Optional[str] = None
        self._suspended_pids: List[int] = []
        self._stopped_services: List[str] = []

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def active_game(self) -> Optional[str]:
        return self._active_game

    def add_custom_game(self, exe_name: str, display_name: str) -> None:
        clean = exe_name.strip().lower()
        if not clean.endswith(".exe"):
            clean += ".exe"
        self.tracked_games[clean] = display_name.strip() or clean

    def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        self._notify(True, None, "Game Booster Live attivo: in attesa dell'avvio di un gioco...")

    def stop(self) -> None:
        self._running = False
        if self._active_game:
            self._deactivate_boost()
        self._notify(False, None, "Game Booster Live fermo.")

    def _notify(self, running: bool, game: Optional[str], msg: str) -> None:
        if self.on_status_change:
            try:
                self.on_status_change(running, game, msg)
            except Exception:
                pass

    def _detect_running_game(self) -> Optional[str]:
        for proc in psutil.process_iter(["name"]):
            try:
                name = (proc.info["name"] or "").lower()
                if name in self.tracked_games:
                    return self.tracked_games[name]
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        return None

    def _activate_boost(self, game_name: str) -> None:
        self._active_game = game_name
        notes: List[str] = []

        if self.auto_power_plan:
            guid, _ = get_active_power_plan()
            self._previous_power_guid = guid
            ok, _ = apply_power_plan(True)
            if ok:
                notes.append("Piano Prestazioni Massime")

        if self.auto_suspend_processes and self.target_processes:
            cnt, pids, _ = suspend_processes_by_exe(self.target_processes)
            self._suspended_pids = pids
            if cnt:
                notes.append(f"{cnt} processi inutili sospesi")

        if self.auto_stop_services and self.target_services and is_admin():
            self._stopped_services = []
            for svc in self.target_services:
                try:
                    if psutil.win_service_get(svc).status().lower() == "running":
                        ok, _ = stop_service_temporarily(svc)
                        if ok:
                            self._stopped_services.append(svc)
                except Exception:
                    continue
            if self._stopped_services:
                notes.append(f"{len(self._stopped_services)} servizi Windows in pausa")

        if self.auto_ram_boost:
            freed, _ = optimize_ram_working_sets()
            notes.append(f"RAM +{freed}MB")

        detail = ", ".join(notes) if notes else "Boost attivo"
        self._notify(True, game_name, f"Gioco rilevato: {game_name} — {detail} (grafica intatta)")

    def _deactivate_boost(self) -> None:
        ended_game = self._active_game
        self._active_game = None

        # 1. Resume all suspended processes
        if self._suspended_pids:
            resume_processes_by_pids(self._suspended_pids)
            self._suspended_pids = []

        # 2. Restart temporarily stopped Windows services
        if self._stopped_services:
            for svc in self._stopped_services:
                start_service(svc)
            self._stopped_services = []

        if self._running:
            self._notify(
                True,
                None,
                f"{ended_game} chiuso — processi sospesi e servizi ripristinati. In attesa del prossimo gioco...",
            )

    def _loop(self) -> None:
        while self._running:
            found = self._detect_running_game()
            if found and not self._active_game:
                self._activate_boost(found)
            elif not found and self._active_game:
                self._deactivate_boost()
            for _ in range(30):  # 3 seconds total, responsive to stop()
                if not self._running:
                    break
                time.sleep(0.1)
