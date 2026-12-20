"""
Backup & Restore engine for FPS Boost Pro.
Automatically snapshots original Windows registry settings, active power plan,
and game configuration files before any modification is applied.
"""

from __future__ import annotations

import datetime
import json
import os
import shutil
import subprocess
import sys
import winreg
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


def get_app_base_dir() -> Path:
    """Return writable base directory next to the executable or script."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


BACKUP_DIR = get_app_base_dir() / "backups"
STATE_FILE = BACKUP_DIR / "original_system_backup.json"
GAME_BACKUP_DIR = BACKUP_DIR / "game_configs"


HIVE_MAP = {
    "HKCU": winreg.HKEY_CURRENT_USER,
    "HKLM": winreg.HKEY_LOCAL_MACHINE,
}

REG_TYPE_MAP = {
    "REG_DWORD": winreg.REG_DWORD,
    "REG_SZ": winreg.REG_SZ,
    "REG_EXPAND_SZ": winreg.REG_EXPAND_SZ,
    "REG_QWORD": winreg.REG_QWORD,
}

REG_TYPE_REVERSE = {v: k for k, v in REG_TYPE_MAP.items()}


def ensure_dirs() -> None:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    GAME_BACKUP_DIR.mkdir(parents=True, exist_ok=True)


def _load_state() -> Dict[str, Any]:
    ensure_dirs()
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {
        "created_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "power_plan_guid": None,
        "registry": {},
        "services": {},
        "game_files": {},
    }


def _save_state(state: Dict[str, Any]) -> None:
    ensure_dirs()
    state["updated_at"] = datetime.datetime.now().isoformat(timespec="seconds")
    STATE_FILE.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")


def has_backup() -> bool:
    return STATE_FILE.exists()


def get_backup_summary() -> Dict[str, Any]:
    if not STATE_FILE.exists():
        return {"exists": False, "registry_count": 0, "services_count": 0, "game_files_count": 0}
    state = _load_state()
    return {
        "exists": True,
        "created_at": state.get("created_at"),
        "updated_at": state.get("updated_at"),
        "power_plan_guid": state.get("power_plan_guid"),
        "registry_count": len(state.get("registry", {})),
        "services_count": len(state.get("services", {})),
        "game_files_count": len(state.get("game_files", {})),
        "path": str(STATE_FILE),
    }


def backup_power_plan(guid: str) -> None:
    """Save the user's original power plan GUID only once (first time before tweaking)."""
    if not guid:
        return
    state = _load_state()
    if not state.get("power_plan_guid"):
        state["power_plan_guid"] = guid
        _save_state(state)


def backup_registry_value(hive_name: str, subkey: str, value_name: str) -> None:
    """Record the original value of a registry entry before changing it (idempotent)."""
    key_id = f"{hive_name}\\{subkey}::{value_name}"
    state = _load_state()
    if key_id in state["registry"]:
        return  # Keep original pre-optimization value

    hive = HIVE_MAP[hive_name]
    entry: Dict[str, Any] = {
        "hive": hive_name,
        "subkey": subkey,
        "name": value_name,
        "existed": False,
        "value": None,
        "reg_type": None,
    }
    try:
        with winreg.OpenKey(hive, subkey, 0, winreg.KEY_READ) as k:
            val, rtype = winreg.QueryValueEx(k, value_name)
            entry["existed"] = True
            entry["value"] = val
            entry["reg_type"] = REG_TYPE_REVERSE.get(rtype, "REG_SZ")
    except FileNotFoundError:
        entry["existed"] = False
    except OSError:
        entry["existed"] = False

    state["registry"][key_id] = entry
    _save_state(state)


def backup_service_start_type(service_name: str) -> None:
    """Record original Windows service Start value from registry before altering it."""
    state = _load_state()
    if service_name in state["services"]:
        return
    subkey = f"SYSTEM\\CurrentControlSet\\Services\\{service_name}"
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, subkey, 0, winreg.KEY_READ) as k:
            val, _ = winreg.QueryValueEx(k, "Start")
            state["services"][service_name] = int(val)
            _save_state(state)
    except OSError:
        pass


def backup_game_file(game_id: str, file_path: Path) -> Optional[Path]:
    """Create a safe backup copy of a game config file before modifying it."""
    ensure_dirs()
    if not file_path.exists():
        return None
    state = _load_state()
    key = str(file_path.resolve())
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_name = f"{game_id}_{file_path.name}.{ts}.bak"
    dest = GAME_BACKUP_DIR / safe_name

    # Also keep the very first original copy permanently recorded
    if key not in state["game_files"]:
        orig_name = f"{game_id}_ORIGINAL_{file_path.name}.bak"
        orig_dest = GAME_BACKUP_DIR / orig_name
        shutil.copy2(file_path, orig_dest)
        state["game_files"][key] = {
            "game_id": game_id,
            "original_path": key,
            "backup_path": str(orig_dest),
            "backed_up_at": datetime.datetime.now().isoformat(timespec="seconds"),
        }
        _save_state(state)

    shutil.copy2(file_path, dest)
    return dest


