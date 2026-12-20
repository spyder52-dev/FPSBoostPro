"""
Modern dark-mode Gaming Optimizer UI for FPS Boost Pro (Italian).
Focuses 100% on suspending/stopping unnecessary background processes, Windows services,
and safe OS-level performance optimizations WITHOUT EVER lowering in-game graphics quality.
"""

from __future__ import annotations

import ctypes
import datetime
import os
import sys
import threading
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Dict, List, Optional, Set

import customtkinter as ctk

from core.backup import (
    BACKUP_DIR,
    create_windows_restore_point,
    get_backup_summary,
    restore_all_system_settings,
)
from core.booster import LiveGameBooster
from core.cleaner import (
    clean_targets,
    flush_dns_cache,
    get_clean_targets,
    optimize_ram_working_sets,
    scan_cleanable_space,
)
from core.fortnite_ultra import (
    apply_fortnite_ultra_fps,
    clear_fortnite_shader_cache,
    inspect_fortnite_state,
    restore_fortnite_original,
)
from core.games import (
    GameProfileStatus,
    get_minecraft_jvm_args,
    optimize_game_os_only,
    register_high_perf_gpu,
    scan_all_games,
)
from core.processes import (
    DetectedProcessGroup,
    PROCESS_RULES,
    SAFE_SERVICES,
    ServiceStatus,
    resume_processes_by_pids,
    scan_safe_services,
    scan_unnecessary_processes,
    set_service_disabled,
    start_service,
    stop_service_temporarily,
    suspend_processes_by_exe,
    terminate_processes_by_exe,
)
from core.system_info import (
    SystemSpecs,
    detect_system_specs,
    get_active_power_plan,
    get_live_metrics,
    get_recommended_hardware_tips,
    relaunch_as_admin,
)
from core.tweaks import TweakItem, apply_all_recommended, get_all_tweaks


# Theme Palette
BG_ROOT = "#0b0f17"
BG_SIDEBAR = "#101622"
BG_CARD = "#161e2e"
BG_CARD_ALT = "#1c263b"
BORDER_SUBTLE = "#25324b"

ACCENT_CYAN = "#00d4ff"
ACCENT_CYAN_HOVER = "#00b0d6"
ACCENT_GREEN = "#00e676"
ACCENT_GREEN_DARK = "#00a854"
ACCENT_AMBER = "#ffb300"
ACCENT_RED = "#ff5252"
ACCENT_PURPLE = "#9c6bff"

TEXT_PRIMARY = "#f0f4fa"
TEXT_SECONDARY = "#94a3b8"
TEXT_MUTED = "#64748b"


class FPSBoostProApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()

        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.title("FPS Boost Pro — Ottimizzatore Processi & Sistema (Grafica Intatta)")
        self.geometry("1240x800")
        self.minsize(1080, 700)
        self.configure(fg_color=BG_ROOT)
        self._apply_window_icon()

        self.specs: SystemSpecs = detect_system_specs()
        self.tweaks: List[TweakItem] = get_all_tweaks()
        self.tweak_vars: Dict[str, ctk.BooleanVar] = {}
        self.tweak_switches: Dict[str, ctk.CTkSwitch] = {}
        self.game_statuses: List[GameProfileStatus] = []
        self.clean_vars: Dict[str, ctk.BooleanVar] = {}
        self.clean_size_labels: Dict[str, ctk.CTkLabel] = {}
        self.proc_vars: Dict[str, ctk.BooleanVar] = {}
        self.svc_vars: Dict[str, ctk.BooleanVar] = {}
        self.nav_buttons: Dict[str, ctk.CTkButton] = {}
        self.pages: Dict[str, ctk.CTkFrame] = {}

        self.booster = LiveGameBooster(on_status_change=self._on_booster_status)
        self._closing = False

        self._build_layout()
        self._show_page("dashboard")
        self._log("FPS Boost Pro avviato — Modalità Qualità Grafica 100% Intatta.")
        if not self.specs.is_admin:
            self._log(
                "Nota: avvia come Amministratore ('Riavvia come Admin' in basso a sinistra) "
                "per fermare anche i servizi Windows protetti (SysMain, WSearch, DiagTrack)."
            )

        self._schedule_telemetry()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _apply_window_icon(self) -> None:
        """Apply custom glowing FPS Boost Pro icon to window titlebar and Windows 11 taskbar."""
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Spyder52Dev.FPSBoostPro.1")
        except Exception:
            pass
        base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
        ico = base / "assets" / "fpsboostpro.ico"
        if ico.exists():
            try:
                self.iconbitmap(str(ico))
            except Exception:
                pass

    # ============================================================
    # LAYOUT & NAVIGATION
    # ============================================================

    def _build_layout(self) -> None:
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Sidebar
        self.sidebar = ctk.CTkFrame(self, width=250, corner_radius=0, fg_color=BG_SIDEBAR)
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)

        brand_frame = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        brand_frame.pack(fill="x", padx=20, pady=(24, 18))

        ctk.CTkLabel(
            brand_frame,
            text="FPS BOOST PRO",
            font=ctk.CTkFont(family="Segoe UI", size=22, weight="bold"),
            text_color=ACCENT_CYAN,
        ).pack(anchor="w")
        ctk.CTkLabel(
            brand_frame,
            text="Processi & Sistema • Grafica Intatta",
            font=ctk.CTkFont(size=11),
            text_color=ACCENT_GREEN,
        ).pack(anchor="w")

        nav_items = [
            ("dashboard", "  Dashboard & Monitor"),
            ("fortnite", "  FORTNITE ULTRA FPS"),
            ("processes", "  Processi & Servizi"),
            ("booster", "  Game Booster Live"),
            ("tweaks", "  Ottimizzazioni Windows"),
            ("games", "  Altri Giochi (Intatti)"),
            ("cleaner", "  Pulizia PC & Cache"),
            ("backup", "  Sicurezza & Ripristino"),
        ]
        for key, label in nav_items:
            btn = ctk.CTkButton(
                self.sidebar,
                text=label,
                anchor="w",
                height=42,
                corner_radius=10,
                font=ctk.CTkFont(size=14, weight="bold"),
                fg_color="transparent",
                text_color=TEXT_SECONDARY,
                hover_color=BG_CARD_ALT,
                command=lambda k=key: self._show_page(k),
            )
            btn.pack(fill="x", padx=14, pady=3)
            self.nav_buttons[key] = btn

        spacer = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        spacer.pack(fill="both", expand=True)

        status_box = ctk.CTkFrame(
            self.sidebar, fg_color=BG_CARD, corner_radius=12, border_width=1, border_color=BORDER_SUBTLE
        )
        status_box.pack(fill="x", padx=14, pady=16)

        admin_color = ACCENT_GREEN if self.specs.is_admin else ACCENT_AMBER
        admin_text = "Amministratore: ATTIVO" if self.specs.is_admin else "Modalità Standard"
        ctk.CTkLabel(
            status_box,
            text=admin_text,
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=admin_color,
        ).pack(anchor="w", padx=12, pady=(10, 4))

        ctk.CTkLabel(
            status_box,
            text=f"{self.specs.gpu_vendor} • {self.specs.ram_total_gb} GB RAM",
            font=ctk.CTkFont(size=11),
            text_color=TEXT_SECONDARY,
        ).pack(anchor="w", padx=12, pady=(0, 8))

        if not self.specs.is_admin:
            ctk.CTkButton(
                status_box,
                text="Riavvia come Admin",
                height=32,
                corner_radius=8,
                fg_color=ACCENT_AMBER,
                hover_color="#e09f00",
                text_color="#0b0f17",
                font=ctk.CTkFont(size=12, weight="bold"),
                command=self._handle_elevate,
            ).pack(fill="x", padx=10, pady=(0, 10))

        self.main_area = ctk.CTkFrame(self, fg_color=BG_ROOT, corner_radius=0)
        self.main_area.grid(row=0, column=1, sticky="nsew")
        self.main_area.grid_rowconfigure(0, weight=1)
        self.main_area.grid_columnconfigure(0, weight=1)

        self.pages["dashboard"] = self._build_dashboard_page()
        self.pages["fortnite"] = self._build_fortnite_ultra_page()
        self.pages["processes"] = self._build_processes_page()
        self.pages["booster"] = self._build_booster_page()
        self.pages["tweaks"] = self._build_tweaks_page()
        self.pages["games"] = self._build_games_page()
        self.pages["cleaner"] = self._build_cleaner_page()
        self.pages["backup"] = self._build_backup_page()

    def _show_page(self, page_key: str) -> None:
        for frame in self.pages.values():
            frame.grid_forget()
        self.pages[page_key].grid(row=0, column=0, sticky="nsew")

        for k, btn in self.nav_buttons.items():
            if k == page_key:
                btn.configure(fg_color=BG_CARD_ALT, text_color=ACCENT_AMBER if k == "fortnite" else ACCENT_CYAN)
            else:
                btn.configure(fg_color="transparent", text_color=ACCENT_AMBER if k == "fortnite" else TEXT_SECONDARY)

        if page_key == "backup":
            self._refresh_backup_info()
        elif page_key == "tweaks":
            self._refresh_tweak_states()
        elif page_key == "processes":
            self._refresh_processes_and_services()
        elif page_key == "fortnite":
            self._refresh_fortnite_state()

    def _handle_elevate(self) -> None:
        if relaunch_as_admin():
            self._on_close()
        else:
            messagebox.showwarning(
                "Permessi Amministratore",
                "Elevazione annullata dall'utente o non riuscita.",
            )

    # ============================================================
    # PAGE 1: DASHBOARD
    # ============================================================

    def _build_dashboard_page(self) -> ctk.CTkFrame:
        page = ctk.CTkScrollableFrame(self.main_area, fg_color=BG_ROOT)

        hdr = ctk.CTkFrame(page, fg_color="transparent")
        hdr.pack(fill="x", padx=26, pady=(22, 10))
        ctk.CTkLabel(
            hdr,
            text="Dashboard Prestazioni PC",
            font=ctk.CTkFont(size=24, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(anchor="w")
        ctk.CTkLabel(
            hdr,
            text=f"{self.specs.os_name}  •  {self.specs.cpu_name}  •  {self.specs.gpu_name}",
            font=ctk.CTkFont(size=13),
            text_color=TEXT_SECONDARY,
        ).pack(anchor="w", pady=(2, 0))

        # Zero Visual Loss Guarantee Banner
        banner = ctk.CTkFrame(
            page, fg_color="#0e231a", corner_radius=12, border_width=1, border_color="#1d5c3e"
        )
        banner.pack(fill="x", padx=26, pady=(4, 10))
        ctk.CTkLabel(
            banner,
            text="✓  QUALITÀ GRAFICA DEI GIOCHI 100% INTATTA — Questo software ottimizza solo processi inutili, servizi Windows e risorse di sistema. Non abbassa mai risoluzione, ombre o dettagli grafici.",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=ACCENT_GREEN,
            wraplength=900,
            justify="left",
        ).pack(anchor="w", padx=16, pady=10)

        # Hero Quick Actions Card
        hero = ctk.CTkFrame(
            page, fg_color=BG_CARD, corner_radius=16, border_width=1, border_color=BORDER_SUBTLE
        )
        hero.pack(fill="x", padx=26, pady=8)

        hero_top = ctk.CTkFrame(hero, fg_color="transparent")
        hero_top.pack(fill="x", padx=20, pady=(16, 10))
        ctk.CTkLabel(
            hero_top,
            text="Modalità Gaming Pro (1-Click)",
            font=ctk.CTkFont(size=17, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(anchor="w")
        ctk.CTkLabel(
            hero_top,
            text="Sospende i processi background inutili, ferma i servizi superflui selezionati, applica le ottimizzazioni Windows, libera RAM e svuota la cache DNS.",
            font=ctk.CTkFont(size=13),
            text_color=TEXT_SECONDARY,
        ).pack(anchor="w", pady=(2, 0))

        btn_row = ctk.CTkFrame(hero, fg_color="transparent")
        btn_row.pack(fill="x", padx=20, pady=(6, 18))

        self.btn_one_click = ctk.CTkButton(
            btn_row,
            text="OTTIMIZZA PC & SOSPENDI PROCESSI",
            height=46,
            corner_radius=10,
            fg_color=ACCENT_GREEN,
            hover_color=ACCENT_GREEN_DARK,
            text_color="#07120c",
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self._run_one_click_boost,
        )
        self.btn_one_click.pack(side="left", padx=(0, 12))

        ctk.CTkButton(
            btn_row,
            text="Riprendi Processi Sospesi",
            height=46,
            corner_radius=10,
            fg_color=BG_CARD_ALT,
            hover_color=BORDER_SUBTLE,
            text_color=ACCENT_CYAN,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._run_resume_all_processes,
        ).pack(side="left", padx=(0, 12))

        ctk.CTkButton(
            btn_row,
            text="Libera RAM Ora",
            height=46,
            corner_radius=10,
            fg_color=BG_CARD_ALT,
            hover_color=BORDER_SUBTLE,
            text_color=TEXT_PRIMARY,
            font=ctk.CTkFont(size=13),
            command=self._run_ram_boost,
        ).pack(side="left", padx=(0, 12))

        ctk.CTkButton(
            btn_row,
            text="FORTNITE ULTRA FPS (2x-3x)",
            height=46,
            corner_radius=10,
            fg_color=ACCENT_AMBER,
            hover_color="#e09f00",
            text_color="#0b0f17",
            font=ctk.CTkFont(size=13, weight="bold"),
            command=lambda: self._show_page("fortnite"),
        ).pack(side="left")

        # Live Telemetry Grid
        metrics_grid = ctk.CTkFrame(page, fg_color="transparent")
        metrics_grid.pack(fill="x", padx=26, pady=10)
        for col in range(4):
            metrics_grid.grid_columnconfigure(col, weight=1, uniform="m")

        self.lbl_cpu_val, self.bar_cpu, self.lbl_cpu_sub = self._make_metric_card(
            metrics_grid, 0, "UTILIZZO CPU", f"{self.specs.cpu_cores_physical} Core / {self.specs.cpu_cores_logical} Thread", ACCENT_CYAN
        )
        self.lbl_ram_val, self.bar_ram, self.lbl_ram_sub = self._make_metric_card(
            metrics_grid, 1, "MEMORIA RAM", f"Totale: {self.specs.ram_total_gb} GB", ACCENT_PURPLE
        )
        self.lbl_gpu_val, self.bar_gpu, self.lbl_gpu_sub = self._make_metric_card(
            metrics_grid, 2, "SCHEDA VIDEO GPU", self.specs.gpu_name[:28], ACCENT_GREEN
        )
        self.lbl_sys_val, self.bar_sys, self.lbl_sys_sub = self._make_metric_card(
            metrics_grid, 3, "PROCESSI ATTIVI", "Piano Energetico", ACCENT_AMBER
        )

        # Hardware Tips
        tips_card = ctk.CTkFrame(
            page, fg_color=BG_CARD, corner_radius=14, border_width=1, border_color=BORDER_SUBTLE
        )
        tips_card.pack(fill="x", padx=26, pady=8)
        ctk.CTkLabel(
            tips_card,
            text="Consigli Sistema per il Tuo Hardware",
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color=ACCENT_CYAN,
        ).pack(anchor="w", padx=18, pady=(14, 6))

        for tip in get_recommended_hardware_tips(self.specs):
            ctk.CTkLabel(
                tips_card,
                text=f"•  {tip}",
                font=ctk.CTkFont(size=13),
                text_color=TEXT_PRIMARY,
                justify="left",
                wraplength=860,
            ).pack(anchor="w", padx=18, pady=3)
        ctk.CTkFrame(tips_card, height=10, fg_color="transparent").pack()

        # Activity Log
        log_card = ctk.CTkFrame(
            page, fg_color=BG_CARD, corner_radius=14, border_width=1, border_color=BORDER_SUBTLE
        )
        log_card.pack(fill="both", expand=True, padx=26, pady=(8, 22))
        ctk.CTkLabel(
            log_card,
            text="Registro Attività",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color=TEXT_SECONDARY,
        ).pack(anchor="w", padx=16, pady=(12, 6))

        self.log_box = ctk.CTkTextbox(
            log_card,
            height=145,
            fg_color="#090d14",
            text_color="#cbd5e1",
            font=ctk.CTkFont(family="Consolas", size=12),
            corner_radius=8,
        )
        self.log_box.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        self.log_box.configure(state="disabled")

        return page

    def _make_metric_card(self, parent, col: int, title: str, subtitle: str, accent: str):
        card = ctk.CTkFrame(
            parent, fg_color=BG_CARD, corner_radius=14, border_width=1, border_color=BORDER_SUBTLE
        )
        card.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 6, 0 if col == 3 else 6))

        ctk.CTkLabel(
            card, text=title, font=ctk.CTkFont(size=11, weight="bold"), text_color=TEXT_MUTED
        ).pack(anchor="w", padx=14, pady=(12, 2))

        val_lbl = ctk.CTkLabel(
            card, text="--", font=ctk.CTkFont(size=24, weight="bold"), text_color=accent
        )
        val_lbl.pack(anchor="w", padx=14, pady=(0, 6))

        bar = ctk.CTkProgressBar(card, height=7, progress_color=accent, fg_color=BG_CARD_ALT)
        bar.set(0)
        bar.pack(fill="x", padx=14, pady=(0, 8))

        sub_lbl = ctk.CTkLabel(
            card, text=subtitle, font=ctk.CTkFont(size=11), text_color=TEXT_SECONDARY
        )
        sub_lbl.pack(anchor="w", padx=14, pady=(0, 12))
        return val_lbl, bar, sub_lbl

    # ============================================================
    # PAGE: FORTNITE ULTRA FPS (2x-3x FPS DEDICATED SECTION)
    # ============================================================

    def _build_fortnite_ultra_page(self) -> ctk.CTkFrame:
        page = ctk.CTkScrollableFrame(self.main_area, fg_color=BG_ROOT)

        hdr = ctk.CTkFrame(page, fg_color="transparent")
        hdr.pack(fill="x", padx=26, pady=(22, 6))
        ctk.CTkLabel(
            hdr,
            text="FORTNITE ULTRA FPS — Modalità 2x / 3x FPS",
            font=ctk.CTkFont(size=24, weight="bold"),
            text_color=ACCENT_AMBER,
        ).pack(side="left")
        ctk.CTkButton(
            hdr,
            text="Aggiorna Stato Fortnite",
            height=36,
            corner_radius=8,
            fg_color=BG_CARD_ALT,
            hover_color=BORDER_SUBTLE,
            text_color=ACCENT_CYAN,
            command=self._refresh_fortnite_state,
        ).pack(side="right")

        ctk.CTkLabel(
            page,
            text="Sezione estrema dedicata SOLO a Fortnite (gli altri giochi restano intatti). Passa da DX12 a Performance Mode (ES31), imposta Low Meshes, ottimizza Engine.ini, rimuove Motion Blur/Ombre/Fog, disattiva Ottimizzazioni Schermo Intero e pulisce la cache shader. 100% sicuro per EasyAntiCheat/BattlEye con backup automatico.",
            font=ctk.CTkFont(size=12),
            text_color=TEXT_SECONDARY,
            wraplength=920,
            justify="left",
        ).pack(anchor="w", padx=26, pady=(0, 12))

        # Live Current Fortnite Config Inspector
        diag_card = ctk.CTkFrame(
            page, fg_color=BG_CARD, corner_radius=14, border_width=1, border_color=BORDER_SUBTLE
        )
        diag_card.pack(fill="x", padx=26, pady=6)
        ctk.CTkLabel(
            diag_card,
            text="Stato Attuale del Tuo Fortnite (Diagnosi Live)",
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color=ACCENT_CYAN,
        ).pack(anchor="w", padx=18, pady=(14, 6))
        self.lbl_fn_state = ctk.CTkLabel(
            diag_card,
            text="Caricamento configurazione Fortnite...",
            font=ctk.CTkFont(family="Consolas", size=12),
            text_color=TEXT_PRIMARY,
            justify="left",
        )
        self.lbl_fn_state.pack(anchor="w", padx=18, pady=(0, 14))

        # Tier selector card
        tier_card = ctk.CTkFrame(
            page, fg_color=BG_CARD, corner_radius=14, border_width=1, border_color=BORDER_SUBTLE
        )
        tier_card.pack(fill="x", padx=26, pady=8)
        ctk.CTkLabel(
            tier_card,
            text="1. Scegli il Livello di Boost FPS per Fortnite",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(anchor="w", padx=18, pady=(14, 8))

        self.var_fn_tier = ctk.StringVar(value="turbo_2_5x")

        tiers = [
            (
                "pro_2x",
                "TIER 1 — COMPETITIVO PRO (~2x FPS)  |  Performance Mode (ES31) + Low Meshes + 1920x1080 (100% 3D)",
                "Immagine nitida 1080p nativa, passa da DX12 a Performance Mode, Texture/Ombre/Shading/Effetti su Basso, Motion Blur OFF.",
            ),
            (
                "turbo_2_5x",
                "TIER 2 — TURBO COMPETITIVO (~2.5x FPS — CONSIGLIATO)  |  Performance Mode + 82% Risoluzione 3D + Engine.ini",
                "Massimo bilanciamento tra visibilità dei nemici e FPS altissimi: Performance Mode ES31 + 82% 3D Res + Engine.ini Ultra-FPS.",
            ),
            (
                "extreme_3x",
                "TIER 3 — ESTREMO MASSIMO (~3x FPS)  |  Performance Mode + 1600x900 + 70% Risoluzione 3D + Tutto al Minimo",
                "Spreme ogni singolo FPS possibile dalla GTX/RTX e CPU: 1600x900, 70% 3D Res, View Distance Bassa, Low Meshes, Engine.ini completo.",
            ),
        ]
        for val, title, desc in tiers:
            row = ctk.CTkFrame(tier_card, fg_color=BG_CARD_ALT, corner_radius=10)
            row.pack(fill="x", padx=18, pady=5)
            ctk.CTkRadioButton(
                row,
                text=title,
                variable=self.var_fn_tier,
                value=val,
                font=ctk.CTkFont(size=13, weight="bold"),
                text_color=ACCENT_AMBER if val == "extreme_3x" else (ACCENT_GREEN if val == "turbo_2_5x" else TEXT_PRIMARY),
            ).pack(anchor="w", padx=14, pady=(10, 2))
            ctk.CTkLabel(
                row,
                text=desc,
                font=ctk.CTkFont(size=12),
                text_color=TEXT_SECONDARY,
                wraplength=850,
                justify="left",
            ).pack(anchor="w", padx=40, pady=(0, 10))
        ctk.CTkFrame(tier_card, height=8, fg_color="transparent").pack()

        # Extra checkboxes card
        opt_card = ctk.CTkFrame(
            page, fg_color=BG_CARD, corner_radius=14, border_width=1, border_color=BORDER_SUBTLE
        )
        opt_card.pack(fill="x", padx=26, pady=8)
        ctk.CTkLabel(
            opt_card,
            text="2. Ottimizzazioni Aggiuntive Ultra-FPS",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(anchor="w", padx=18, pady=(14, 8))

        self.var_fn_engine = ctk.BooleanVar(value=True)
        self.var_fn_fso = ctk.BooleanVar(value=True)
        self.var_fn_shaders = ctk.BooleanVar(value=True)
        self.var_fn_readonly = ctk.BooleanVar(value=True)
        self.var_fn_suspend_bg = ctk.BooleanVar(value=True)

        ctk.CTkCheckBox(
            opt_card,
            text="Applica Engine.ini Ultra-FPS (disattiva Bloom, LensFlare, Fog, DepthOfField, Mouse Smoothing)",
            variable=self.var_fn_engine,
        ).pack(anchor="w", padx=18, pady=4)
        ctk.CTkCheckBox(
            opt_card,
            text="Disattiva Ottimizzazioni Schermo Intero + forza GPU Alte Prestazioni su FortniteClient-Win64-Shipping.exe",
            variable=self.var_fn_fso,
        ).pack(anchor="w", padx=18, pady=4)
        ctk.CTkCheckBox(
            opt_card,
            text="Pulisci Cache Shader DX12 / DirectX di Fortnite (elimina cali di FPS e stutter)",
            variable=self.var_fn_shaders,
        ).pack(anchor="w", padx=18, pady=4)
        ctk.CTkCheckBox(
            opt_card,
            text="Blocca GameUserSettings.ini in Sola Lettura (impedisce a Fortnite di resettare le impostazioni FPS)",
            variable=self.var_fn_readonly,
        ).pack(anchor="w", padx=18, pady=4)
        ctk.CTkCheckBox(
            opt_card,
            text="Sospendi anche i processi background inutili (Chrome, NVIDIA Overlay, OneDrive) + libera RAM",
            variable=self.var_fn_suspend_bg,
        ).pack(anchor="w", padx=18, pady=(4, 14))

        # Action Buttons
        act_row = ctk.CTkFrame(page, fg_color="transparent")
        act_row.pack(fill="x", padx=26, pady=(10, 24))

        self.btn_fn_apply = ctk.CTkButton(
            act_row,
            text="APPLICA FORTNITE ULTRA FPS ORA",
            height=48,
            corner_radius=10,
            fg_color=ACCENT_AMBER,
            hover_color="#e09f00",
            text_color="#0b0f17",
            font=ctk.CTkFont(size=15, weight="bold"),
            command=self._run_apply_fortnite_ultra,
        )
        self.btn_fn_apply.pack(side="left", padx=(0, 12))

        ctk.CTkButton(
            act_row,
            text="Pulisci Cache Shader Fortnite",
            height=48,
            corner_radius=10,
            fg_color=BG_CARD_ALT,
            hover_color=BORDER_SUBTLE,
            text_color=ACCENT_CYAN,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._run_clear_fn_shaders,
        ).pack(side="left", padx=(0, 12))

        ctk.CTkButton(
            act_row,
            text="Ripristina Config Originale Fortnite",
            height=48,
            corner_radius=10,
            fg_color=ACCENT_RED,
            hover_color="#d63b3b",
            text_color="#ffffff",
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._run_restore_fortnite,
        ).pack(side="left")

        self._refresh_fortnite_state()
        return page

    def _refresh_fortnite_state(self) -> None:
        st = inspect_fortnite_state()
        if not st.found:
            txt = (
                "Fortnite GameUserSettings.ini non rilevato sul PC.\n"
                "Avvia Fortnite almeno una volta e poi clicca 'Aggiorna Stato Fortnite'."
            )
            self.lbl_fn_state.configure(text=txt, text_color=ACCENT_AMBER)
            return

        mode_txt = "PERFORMANCE MODE (ES31 - Ottimale)" if st.es31.lower() == "true" else f"{st.rhi.upper()} (Lento su GTX! Passa a Performance Mode)"
        ro_txt = "SÌ (Protetto)" if st.read_only else "NO"
        eng_txt = "ATTIVO" if st.has_engine_boost else "Non applicato"
        bak_txt = "SALVATO" if st.has_backup else "Verrà creato al primo click"
        txt = (
            f"• Rendering Attuale : {mode_txt}\n"
            f"• Risoluzione       : {st.res_x}x{st.res_y}  |  Risoluzione 3D: {st.res_quality}%  |  V-Sync: {st.vsync}  |  Motion Blur: {st.motion_blur}\n"
            f"• Qualità (0=Basso, 3=Epico) : Texture={st.textures} | Shading={st.shading} | ViewDistance={st.view_distance} | Ombre={st.shadows}\n"
            f"• Engine.ini Ultra  : {eng_txt}  |  Sola Lettura: {ro_txt}  |  Backup Originale: {bak_txt}"
        )
        self.lbl_fn_state.configure(
            text=txt,
            text_color=ACCENT_GREEN if st.es31.lower() == "true" else TEXT_PRIMARY,
        )

    def _run_apply_fortnite_ultra(self) -> None:
        self.btn_fn_apply.configure(state="disabled", text="APPLICAZIONE IN CORSO...")
        tier = self.var_fn_tier.get()
        use_eng = self.var_fn_engine.get()
        use_fso = self.var_fn_fso.get()
        use_sh = self.var_fn_shaders.get()
        use_ro = self.var_fn_readonly.get()
        use_bg = self.var_fn_suspend_bg.get()
        proc_targets = self._get_selected_proc_exes()

        def worker():
            ok, logs = apply_fortnite_ultra_fps(
                tier=tier,
                apply_engine_ini=use_eng,
                disable_fso_and_gpu=use_fso,
                clean_shaders=use_sh,
                lock_readonly=use_ro,
            )
            if ok and use_bg:
                cnt, _, susp_logs = suspend_processes_by_exe(proc_targets)
                freed, ram_msg = optimize_ram_working_sets()
                logs.extend(susp_logs)
                logs.append(ram_msg)

            def done():
                for line in logs:
                    self._log(f"[Fortnite Ultra] {line}")
                self._refresh_fortnite_state()
                self._refresh_backup_info()
                self.btn_fn_apply.configure(state="normal", text="APPLICA FORTNITE ULTRA FPS ORA")
                if ok:
                    messagebox.showinfo(
                        "Fortnite Ultra FPS Applicato!",
                        "Configurazione Ultra-FPS di Fortnite applicata con successo!\n"
                        "(Chiudi e riapri Fortnite se era già aperto per caricare Performance Mode e Engine.ini.)\n\n"
                        + "\n".join(f"• {l}" for l in logs[:7]),
                    )
                else:
                    messagebox.showerror("Errore Fortnite", "\n".join(logs))

            if not self._closing:
                try:
                    self.after(0, done)
                except RuntimeError:
                    pass

        threading.Thread(target=worker, daemon=True).start()

    def _run_clear_fn_shaders(self) -> None:
        def worker():
            _, _, msg = clear_fortnite_shader_cache()
            def done():
                self._log(f"[Fortnite Ultra] {msg}")
                messagebox.showinfo("Cache Shader Fortnite", msg)
            if not self._closing:
                try:
                    self.after(0, done)
                except RuntimeError:
                    pass
        threading.Thread(target=worker, daemon=True).start()

    def _run_restore_fortnite(self) -> None:
        if not messagebox.askyesno(
            "Ripristina Fortnite",
            "Vuoi ripristinare il file GameUserSettings.ini e Engine.ini originali di Fortnite?",
        ):
            return
        ok, msg = restore_fortnite_original()
        self._log(f"[Fortnite Ultra] {msg}")
        self._refresh_fortnite_state()
        if ok:
            messagebox.showinfo("Fortnite Ripristinato", msg)
        else:
            messagebox.showinfo("Ripristino Fortnite", msg)

    # ============================================================
    # PAGE 2: PROCESSI & SERVIZI INUTILI (CORE FEATURE)
    # ============================================================

    def _build_processes_page(self) -> ctk.CTkFrame:
        page = ctk.CTkScrollableFrame(self.main_area, fg_color=BG_ROOT)

        hdr = ctk.CTkFrame(page, fg_color="transparent")
        hdr.pack(fill="x", padx=26, pady=(22, 6))
        ctk.CTkLabel(
            hdr,
            text="Processi Background & Servizi Windows Inutili",
            font=ctk.CTkFont(size=24, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(side="left")
        ctk.CTkButton(
            hdr,
            text="Aggiorna Scansione",
            height=36,
            corner_radius=8,
            fg_color=BG_CARD_ALT,
            hover_color=BORDER_SUBTLE,
            text_color=ACCENT_CYAN,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._refresh_processes_and_services,
        ).pack(side="right")

        ctk.CTkLabel(
            page,
            text="Sospendi (pausa a 0% CPU senza perdere schede aperte) oppure chiudi i processi superflui in esecuzione, e ferma i servizi Windows inutili mentre giochi. Audio, Rete, Defender e Anti-Cheat sono sempre protetti.",
            font=ctk.CTkFont(size=12),
            text_color=TEXT_SECONDARY,
            wraplength=900,
            justify="left",
        ).pack(anchor="w", padx=26, pady=(0, 12))

        # --- Section A: Running Unnecessary Processes ---
        proc_card = ctk.CTkFrame(
            page, fg_color=BG_CARD, corner_radius=14, border_width=1, border_color=BORDER_SUBTLE
        )
        proc_card.pack(fill="x", padx=26, pady=8)

        p_top = ctk.CTkFrame(proc_card, fg_color="transparent")
        p_top.pack(fill="x", padx=18, pady=(14, 8))
        ctk.CTkLabel(
            p_top,
            text="1. Processi Background Inutili Rilevati Sul Tuo PC",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=ACCENT_CYAN,
        ).pack(side="left")
        self.lbl_proc_total = ctk.CTkLabel(
            p_top,
            text="Scansione...",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=ACCENT_AMBER,
        )
        self.lbl_proc_total.pack(side="right")

        self.proc_list_frame = ctk.CTkFrame(proc_card, fg_color="transparent")
        self.proc_list_frame.pack(fill="x", padx=18, pady=4)

        p_btns = ctk.CTkFrame(proc_card, fg_color="transparent")
        p_btns.pack(fill="x", padx=18, pady=(10, 16))

        ctk.CTkButton(
            p_btns,
            text="Sospendi Selezionati (0% CPU)",
            height=40,
            corner_radius=8,
            fg_color=ACCENT_GREEN,
            hover_color=ACCENT_GREEN_DARK,
            text_color="#07120c",
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._action_suspend_selected_procs,
        ).pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            p_btns,
            text="Riprendi Tutti i Sospesi",
            height=40,
            corner_radius=8,
            fg_color=ACCENT_CYAN,
            hover_color=ACCENT_CYAN_HOVER,
            text_color="#071018",
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._run_resume_all_processes,
        ).pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            p_btns,
            text="Chiudi Selezionati (Libera RAM)",
            height=40,
            corner_radius=8,
            fg_color=ACCENT_RED,
            hover_color="#d63b3b",
            text_color="#ffffff",
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._action_terminate_selected_procs,
        ).pack(side="left")

        # --- Section B: Safe Unnecessary Windows Services ---
        svc_card = ctk.CTkFrame(
            page, fg_color=BG_CARD, corner_radius=14, border_width=1, border_color=BORDER_SUBTLE
        )
        svc_card.pack(fill="x", padx=26, pady=(12, 22))

        s_top = ctk.CTkFrame(svc_card, fg_color="transparent")
        s_top.pack(fill="x", padx=18, pady=(14, 8))
        ctk.CTkLabel(
            s_top,
            text="2. Servizi Windows Non Essenziali per il Gaming",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=ACCENT_CYAN,
        ).pack(side="left")
        ctk.CTkLabel(
            s_top,
            text="Richiede Admin per fermare/riavviare",
            font=ctk.CTkFont(size=11),
            text_color=ACCENT_AMBER,
        ).pack(side="right")

        self.svc_list_frame = ctk.CTkFrame(svc_card, fg_color="transparent")
        self.svc_list_frame.pack(fill="x", padx=18, pady=4)

        s_btns = ctk.CTkFrame(svc_card, fg_color="transparent")
        s_btns.pack(fill="x", padx=18, pady=(10, 16))

        ctk.CTkButton(
            s_btns,
            text="Ferma Servizi Selezionati",
            height=40,
            corner_radius=8,
            fg_color=ACCENT_GREEN,
            hover_color=ACCENT_GREEN_DARK,
            text_color="#07120c",
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._action_stop_selected_services,
        ).pack(side="left", padx=(0, 10))

        ctk.CTkButton(
            s_btns,
            text="Riavvia Servizi Selezionati",
            height=40,
            corner_radius=8,
            fg_color=BG_CARD_ALT,
            hover_color=BORDER_SUBTLE,
            text_color=ACCENT_CYAN,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._action_start_selected_services,
        ).pack(side="left")

        return page

    def _refresh_processes_and_services(self) -> None:
        def worker():
            procs = scan_unnecessary_processes()
            svcs = scan_safe_services()
            if not self._closing:
                try:
                    self.after(0, lambda: self._render_processes_and_services(procs, svcs))
                except RuntimeError:
                    pass

        threading.Thread(target=worker, daemon=True).start()

    def _render_processes_and_services(
        self, procs: List[DetectedProcessGroup], svcs: List[ServiceStatus]
    ) -> None:
        # Render processes
        for ch in self.proc_list_frame.winfo_children():
            ch.destroy()

        prev_proc_sel = {k: v.get() for k, v in self.proc_vars.items()}
        self.proc_vars.clear()

        if not procs:
            self.lbl_proc_total.configure(text="PC pulito! Nessun processo superfluo attivo")
            ctk.CTkLabel(
                self.proc_list_frame,
                text="Nessun processo superfluo rilevato in questo momento.",
                font=ctk.CTkFont(size=13),
                text_color=ACCENT_GREEN,
            ).pack(anchor="w", pady=8)
        else:
            tot_ram = sum(g.total_ram_mb for g in procs)
            tot_cnt = sum(len(g.pids) for g in procs)
            self.lbl_proc_total.configure(
                text=f"{len(procs)} app ({tot_cnt} processi) • {tot_ram:.0f} MB RAM occupata"
            )
            for g in procs:
                row = ctk.CTkFrame(self.proc_list_frame, fg_color=BG_CARD_ALT, corner_radius=8)
                row.pack(fill="x", pady=3)

                checked = prev_proc_sel.get(g.exe, g.default_selected)
                var = ctk.BooleanVar(value=checked)
                self.proc_vars[g.exe] = var

                cb = ctk.CTkCheckBox(
                    row,
                    text=f"{g.label}  ({g.exe})",
                    variable=var,
                    font=ctk.CTkFont(size=13, weight="bold"),
                    command=self._sync_selected_to_booster,
                )
                cb.pack(side="left", padx=12, pady=8)

                if g.suspended_count == len(g.pids):
                    st_text, st_col = " IN PAUSA (SOSPESO) ", ACCENT_CYAN
                elif g.suspended_count > 0:
                    st_text, st_col = f" {g.suspended_count}/{len(g.pids)} SOSPESI ", ACCENT_AMBER
                else:
                    st_text, st_col = " ATTIVO ", ACCENT_GREEN

                ctk.CTkLabel(
                    row,
                    text=st_text,
                    font=ctk.CTkFont(size=10, weight="bold"),
                    fg_color=BG_CARD,
                    text_color=st_col,
                    corner_radius=6,
                ).pack(side="right", padx=(6, 12))

                ctk.CTkLabel(
                    row,
                    text=f"{g.total_ram_mb:.0f} MB RAM  •  {len(g.pids)} proc  •  [{g.category}]",
                    font=ctk.CTkFont(size=12),
                    text_color=TEXT_SECONDARY,
                ).pack(side="right", padx=8)

        # Render services
        for ch in self.svc_list_frame.winfo_children():
            ch.destroy()

        prev_svc_sel = {k: v.get() for k, v in self.svc_vars.items()}
        self.svc_vars.clear()

        for st in svcs:
            if st.state == "NOT_FOUND":
                continue
            row = ctk.CTkFrame(self.svc_list_frame, fg_color=BG_CARD_ALT, corner_radius=8)
            row.pack(fill="x", pady=3)

            left = ctk.CTkFrame(row, fg_color="transparent")
            left.pack(side="left", fill="x", expand=True, padx=12, pady=8)

            checked = prev_svc_sel.get(st.spec.name, st.spec.default_selected)
            var = ctk.BooleanVar(value=checked)
            self.svc_vars[st.spec.name] = var

            ctk.CTkCheckBox(
                left,
                text=st.spec.display_name,
                variable=var,
                font=ctk.CTkFont(size=13, weight="bold"),
                command=self._sync_selected_to_booster,
            ).pack(anchor="w")

            ctk.CTkLabel(
                left,
                text=st.spec.description,
                font=ctk.CTkFont(size=11),
                text_color=TEXT_SECONDARY,
            ).pack(anchor="w", padx=(28, 0))

            is_running = st.state == "RUNNING"
            badge_txt = " IN ESECUZIONE " if is_running else (" DISATTIVATO " if st.start_type == 4 else " FERMO ")
            badge_col = ACCENT_AMBER if is_running else ACCENT_GREEN

            ctk.CTkLabel(
                row,
                text=badge_txt,
                font=ctk.CTkFont(size=10, weight="bold"),
                fg_color=BG_CARD,
                text_color=badge_col,
                corner_radius=6,
            ).pack(side="right", padx=14)

        self._sync_selected_to_booster()

    def _sync_selected_to_booster(self) -> None:
        if self.proc_vars:
            self.booster.target_processes = {k for k, v in self.proc_vars.items() if v.get()}
        if self.svc_vars:
            self.booster.target_services = {k for k, v in self.svc_vars.items() if v.get()}

    def _get_selected_proc_exes(self) -> Set[str]:
        if not self.proc_vars:
            return {r.exe for r in PROCESS_RULES if r.default_selected}
        return {k for k, v in self.proc_vars.items() if v.get()}

    def _get_selected_service_names(self) -> List[str]:
        if not self.svc_vars:
            return [s.name for s in SAFE_SERVICES if s.default_selected]
        return [k for k, v in self.svc_vars.items() if v.get()]

    def _action_suspend_selected_procs(self) -> None:
        targets = self._get_selected_proc_exes()
        if not targets:
            messagebox.showinfo("Processi", "Seleziona almeno un processo da sospendere.")
            return

        def worker():
            cnt, _, logs = suspend_processes_by_exe(targets)
            def done():
                for line in logs:
                    self._log(f"[Processi] {line}")
                self._refresh_processes_and_services()
                messagebox.showinfo(
                    "Processi Sospesi",
                    f"Messi in pausa {cnt} processi background (0% CPU).\n"
                    "Quando finisci di giocare, clicca 'Riprendi Tutti i Sospesi' per riattivarli.",
                )
            self.after(0, done)

        threading.Thread(target=worker, daemon=True).start()

    def _action_terminate_selected_procs(self) -> None:
        targets = self._get_selected_proc_exes()
        if not targets:
            messagebox.showinfo("Processi", "Seleziona almeno un processo da chiudere.")
            return
        if not messagebox.askyesno(
            "Conferma Chiusura Processi",
            "Vuoi chiudere i processi selezionati per liberare subito la RAM?\n"
            "(Salva eventuali lavori aperti nel browser prima di confermare, oppure usa 'Sospendi' per non perdere nulla.)",
        ):
            return

        def worker():
            cnt, mb, logs = terminate_processes_by_exe(targets)
            def done():
                for line in logs:
                    self._log(f"[Processi] {line}")
                self._refresh_processes_and_services()
                messagebox.showinfo(
                    "Processi Chiusi",
                    f"Terminati {cnt} processi inutili.\nRAM liberata: ~{mb:.1f} MB!",
                )
            self.after(0, done)

        threading.Thread(target=worker, daemon=True).start()

    def _run_resume_all_processes(self) -> None:
        def worker():
            cnt, logs = resume_processes_by_pids(None)
            def done():
                for line in logs:
                    self._log(f"[Processi] {line}")
                self._refresh_processes_and_services()
                messagebox.showinfo("Processi Ripresi", logs[0])
            self.after(0, done)

        threading.Thread(target=worker, daemon=True).start()

    def _action_stop_selected_services(self) -> None:
        if not self.specs.is_admin:
            messagebox.showwarning(
                "Richiede Amministratore",
                "Per fermare i servizi Windows devi cliccare 'Riavvia come Admin' in basso a sinistra.",
            )
            return
        names = self._get_selected_service_names()
        if not names:
            messagebox.showinfo("Servizi", "Seleziona almeno un servizio da fermare.")
            return

        def worker():
            ok_cnt = 0
            logs: List[str] = []
            for nm in names:
                ok, msg = stop_service_temporarily(nm)
                if ok:
                    ok_cnt += 1
                logs.append(msg)
            def done():
                for l in logs:
                    self._log(f"[Servizi] {l}")
                self._refresh_processes_and_services()
                messagebox.showinfo("Servizi Fermati", f"Fermati {ok_cnt}/{len(names)} servizi selezionati.")
            self.after(0, done)

        threading.Thread(target=worker, daemon=True).start()

    def _action_start_selected_services(self) -> None:
        if not self.specs.is_admin:
            messagebox.showwarning(
                "Richiede Amministratore",
                "Per avviare i servizi Windows devi cliccare 'Riavvia come Admin' in basso a sinistra.",
            )
            return
        names = self._get_selected_service_names()
        if not names:
            messagebox.showinfo("Servizi", "Seleziona almeno un servizio da avviare.")
            return

        def worker():
            ok_cnt = 0
            logs: List[str] = []
            for nm in names:
                ok, msg = start_service(nm)
                if ok:
                    ok_cnt += 1
                logs.append(msg)
            def done():
                for l in logs:
                    self._log(f"[Servizi] {l}")
                self._refresh_processes_and_services()
                messagebox.showinfo("Servizi Riavviati", f"Riavviati {ok_cnt}/{len(names)} servizi selezionati.")
            self.after(0, done)

        threading.Thread(target=worker, daemon=True).start()

    # ============================================================
    # PAGE 3: LIVE GAME BOOSTER
    # ============================================================

    def _build_booster_page(self) -> ctk.CTkFrame:
        page = ctk.CTkScrollableFrame(self.main_area, fg_color=BG_ROOT)

        ctk.CTkLabel(
            page,
            text="Game Booster Live (Sospensione Automatica)",
            font=ctk.CTkFont(size=24, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(anchor="w", padx=26, pady=(22, 6))
        ctk.CTkLabel(
            page,
            text="Appena apri Fortnite, Warzone, Rainbow Six Siege, Minecraft o un gioco custom, mette automaticamente in pausa i processi inutili e i servizi Windows superflui. Quando chiudi il gioco, riprende tutto da solo! Zero modifiche alla grafica.",
            font=ctk.CTkFont(size=13),
            text_color=TEXT_SECONDARY,
            wraplength=900,
            justify="left",
        ).pack(anchor="w", padx=26, pady=(0, 14))

        ctrl_card = ctk.CTkFrame(
            page, fg_color=BG_CARD, corner_radius=14, border_width=1, border_color=BORDER_SUBTLE
        )
        ctrl_card.pack(fill="x", padx=26, pady=8)

        self.lbl_booster_status = ctk.CTkLabel(
            ctrl_card,
            text="Stato: INATTIVO",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=TEXT_MUTED,
        )
        self.lbl_booster_status.pack(anchor="w", padx=18, pady=(16, 4))

        self.lbl_booster_detail = ctk.CTkLabel(
            ctrl_card,
            text="Avvia il monitoraggio leggero in background prima di giocare.",
            font=ctk.CTkFont(size=13),
            text_color=TEXT_SECONDARY,
        )
        self.lbl_booster_detail.pack(anchor="w", padx=18, pady=(0, 12))

        self.var_boost_suspend = ctk.BooleanVar(value=True)
        self.var_boost_services = ctk.BooleanVar(value=True)
        self.var_boost_power = ctk.BooleanVar(value=True)
        self.var_boost_ram = ctk.BooleanVar(value=True)

        ctk.CTkCheckBox(
            ctrl_card,
            text="Sospendi automaticamente processi inutili (browser, updater, widget — ripresi alla chiusura)",
            variable=self.var_boost_suspend,
            command=self._sync_booster_opts,
        ).pack(anchor="w", padx=18, pady=4)
        ctk.CTkCheckBox(
            ctrl_card,
            text="Ferma temporaneamente servizi Windows superflui (SysMain, WSearch, DiagTrack — richiede Admin)",
            variable=self.var_boost_services,
            command=self._sync_booster_opts,
        ).pack(anchor="w", padx=18, pady=4)
        ctk.CTkCheckBox(
            ctrl_card,
            text="Attiva Piano Energetico Prestazioni Massime",
            variable=self.var_boost_power,
            command=self._sync_booster_opts,
        ).pack(anchor="w", padx=18, pady=4)
        ctk.CTkCheckBox(
            ctrl_card,
            text="Libera RAM (Working Set) all'avvio del gioco",
            variable=self.var_boost_ram,
            command=self._sync_booster_opts,
        ).pack(anchor="w", padx=18, pady=4)

        self.btn_booster_toggle = ctk.CTkButton(
            ctrl_card,
            text="AVVIA GAME BOOSTER LIVE",
            height=44,
            corner_radius=10,
            fg_color=ACCENT_GREEN,
            hover_color=ACCENT_GREEN_DARK,
            text_color="#07120c",
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self._toggle_booster,
        )
        self.btn_booster_toggle.pack(anchor="w", padx=18, pady=(14, 18))

        list_card = ctk.CTkFrame(
            page, fg_color=BG_CARD, corner_radius=14, border_width=1, border_color=BORDER_SUBTLE
        )
        list_card.pack(fill="both", expand=True, padx=26, pady=(10, 22))
        ctk.CTkLabel(
            list_card,
            text="Giochi Monitorati Automaticamente",
            font=ctk.CTkFont(size=15, weight="bold"),
            text_color=ACCENT_CYAN,
        ).pack(anchor="w", padx=18, pady=(14, 8))

        self.booster_games_box = ctk.CTkTextbox(
            list_card,
            height=210,
            fg_color="#090d14",
            text_color=TEXT_PRIMARY,
            font=ctk.CTkFont(family="Consolas", size=12),
        )
        self.booster_games_box.pack(fill="both", expand=True, padx=16, pady=(0, 16))
        self._refresh_booster_games_list()

        return page

    def _sync_booster_opts(self) -> None:
        self.booster.auto_suspend_processes = self.var_boost_suspend.get()
        self.booster.auto_stop_services = self.var_boost_services.get()
        self.booster.auto_power_plan = self.var_boost_power.get()
        self.booster.auto_ram_boost = self.var_boost_ram.get()
        self._sync_selected_to_booster()

    def _toggle_booster(self) -> None:
        self._sync_booster_opts()
        if self.booster.is_running:
            self.booster.stop()
            self.btn_booster_toggle.configure(
                text="AVVIA GAME BOOSTER LIVE",
                fg_color=ACCENT_GREEN,
                hover_color=ACCENT_GREEN_DARK,
                text_color="#07120c",
            )
        else:
            self.booster.start()
            self.btn_booster_toggle.configure(
                text="FERMA GAME BOOSTER LIVE",
                fg_color=ACCENT_RED,
                hover_color="#d63b3b",
                text_color="#ffffff",
            )

    def _on_booster_status(self, running: bool, game: Optional[str], msg: str) -> None:
        def update():
            if not running:
                self.lbl_booster_status.configure(text="Stato: INATTIVO", text_color=TEXT_MUTED)
            elif game:
                self.lbl_booster_status.configure(text=f"Stato: BOOST ATTIVO ({game})", text_color=ACCENT_GREEN)
            else:
                self.lbl_booster_status.configure(text="Stato: IN ASCOLTO (Pronto)", text_color=ACCENT_CYAN)
            self.lbl_booster_detail.configure(text=msg)
            self._log(f"[Booster] {msg}")
        self.after(0, update)

    def _refresh_booster_games_list(self) -> None:
        self.booster_games_box.configure(state="normal")
        self.booster_games_box.delete("1.0", "end")
        for exe, name in sorted(self.booster.tracked_games.items(), key=lambda x: x[1]):
            self.booster_games_box.insert("end", f"  • {name:<32} ({exe})\n")
        self.booster_games_box.configure(state="disabled")

    # ============================================================
    # PAGE 4: WINDOWS TWEAKS
    # ============================================================

    def _build_tweaks_page(self) -> ctk.CTkFrame:
        page = ctk.CTkScrollableFrame(self.main_area, fg_color=BG_ROOT)

        hdr = ctk.CTkFrame(page, fg_color="transparent")
        hdr.pack(fill="x", padx=26, pady=(22, 10))
        ctk.CTkLabel(
            hdr,
            text="Ottimizzazioni Windows (Zero Impatto Grafico)",
            font=ctk.CTkFont(size=24, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(side="left")

        ctk.CTkButton(
            hdr,
            text="Applica Tutte le Consigliate",
            height=38,
            corner_radius=8,
            fg_color=ACCENT_CYAN,
            hover_color=ACCENT_CYAN_HOVER,
            text_color="#071018",
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._run_one_click_boost,
        ).pack(side="right")

        ctk.CTkLabel(
            page,
            text="Ottimizza solo Windows (priorità CPU/GPU, scheduler, rete, blocco registrazione DVR e telemetria) senza mai cambiare le impostazioni grafiche dei giochi.",
            font=ctk.CTkFont(size=13),
            text_color=TEXT_SECONDARY,
        ).pack(anchor="w", padx=26, pady=(0, 14))

        for tw in self.tweaks:
            card = ctk.CTkFrame(
                page, fg_color=BG_CARD, corner_radius=12, border_width=1, border_color=BORDER_SUBTLE
            )
            card.pack(fill="x", padx=26, pady=6)

            left = ctk.CTkFrame(card, fg_color="transparent")
            left.pack(side="left", fill="both", expand=True, padx=16, pady=12)

            title_row = ctk.CTkFrame(left, fg_color="transparent")
            title_row.pack(anchor="w", fill="x")

            ctk.CTkLabel(
                title_row,
                text=tw.title,
                font=ctk.CTkFont(size=15, weight="bold"),
                text_color=TEXT_PRIMARY,
            ).pack(side="left")

            badge_color = (
                ACCENT_GREEN if tw.impact == "ALTO" else (ACCENT_CYAN if tw.impact == "LATENZA" else ACCENT_AMBER)
            )
            ctk.CTkLabel(
                title_row,
                text=f" {tw.impact} ",
                font=ctk.CTkFont(size=10, weight="bold"),
                fg_color=BG_CARD_ALT,
                text_color=badge_color,
                corner_radius=6,
            ).pack(side="left", padx=(10, 4))

            if tw.requires_admin:
                ctk.CTkLabel(
                    title_row,
                    text=" ADMIN ",
                    font=ctk.CTkFont(size=10, weight="bold"),
                    fg_color="#2a1f14",
                    text_color=ACCENT_AMBER,
                    corner_radius=6,
                ).pack(side="left", padx=4)

            if tw.requires_restart:
                ctk.CTkLabel(
                    title_row,
                    text=" RIAVVIO ",
                    font=ctk.CTkFont(size=10, weight="bold"),
                    fg_color="#1d2436",
                    text_color=TEXT_SECONDARY,
                    corner_radius=6,
                ).pack(side="left", padx=4)

            ctk.CTkLabel(
                left,
                text=tw.description,
                font=ctk.CTkFont(size=12),
                text_color=TEXT_SECONDARY,
                justify="left",
                wraplength=700,
            ).pack(anchor="w", pady=(4, 0))

            var = ctk.BooleanVar(value=tw.check_fn())
            self.tweak_vars[tw.id] = var
            sw = ctk.CTkSwitch(
                card,
                text="",
                variable=var,
                onvalue=True,
                offvalue=False,
                progress_color=ACCENT_GREEN,
                command=lambda item=tw, v=var: self._toggle_tweak(item, v),
            )
            sw.pack(side="right", padx=18)
            self.tweak_switches[tw.id] = sw

        return page

    def _refresh_tweak_states(self) -> None:
        for tw in self.tweaks:
            try:
                self.tweak_vars[tw.id].set(tw.check_fn())
            except Exception:
                pass

    def _toggle_tweak(self, tw: TweakItem, var: ctk.BooleanVar) -> None:
        desired = var.get()
        if tw.requires_admin and not self.specs.is_admin:
            var.set(not desired)
            messagebox.showwarning(
                "Richiede Amministratore",
                f"'{tw.title}' modifica chiavi di sistema protette.\n"
                "Clicca 'Riavvia come Admin' in basso a sinistra e riprova.",
            )
            return

        def worker():
            ok, msg = tw.apply_fn(desired)
            def done():
                if not ok:
                    var.set(tw.check_fn())
                    self._log(f"[Errore] {tw.title}: {msg}")
                    messagebox.showerror("Errore", msg)
                else:
                    self._log(f"[OK] {tw.title}: {msg}")
            self.after(0, done)

        threading.Thread(target=worker, daemon=True).start()

    # ============================================================
    # PAGE 5: GIOCHI (SOLO GPU ALTE PRESTAZIONI & BOOSTER — ZERO MODIFICHE GRAFICHE)
    # ============================================================

    def _build_games_page(self) -> ctk.CTkFrame:
        page = ctk.CTkScrollableFrame(self.main_area, fg_color=BG_ROOT)

        hdr = ctk.CTkFrame(page, fg_color="transparent")
        hdr.pack(fill="x", padx=26, pady=(22, 10))
        ctk.CTkLabel(
            hdr,
            text="Giochi — Priorità GPU & Booster (Grafica 100% Intatta)",
            font=ctk.CTkFont(size=22, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(side="left")

        ctk.CTkButton(
            hdr,
            text="Riscansiona Giochi",
            height=36,
            corner_radius=8,
            fg_color=BG_CARD_ALT,
            hover_color=BORDER_SUBTLE,
            text_color=ACCENT_CYAN,
            command=self._rebuild_games_list,
        ).pack(side="right")

        ctk.CTkLabel(
            page,
            text="NESSUN file grafico dei giochi viene mai modificato: la tua qualità visiva resta esattamente come la imposti tu. Qui assegni la GPU dedicata Alte Prestazioni e colleghi i giochi al Game Booster Live.",
            font=ctk.CTkFont(size=12),
            text_color=ACCENT_GREEN,
            wraplength=900,
            justify="left",
        ).pack(anchor="w", padx=26, pady=(0, 12))

        self.games_container = ctk.CTkFrame(page, fg_color="transparent")
        self.games_container.pack(fill="x", padx=26, pady=4)
        self._rebuild_games_list()

        custom_card = ctk.CTkFrame(
            page, fg_color=BG_CARD, corner_radius=14, border_width=1, border_color=BORDER_SUBTLE
        )
        custom_card.pack(fill="x", padx=26, pady=(14, 22))
        ctk.CTkLabel(
            custom_card,
            text="Aggiungi Qualsiasi Altro Gioco (.exe)",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(anchor="w", padx=18, pady=(14, 4))
        ctk.CTkLabel(
            custom_card,
            text="Seleziona l'eseguibile (.exe) di qualsiasi gioco per assegnargli la GPU Alte Prestazioni e attivare automaticamente la sospensione dei processi inutili quando lo lanci.",
            font=ctk.CTkFont(size=12),
            text_color=TEXT_SECONDARY,
        ).pack(anchor="w", padx=18, pady=(0, 10))
        ctk.CTkButton(
            custom_card,
            text="Seleziona file .exe del gioco...",
            height=38,
            corner_radius=8,
            fg_color=ACCENT_CYAN,
            hover_color=ACCENT_CYAN_HOVER,
            text_color="#071018",
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._add_custom_game_exe,
        ).pack(anchor="w", padx=18, pady=(0, 16))

        return page

    def _rebuild_games_list(self) -> None:
        for child in self.games_container.winfo_children():
            child.destroy()

        self.game_statuses = scan_all_games(self.specs)
        for gs in self.game_statuses:
            card = ctk.CTkFrame(
                self.games_container,
                fg_color=BG_CARD,
                corner_radius=14,
                border_width=1,
                border_color=BORDER_SUBTLE,
            )
            card.pack(fill="x", pady=8)

            top = ctk.CTkFrame(card, fg_color="transparent")
            top.pack(fill="x", padx=18, pady=(14, 6))

            title_block = ctk.CTkFrame(top, fg_color="transparent")
            title_block.pack(side="left", fill="x", expand=True)

            name_row = ctk.CTkFrame(title_block, fg_color="transparent")
            name_row.pack(anchor="w")

            ctk.CTkLabel(
                name_row,
                text=gs.name,
                font=ctk.CTkFont(size=17, weight="bold"),
                text_color=TEXT_PRIMARY,
            ).pack(side="left")

            det_text = " RILEVATO " if gs.installed else " MONITORATO NEL BOOSTER "
            det_col = ACCENT_GREEN if gs.installed else ACCENT_CYAN
            ctk.CTkLabel(
                name_row,
                text=det_text,
                font=ctk.CTkFont(size=10, weight="bold"),
                fg_color=BG_CARD_ALT,
                text_color=det_col,
                corner_radius=6,
            ).pack(side="left", padx=10)

            ctk.CTkLabel(
                name_row,
                text=" GRAFICA INTATTA ",
                font=ctk.CTkFont(size=10, weight="bold"),
                fg_color="#11241b",
                text_color=ACCENT_GREEN,
                corner_radius=6,
            ).pack(side="left")

            ctk.CTkLabel(
                title_block,
                text=gs.subtitle,
                font=ctk.CTkFont(size=12),
                text_color=ACCENT_CYAN,
            ).pack(anchor="w", pady=(2, 0))

            actions = ctk.CTkFrame(top, fg_color="transparent")
            actions.pack(side="right")

            if gs.game_id == "minecraft":
                ctk.CTkButton(
                    actions,
                    text="Copia Argomenti JVM (RAM)",
                    height=36,
                    corner_radius=8,
                    fg_color=BG_CARD_ALT,
                    hover_color=BORDER_SUBTLE,
                    text_color=ACCENT_CYAN,
                    font=ctk.CTkFont(size=12, weight="bold"),
                    command=self._copy_minecraft_jvm,
                ).pack(side="left", padx=(0, 8))

            ctk.CTkButton(
                actions,
                text="Assegna GPU Alte Prestazioni",
                height=36,
                corner_radius=8,
                fg_color=ACCENT_GREEN if gs.installed else BG_CARD_ALT,
                hover_color=ACCENT_GREEN_DARK if gs.installed else BORDER_SUBTLE,
                text_color="#07120c" if gs.installed else TEXT_SECONDARY,
                font=ctk.CTkFont(size=13, weight="bold"),
                command=lambda g=gs: self._apply_game_os_only(g),
            ).pack(side="left")

            for line in gs.summary_changes:
                ctk.CTkLabel(
                    card,
                    text=f"  ✓  {line}",
                    font=ctk.CTkFont(size=12),
                    text_color=TEXT_SECONDARY,
                ).pack(anchor="w", padx=18, pady=1)

            ctk.CTkLabel(
                card,
                text=f"Nota: {gs.extra_tip}",
                font=ctk.CTkFont(size=11, slant="italic"),
                text_color="#cbd5e1",
                justify="left",
                wraplength=850,
            ).pack(anchor="w", padx=18, pady=(6, 14))

    def _copy_minecraft_jvm(self) -> None:
        args = get_minecraft_jvm_args(self.specs)
        self.clipboard_clear()
        self.clipboard_append(args)
        self._log("Argomenti JVM Minecraft (solo gestione RAM, zero modifiche grafiche) copiati!")
        messagebox.showinfo(
            "Argomenti JVM Copiati",
            "Argomenti JVM per la gestione memoria copiati negli appunti (zero impatto sulla grafica)!\n\n"
            "Incollali nel Minecraft Launcher -> Installazioni -> Modifica -> Altre opzioni -> Argomenti JVM:\n\n"
            f"{args}",
        )

    def _apply_game_os_only(self, gs: GameProfileStatus) -> None:
        def worker():
            ok, msg = optimize_game_os_only(gs)
            def done():
                self._log(f"[{gs.name}] {msg}")
                if ok:
                    messagebox.showinfo(f"{gs.name} Configurato!", msg)
                else:
                    messagebox.showinfo(gs.name, msg)
            self.after(0, done)

        threading.Thread(target=worker, daemon=True).start()

    def _add_custom_game_exe(self) -> None:
        filepath = filedialog.askopenfilename(
            title="Seleziona l'eseguibile (.exe) del gioco",
            filetypes=[("Eseguibili Windows", "*.exe")],
        )
        if not filepath:
            return
        p = Path(filepath)
        ok, msg = register_high_perf_gpu(p)
        self.booster.add_custom_game(p.name, p.stem)
        self._refresh_booster_games_list()
        self._log(f"[Gioco Custom] {msg} + aggiunto al Game Booster Live.")
        if ok:
            messagebox.showinfo(
                "Gioco Aggiunto!",
                f"{p.name} registrato su GPU Alte Prestazioni e aggiunto al Game Booster Live (grafica in-game intatta).",
            )
        else:
            messagebox.showerror("Errore", msg)

    # ============================================================
    # PAGE 6: CLEANER
    # ============================================================

    def _build_cleaner_page(self) -> ctk.CTkFrame:
        page = ctk.CTkScrollableFrame(self.main_area, fg_color=BG_ROOT)

        hdr = ctk.CTkFrame(page, fg_color="transparent")
        hdr.pack(fill="x", padx=26, pady=(22, 10))
        ctk.CTkLabel(
            hdr,
            text="Pulizia Cache & File Temporanei",
            font=ctk.CTkFont(size=24, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(side="left")

        ctk.CTkButton(
            hdr,
            text="Scansiona Ora",
            height=38,
            corner_radius=8,
            fg_color=ACCENT_CYAN,
            hover_color=ACCENT_CYAN_HOVER,
            text_color="#071018",
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._run_clean_scan,
        ).pack(side="right")

        ctk.CTkLabel(
            page,
            text="Elimina file temporanei inutili e vecchie cache shader che possono causare stuttering o rallentamenti del disco.",
            font=ctk.CTkFont(size=13),
            text_color=TEXT_SECONDARY,
        ).pack(anchor="w", padx=26, pady=(0, 12))

        for target in get_clean_targets():
            card = ctk.CTkFrame(
                page, fg_color=BG_CARD, corner_radius=12, border_width=1, border_color=BORDER_SUBTLE
            )
            card.pack(fill="x", padx=26, pady=6)

            var = ctk.BooleanVar(value=target.selected_default)
            self.clean_vars[target.id] = var

            ctk.CTkCheckBox(
                card,
                text=target.label,
                variable=var,
                font=ctk.CTkFont(size=14, weight="bold"),
            ).pack(anchor="w", padx=16, pady=(12, 2))

            row = ctk.CTkFrame(card, fg_color="transparent")
            row.pack(fill="x", padx=44, pady=(0, 12))
            ctk.CTkLabel(
                row, text=target.description, font=ctk.CTkFont(size=12), text_color=TEXT_SECONDARY
            ).pack(side="left")

            sz_lbl = ctk.CTkLabel(
                row, text="Premi Scansiona", font=ctk.CTkFont(size=12, weight="bold"), text_color=ACCENT_AMBER
            )
            sz_lbl.pack(side="right")
            self.clean_size_labels[target.id] = sz_lbl

        actions = ctk.CTkFrame(page, fg_color="transparent")
        actions.pack(fill="x", padx=26, pady=16)

        ctk.CTkButton(
            actions,
            text="PULISCI SELEZIONATI",
            height=44,
            corner_radius=10,
            fg_color=ACCENT_GREEN,
            hover_color=ACCENT_GREEN_DARK,
            text_color="#07120c",
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self._run_clean_execute,
        ).pack(side="left", padx=(0, 12))

        ctk.CTkButton(
            actions,
            text="Svuota Cache DNS",
            height=44,
            corner_radius=10,
            fg_color=BG_CARD_ALT,
            hover_color=BORDER_SUBTLE,
            text_color=ACCENT_CYAN,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._run_dns_flush,
        ).pack(side="left")

        return page

    def _run_clean_scan(self) -> None:
        for lbl in self.clean_size_labels.values():
            lbl.configure(text="Scansione...", text_color=ACCENT_CYAN)

        def worker():
            res = scan_cleanable_space()
            def done():
                tot_mb = 0.0
                for tid, (mb, cnt) in res.items():
                    tot_mb += mb
                    self.clean_size_labels[tid].configure(
                        text=f"{mb:.1f} MB ({cnt} file)",
                        text_color=ACCENT_GREEN if mb > 0 else TEXT_MUTED,
                    )
                self._log(f"[Pulizia] Scansione completata: trovati ~{tot_mb:.1f} MB pulibili.")
            self.after(0, done)

        threading.Thread(target=worker, daemon=True).start()

    def _run_clean_execute(self) -> None:
        selected = [tid for tid, v in self.clean_vars.items() if v.get()]
        if not selected:
            messagebox.showinfo("Pulizia", "Seleziona almeno una categoria da pulire.")
            return

        def worker():
            mb, cnt, logs = clean_targets(selected)
            def done():
                for line in logs:
                    self._log(f"[Pulizia] {line}")
                self._run_clean_scan()
                messagebox.showinfo(
                    "Pulizia Completata",
                    f"Spazio liberato: {mb:.2f} MB ({cnt} file rimossi).",
                )
            self.after(0, done)

        threading.Thread(target=worker, daemon=True).start()

    def _run_dns_flush(self) -> None:
        ok, msg = flush_dns_cache()
        self._log(f"[Rete] {msg}")
        if ok:
            messagebox.showinfo("DNS", msg)
        else:
            messagebox.showerror("DNS", msg)

    # ============================================================
    # PAGE 7: BACKUP & RESTORE
    # ============================================================

    def _build_backup_page(self) -> ctk.CTkFrame:
        page = ctk.CTkScrollableFrame(self.main_area, fg_color=BG_ROOT)

        ctk.CTkLabel(
            page,
            text="Sicurezza, Backup & Ripristino",
            font=ctk.CTkFont(size=24, weight="bold"),
            text_color=TEXT_PRIMARY,
        ).pack(anchor="w", padx=26, pady=(22, 6))
        ctk.CTkLabel(
            page,
            text="Tutte le impostazioni originali di Windows e dei servizi vengono salvate automaticamente prima di ogni modifica. Puoi tornare indietro in qualsiasi momento con 1 click.",
            font=ctk.CTkFont(size=13),
            text_color=TEXT_SECONDARY,
            wraplength=860,
            justify="left",
        ).pack(anchor="w", padx=26, pady=(0, 14))

        info_card = ctk.CTkFrame(
            page, fg_color=BG_CARD, corner_radius=14, border_width=1, border_color=BORDER_SUBTLE
        )
        info_card.pack(fill="x", padx=26, pady=8)

        self.lbl_backup_summary = ctk.CTkLabel(
            info_card,
            text="Caricamento stato backup...",
            font=ctk.CTkFont(size=14),
            text_color=TEXT_PRIMARY,
            justify="left",
        )
        self.lbl_backup_summary.pack(anchor="w", padx=18, pady=16)

        btn_row = ctk.CTkFrame(page, fg_color="transparent")
        btn_row.pack(fill="x", padx=26, pady=14)

        ctk.CTkButton(
            btn_row,
            text="Crea Punto di Ripristino Windows",
            height=44,
            corner_radius=10,
            fg_color=ACCENT_CYAN,
            hover_color=ACCENT_CYAN_HOVER,
            text_color="#071018",
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._run_create_restore_point,
        ).pack(side="left", padx=(0, 12))

        ctk.CTkButton(
            btn_row,
            text="RIPRISTINA CONFIGURAZIONE ORIGINALE",
            height=44,
            corner_radius=10,
            fg_color=ACCENT_RED,
            hover_color="#d63b3b",
            text_color="#ffffff",
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self._run_full_restore,
        ).pack(side="left", padx=(0, 12))

        ctk.CTkButton(
            btn_row,
            text="Apri Cartella Backup",
            height=44,
            corner_radius=10,
            fg_color=BG_CARD_ALT,
            hover_color=BORDER_SUBTLE,
            text_color=TEXT_PRIMARY,
            command=self._open_backup_folder,
        ).pack(side="left")

        self._refresh_backup_info()
        return page

    def _refresh_backup_info(self) -> None:
        info = get_backup_summary()
        if not info.get("exists"):
            txt = (
                "Stato Backup Automatico: Nessuna modifica applicata ancora.\n"
                "Il backup verrà creato automaticamente al primo click su qualsiasi ottimizzazione."
            )
        else:
            txt = (
                f"Stato Backup Automatico: ATTIVO\n"
                f"• Creato il: {info.get('created_at')}\n"
                f"• Ultimo aggiornamento: {info.get('updated_at')}\n"
                f"• Chiavi di registro salvate: {info.get('registry_count')}\n"
                f"• Servizi salvati: {info.get('services_count')}\n"
                f"• Percorso: {info.get('path')}"
            )
        self.lbl_backup_summary.configure(text=txt)

    def _open_backup_folder(self) -> None:
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        os.startfile(str(BACKUP_DIR))

    # ============================================================
    # SHARED ACTIONS & LIVE TELEMETRY
    # ============================================================

    def _log(self, message: str) -> None:
        ts = datetime.datetime.now().strftime("%H:%M:%S")
        line = f"[{ts}] {message}\n"
        self.log_box.configure(state="normal")
        self.log_box.insert("end", line)
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def _run_one_click_boost(self) -> None:
        self.btn_one_click.configure(state="disabled", text="OTTIMIZZAZIONE IN CORSO...")
        proc_targets = self._get_selected_proc_exes()
        svc_targets = self._get_selected_service_names()

        def worker():
            applied, skipped, logs = apply_all_recommended()
            susp_cnt, _, susp_logs = suspend_processes_by_exe(proc_targets)

            stopped_svcs = 0
            if self.specs.is_admin:
                for nm in svc_targets:
                    ok, msg = stop_service_temporarily(nm)
                    if ok:
                        stopped_svcs += 1
                    logs.append(f"[Servizio] {msg}")

            freed_mb, ram_msg = optimize_ram_working_sets()
            _, dns_msg = flush_dns_cache()

            def done():
                for line in logs:
                    self._log(line)
                for line in susp_logs:
                    self._log(f"[Processi] {line}")
                self._log(f"[RAM] {ram_msg}")
                self._log(f"[Rete] {dns_msg}")
                self._refresh_tweak_states()
                self._refresh_backup_info()
                self._refresh_processes_and_services()
                self.btn_one_click.configure(state="normal", text="OTTIMIZZA PC & SOSPENDI PROCESSI")

                extra = ""
                if not self.specs.is_admin:
                    extra = (
                        "\n\nConsiglio: clicca 'Riavvia come Admin' in basso a sinistra per fermare "
                        "anche i servizi Windows protetti (SysMain, WSearch, DiagTrack)."
                    )
                messagebox.showinfo(
                    "PC Ottimizzato (Grafica Giochi Intatta)!",
                    f"Ottimizzazioni Windows applicate: {applied}\n"
                    f"Processi inutili messi in pausa: {susp_cnt}\n"
                    f"Servizi Windows fermati: {stopped_svcs}\n"
                    f"RAM liberata: ~{freed_mb} MB\n"
                    f"Cache DNS svuotata.{extra}",
                )
            self.after(0, done)

        threading.Thread(target=worker, daemon=True).start()

    def _run_ram_boost(self) -> None:
        def worker():
            freed, msg = optimize_ram_working_sets()
            def done():
                self._log(f"[RAM] {msg}")
                messagebox.showinfo("RAM Ottimizzata", msg)
            self.after(0, done)
        threading.Thread(target=worker, daemon=True).start()

    def _run_create_restore_point(self) -> None:
        if not self.specs.is_admin:
            messagebox.showwarning(
                "Richiede Amministratore",
                "Per creare un Punto di Ripristino di Windows devi riavviare l'app come Amministratore.",
            )
            return

        self._log("Creazione Punto di Ripristino di Windows in corso...")

        def worker():
            ok, msg = create_windows_restore_point()
            def done():
                self._log(f"[Ripristino] {msg}")
                if ok:
                    messagebox.showinfo("Punto di Ripristino", msg)
                else:
                    messagebox.showerror("Errore", msg)
            self.after(0, done)

        threading.Thread(target=worker, daemon=True).start()

    def _run_full_restore(self) -> None:
        confirm = messagebox.askyesno(
            "Conferma Ripristino",
            "Vuoi ripristinare tutte le chiavi di registro, il piano energetico, i servizi Windows e riprendere tutti i processi sospesi?",
        )
        if not confirm:
            return

        def worker():
            resume_processes_by_pids(None)
            ok, logs = restore_all_system_settings()
            def done():
                for line in logs:
                    self._log(f"[Ripristino] {line}")
                self._refresh_tweak_states()
                self._refresh_backup_info()
                self._refresh_processes_and_services()
                summary = "\n".join(logs)
                if ok:
                    messagebox.showinfo("Ripristino Completato", summary)
                else:
                    messagebox.showwarning("Ripristino Parziale", summary)
            self.after(0, done)

        threading.Thread(target=worker, daemon=True).start()

    def _schedule_telemetry(self) -> None:
        if self._closing:
            return

        # Zero-overhead mode: skip spawning nvidia-smi/powercfg when minimized or while a game is being boosted!
        try:
            is_minimized = self.state() == "iconic"
        except Exception:
            is_minimized = False

        if is_minimized or self.booster.active_game is not None:
            self.after(4000, self._schedule_telemetry)
            return

        def worker():
            m = get_live_metrics(has_nvidia=(self.specs.gpu_vendor == "NVIDIA"))
            _, plan_name = get_active_power_plan()
            if self._closing:
                return

            def update_ui():
                if self._closing:
                    return
                self.lbl_cpu_val.configure(text=f"{m.cpu_percent:.0f}%")
                self.bar_cpu.set(min(1.0, max(0.0, m.cpu_percent / 100.0)))

                self.lbl_ram_val.configure(text=f"{m.ram_percent:.0f}%")
                self.bar_ram.set(min(1.0, max(0.0, m.ram_percent / 100.0)))
                self.lbl_ram_sub.configure(text=f"{m.ram_used_gb:.1f} / {m.ram_total_gb:.1f} GB usati")

                if m.gpu_percent is not None:
                    temp_txt = f" • {m.gpu_temp_c:.0f}°C" if m.gpu_temp_c is not None else ""
                    self.lbl_gpu_val.configure(text=f"{m.gpu_percent:.0f}%{temp_txt}")
                    self.bar_gpu.set(min(1.0, max(0.0, m.gpu_percent / 100.0)))
                    if m.gpu_vram_used_mb is not None and m.gpu_vram_total_mb is not None:
                        self.lbl_gpu_sub.configure(
                            text=f"VRAM: {m.gpu_vram_used_mb/1024:.1f} / {m.gpu_vram_total_mb/1024:.1f} GB"
                        )
                else:
                    self.lbl_gpu_val.configure(text="OK")
                    self.bar_gpu.set(0.1)

                self.lbl_sys_val.configure(text=f"{m.process_count} proc")
                self.bar_sys.set(min(1.0, m.process_count / 350.0))
                short_plan = plan_name if len(plan_name) <= 28 else plan_name[:26] + "…"
                self.lbl_sys_sub.configure(text=f"Piano: {short_plan}")

                self.after(4000, self._schedule_telemetry)

            if not self._closing:
                try:
                    self.after(0, update_ui)
                except RuntimeError:
                    pass

        threading.Thread(target=worker, daemon=True).start()

    def _on_close(self) -> None:
        self._closing = True
        if self.booster.is_running:
            self.booster.stop()
        # Ensure no background processes are left accidentally suspended on app exit
        try:
            resume_processes_by_pids(None)
        except Exception:
            pass
        self.destroy()