def restore_all_system_settings() -> Tuple[bool, List[str]]:
    """Restore original power plan, registry keys, services, and game config files."""
    logs: List[str] = []
    if not STATE_FILE.exists():
        return False, ["Nessun backup trovato da ripristinare."]

    state = _load_state()
    errors = 0

    # 1. Restore power plan
    orig_guid = state.get("power_plan_guid")
    if orig_guid:
        res = subprocess.run(
            ["powercfg", "/setactive", orig_guid],
            capture_output=True,
            text=True,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        if res.returncode == 0:
            logs.append(f"Piano energetico ripristinato ({orig_guid}).")
        else:
            errors += 1
            logs.append(f"Impossibile ripristinare il piano energetico: {res.stderr.strip()}")

    # 2. Restore registry values
    restored_reg = 0
    for _, entry in state.get("registry", {}).items():
        hive = HIVE_MAP.get(entry["hive"])
        if hive is None:
            continue
        subkey = entry["subkey"]
        name = entry["name"]
        try:
            if entry["existed"]:
                rtype = REG_TYPE_MAP.get(entry.get("reg_type", "REG_DWORD"), winreg.REG_DWORD)
                with winreg.CreateKeyEx(hive, subkey, 0, winreg.KEY_SET_VALUE) as k:
                    winreg.SetValueEx(k, name, 0, rtype, entry["value"])
            else:
                with winreg.OpenKey(hive, subkey, 0, winreg.KEY_SET_VALUE) as k:
                    try:
                        winreg.DeleteValue(k, name)
                    except FileNotFoundError:
                        pass
            restored_reg += 1
        except PermissionError:
            errors += 1
            logs.append(f"Permesso negato su {entry['hive']}\\{subkey}\\{name} (avvia come Amministratore).")
        except OSError as exc:
            errors += 1
            logs.append(f"Errore registro {name}: {exc}")

    if restored_reg:
        logs.append(f"Ripristinate {restored_reg} chiavi di registro originali.")

    # 3. Restore services
    restored_svc = 0
    for svc_name, start_val in state.get("services", {}).items():
        subkey = f"SYSTEM\\CurrentControlSet\\Services\\{svc_name}"
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, subkey, 0, winreg.KEY_SET_VALUE) as k:
                winreg.SetValueEx(k, "Start", 0, winreg.REG_DWORD, int(start_val))
            restored_svc += 1
        except PermissionError:
            errors += 1
            logs.append(f"Permesso negato nel ripristino servizio {svc_name}.")
        except OSError as exc:
            errors += 1
            logs.append(f"Errore ripristino servizio {svc_name}: {exc}")

    if restored_svc:
        logs.append(f"Ripristinati {restored_svc} servizi di sistema.")

    # 4. Restore game configs
    restored_games = 0
    for orig_path_str, info in state.get("game_files", {}).items():
        bak_path = Path(info["backup_path"])
        orig_path = Path(orig_path_str)
        if bak_path.exists():
            try:
                orig_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(bak_path, orig_path)
                restored_games += 1
            except OSError as exc:
                errors += 1
                logs.append(f"Errore ripristino config {orig_path.name}: {exc}")

    if restored_games:
        logs.append(f"Ripristinati {restored_games} file di configurazione giochi.")

    return errors == 0, logs


def create_windows_restore_point(description: str = "FPS Boost Pro - Pre-Ottimizzazione") -> Tuple[bool, str]:
    """Create a native Windows System Restore Point (requires Administrator)."""
    ps_cmd = (
        f"Enable-ComputerRestore -Drive 'C:\\' -ErrorAction SilentlyContinue; "
        f"Checkpoint-Computer -Description '{description}' -RestorePointType 'MODIFY_SETTINGS'"
    )
    try:
        res = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_cmd],
            capture_output=True,
            text=True,
            timeout=60,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        if res.returncode == 0:
            return True, "Punto di ripristino di Windows creato con successo!"
        err = (res.stderr or res.stdout).strip()
        if "frequency" in err.lower() or "1440" in err or "24" in err:
            return True, "Windows ha già creato un punto di ripristino recente (limite 24h di Windows)."
        return False, f"Impossibile creare il punto di ripristino: {err or 'richiede privilegi di Amministratore'}"
    except Exception as exc:
        return False, f"Errore durante la creazione del punto di ripristino: {exc}"
