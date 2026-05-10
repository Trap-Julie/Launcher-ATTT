# -*- coding: utf-8 -*-
"""
Launcher de mods pour Arms Trade Tycoon: Tanks.

Lancez avec:
    python launcher.py
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from tkinter import BooleanVar, StringVar, messagebox
import tkinter as tk
from tkinter import filedialog, ttk


DEFAULT_GAME_DIR = Path(r"D:\SteamLibrary\steamapps\common\Arms Trade Tycoon Tanks")
MODS_DIR_NAME = "Mods"
BACKUP_DIR_NAME = "Backup"
BACKUP_ORIGINALS_DIR = "originals"
BACKUP_MANIFEST_NAME = "backup_manifest.json"
CONFIG_PATH = Path(__file__).resolve().with_name("launcher_config.json")
LOG_PATH = Path(__file__).resolve().with_name("launcher.log")
APPLIED_FILES_PATH = Path(__file__).resolve().with_name("last_applied_files.txt")

CONFIG_VERSION = 1
MANIFEST_VERSION = 1


class LauncherError(Exception):
    """Erreur lisible par l'utilisateur."""


@dataclass
class ModInfo:
    folder_name: str
    path: Path
    files_path: Path | None = None
    name: str = ""
    version: str = ""
    author: str = ""
    description: str = ""
    valid: bool = True
    errors: list[str] = field(default_factory=list)

    @property
    def display_name(self) -> str:
        return self.name or self.folder_name

    @property
    def short_error(self) -> str:
        return "; ".join(self.errors)


@dataclass
class CopiedFile:
    mod_folder: str
    mod_name: str
    relative_path: str
    target_path: str
    overwrote_original: bool
    risk_note: str = ""


@dataclass
class ApplyResult:
    copied_files: list[CopiedFile] = field(default_factory=list)

    @property
    def copied_count(self) -> int:
        return len(self.copied_files)


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def read_json(path: Path, default: dict) -> dict:
    if not path.exists():
        return default
    try:
        with path.open("r", encoding="utf-8") as file:
            data = json.load(file)
        return data if isinstance(data, dict) else default
    except (OSError, json.JSONDecodeError):
        return default


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(path.suffix + ".tmp")
    with tmp_path.open("w", encoding="utf-8") as file:
        json.dump(data, file, indent=2, ensure_ascii=False)
    tmp_path.replace(path)


def path_is_inside(path: Path, parent: Path) -> bool:
    try:
        path.resolve(strict=False).relative_to(parent.resolve(strict=False))
        return True
    except ValueError:
        return False


def relative_path_key(path: Path) -> str:
    return path.as_posix()


def safe_target_path(game_dir: Path, relative_path: Path) -> Path:
    if relative_path.is_absolute() or ".." in relative_path.parts:
        raise LauncherError(f"Chemin de mod interdit: {relative_path}")

    if relative_path.parts:
        first_part = relative_path.parts[0].lower()
        protected_dirs = {MODS_DIR_NAME.lower(), BACKUP_DIR_NAME.lower()}
        if first_part in protected_dirs:
            raise LauncherError(
                f"Le mod tente d'ecrire dans un dossier protege: {relative_path}"
            )

    target = game_dir / relative_path
    if not path_is_inside(target, game_dir):
        raise LauncherError(f"Chemin de destination invalide: {relative_path}")
    return target


def risk_note_for_mod_file(relative_path: Path) -> str:
    lower_path = relative_path.as_posix().lower()
    lower_name = relative_path.name.lower()
    suffix = relative_path.suffix.lower()

    if suffix == ".exe":
        return "fichier executable: tres risque a remplacer"
    if lower_name in {"gameassembly.dll", "unityplayer.dll"}:
        return "DLL moteur Unity: remplacement tres sensible"
    if "/managed/" in lower_path and suffix == ".dll":
        return "DLL C# du jeu: doit correspondre exactement a la version du jeu"
    if lower_name in {"globalgamemanagers", "resources.assets"}:
        return "fichier Unity central: crash probable si version incompatible"
    if lower_name.startswith("sharedassets") or suffix in {".assets", ".ress", ".resource"}:
        return "asset Unity: crash possible si fichier incompatible ou mal exporte"
    if suffix in {".dll", ".bundle", ".bank"}:
        return "fichier sensible: verifier la compatibilite avec la version du jeu"
    return ""


def find_game_executable(game_dir: Path) -> Path | None:
    """Trouve le meilleur .exe sans choisir les outils de crash ou redist."""
    if not game_dir.exists():
        return None

    excluded_dirs = {
        MODS_DIR_NAME.lower(),
        BACKUP_DIR_NAME.lower(),
        "_commonredist",
        "redist",
        "redistributables",
    }
    excluded_name_bits = (
        "unitycrashhandler",
        "crashreport",
        "crashpad",
        "vcredist",
        "dxsetup",
        "dotnet",
        "unins",
        "setup",
        "install",
    )
    wanted_bits = ("arms", "trade", "tycoon", "tank")
    candidates: list[tuple[int, Path]] = []

    for root, dirs, files in os.walk(game_dir):
        root_path = Path(root)
        rel_parts = () if root_path == game_dir else root_path.relative_to(game_dir).parts

        dirs[:] = [
            directory
            for directory in dirs
            if directory.lower() not in excluded_dirs and not directory.startswith(".")
        ]
        if len(rel_parts) >= 4:
            dirs[:] = []

        for filename in files:
            if not filename.lower().endswith(".exe"):
                continue

            exe_path = root_path / filename
            lower_name = filename.lower()
            if any(bit in lower_name for bit in excluded_name_bits):
                continue

            score = 0
            if root_path == game_dir:
                score += 100
            score += sum(25 for bit in wanted_bits if bit in lower_name)
            score -= len(rel_parts) * 10
            candidates.append((score, exe_path))

    if not candidates:
        return None

    candidates.sort(key=lambda item: (item[0], -len(str(item[1]))), reverse=True)
    return candidates[0][1]


def find_recent_unity_logs(limit: int = 8) -> list[Path]:
    user_profile = os.environ.get("USERPROFILE")
    if not user_profile:
        return []

    local_low = Path(user_profile) / "AppData" / "LocalLow"
    if not local_low.exists():
        return []

    candidates: list[tuple[int, float, Path]] = []
    wanted_bits = ("arms", "trade", "tycoon", "tanks")
    for pattern in ("Player.log", "Player-prev.log"):
        try:
            paths = local_low.rglob(pattern)
            for path in paths:
                try:
                    stat = path.stat()
                except OSError:
                    continue
                lower_path = path.as_posix().lower()
                score = sum(10 for bit in wanted_bits if bit in lower_path)
                candidates.append((score, stat.st_mtime, path))
        except OSError:
            continue

    candidates.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return [path for _score, _mtime, path in candidates[:limit]]


def load_config() -> dict:
    default = {
        "version": CONFIG_VERSION,
        "game_dir": str(DEFAULT_GAME_DIR),
        "enabled_mods": [],
    }
    config = read_json(CONFIG_PATH, default)
    if not isinstance(config.get("enabled_mods"), list):
        config["enabled_mods"] = []
    if not config.get("game_dir"):
        config["game_dir"] = str(DEFAULT_GAME_DIR)
    return config


def save_config(enabled_mods: list[str], game_dir: Path | str) -> None:
    data = {
        "version": CONFIG_VERSION,
        "game_dir": str(game_dir),
        "enabled_mods": enabled_mods,
        "updated_at": now_iso(),
    }
    write_json(CONFIG_PATH, data)


def load_mods(mods_dir: Path) -> list[ModInfo]:
    if not mods_dir.exists():
        return []

    mods: list[ModInfo] = []
    for mod_dir in sorted((p for p in mods_dir.iterdir() if p.is_dir()), key=lambda p: p.name.lower()):
        info = ModInfo(folder_name=mod_dir.name, path=mod_dir)
        metadata_path = mod_dir / "mod.json"
        files_path = mod_dir / "files"
        info.files_path = files_path

        if not metadata_path.exists():
            info.valid = False
            info.errors.append("mod.json introuvable")
        else:
            try:
                with metadata_path.open("r", encoding="utf-8") as file:
                    metadata = json.load(file)
                if not isinstance(metadata, dict):
                    raise ValueError("mod.json doit contenir un objet JSON")
                info.name = str(metadata.get("name") or mod_dir.name)
                info.version = str(metadata.get("version") or "N/A")
                info.author = str(metadata.get("author") or "Inconnu")
                info.description = str(metadata.get("description") or "")
            except (OSError, json.JSONDecodeError, ValueError) as exc:
                info.valid = False
                info.errors.append(f"mod.json invalide ({exc})")

        if not files_path.exists() or not files_path.is_dir():
            info.valid = False
            info.errors.append("dossier files introuvable")
        elif not any(path.is_file() for path in files_path.rglob("*")):
            info.valid = False
            info.errors.append("aucun fichier dans files")

        if not info.name:
            info.name = mod_dir.name
        if not info.version:
            info.version = "N/A"
        if not info.author:
            info.author = "Inconnu"

        mods.append(info)

    return mods


class ModManager:
    def __init__(self, game_dir: Path) -> None:
        self.game_dir = game_dir
        self.mods_dir = game_dir / MODS_DIR_NAME
        self.backup_dir = game_dir / BACKUP_DIR_NAME
        self.originals_dir = self.backup_dir / BACKUP_ORIGINALS_DIR
        self.manifest_path = self.backup_dir / BACKUP_MANIFEST_NAME

    def ensure_game_ready(self) -> None:
        if not self.game_dir.exists() or not self.game_dir.is_dir():
            raise LauncherError(f"Dossier du jeu introuvable: {self.game_dir}")
        self.mods_dir.mkdir(parents=True, exist_ok=True)
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        self.originals_dir.mkdir(parents=True, exist_ok=True)

    def _load_manifest(self) -> dict:
        default = {
            "version": MANIFEST_VERSION,
            "game_dir": str(self.game_dir),
            "managed_files": {},
        }
        manifest = read_json(self.manifest_path, default)
        if not isinstance(manifest.get("managed_files"), dict):
            manifest["managed_files"] = {}
        return manifest

    def _save_manifest(self, managed_files: dict, active_mods: list[str] | None = None) -> None:
        manifest = {
            "version": MANIFEST_VERSION,
            "game_dir": str(self.game_dir),
            "active_mods": active_mods or [],
            "managed_files": managed_files,
            "updated_at": now_iso(),
        }
        write_json(self.manifest_path, manifest)

    def restore_originals(self) -> int:
        """Restaure les fichiers suivis par le dernier apply."""
        self.ensure_game_ready()
        manifest = self._load_manifest()
        managed_files = manifest.get("managed_files", {})
        restored_count = 0

        for rel_key, record in sorted(managed_files.items()):
            relative_path = Path(rel_key)
            target = safe_target_path(self.game_dir, relative_path)
            had_original = bool(record.get("had_original"))

            if had_original:
                backup_path_value = record.get("backup_path")
                if not backup_path_value:
                    raise LauncherError(f"Sauvegarde manquante dans le manifeste: {rel_key}")

                backup_path = self.backup_dir / Path(backup_path_value)
                if not backup_path.exists():
                    raise LauncherError(f"Fichier de sauvegarde introuvable: {backup_path}")

                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(backup_path, target)
                restored_count += 1
            else:
                # Fichier cree par un mod: il n'existait pas dans le jeu d'origine.
                if target.exists():
                    if target.is_file() or target.is_symlink():
                        target.unlink()
                        restored_count += 1
                    else:
                        raise LauncherError(
                            f"Impossible de retirer le fichier ajoute par un mod: {target}"
                        )
                self._cleanup_empty_parents(target.parent)

        self._save_manifest({})
        return restored_count

    def _cleanup_empty_parents(self, start_dir: Path) -> None:
        current = start_dir
        while current != self.game_dir and path_is_inside(current, self.game_dir):
            try:
                current.rmdir()
            except OSError:
                break
            current = current.parent

    def apply_mods(self, mods: list[ModInfo]) -> ApplyResult:
        self.ensure_game_ready()
        self.restore_originals()

        managed_files: dict[str, dict] = {}
        result = ApplyResult()

        for mod in mods:
            if not mod.valid or not mod.files_path:
                raise LauncherError(f"Mod invalide: {mod.folder_name} ({mod.short_error})")

            for source in sorted(mod.files_path.rglob("*")):
                if not source.is_file():
                    continue
                if source.is_symlink():
                    raise LauncherError(
                        f"Le mod {mod.folder_name} contient un lien symbolique non supporte: {source}"
                    )

                relative_path = source.relative_to(mod.files_path)
                target = safe_target_path(self.game_dir, relative_path)
                rel_key = relative_path_key(relative_path)

                if target.exists() and not target.is_file():
                    raise LauncherError(
                        f"Impossible de copier {rel_key}: la destination existe et n'est pas un fichier"
                    )

                if rel_key not in managed_files:
                    record = self._prepare_backup_for_target(relative_path, target)
                    managed_files[rel_key] = record
                managed_files[rel_key]["source_mod"] = mod.folder_name

                try:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(source, target)
                    result.copied_files.append(
                        CopiedFile(
                            mod_folder=mod.folder_name,
                            mod_name=mod.display_name,
                            relative_path=rel_key,
                            target_path=str(target),
                            overwrote_original=bool(managed_files[rel_key].get("had_original")),
                            risk_note=risk_note_for_mod_file(relative_path),
                        )
                    )
                except OSError as exc:
                    raise LauncherError(f"Probleme de copie pour {rel_key}: {exc}") from exc

        self._save_manifest(managed_files, [mod.folder_name for mod in mods])
        return result

    def _prepare_backup_for_target(self, relative_path: Path, target: Path) -> dict:
        if target.exists():
            backup_relative = Path(BACKUP_ORIGINALS_DIR) / relative_path
            backup_target = self.backup_dir / backup_relative
            try:
                backup_target.parent.mkdir(parents=True, exist_ok=True)
                if not backup_target.exists():
                    shutil.copy2(target, backup_target)
            except OSError as exc:
                raise LauncherError(f"Impossible de sauvegarder {relative_path}: {exc}") from exc

            return {
                "had_original": True,
                "backup_path": relative_path_key(backup_relative),
            }

        return {
            "had_original": False,
            "backup_path": None,
        }


class LauncherApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Arms Trade Tycoon: Tanks - Mod Launcher")
        self.geometry("900x640")
        self.minsize(780, 540)

        self.config_data = load_config()
        self.game_dir = Path(str(self.config_data.get("game_dir") or DEFAULT_GAME_DIR))
        self.manager = ModManager(self.game_dir)
        self.mods: list[ModInfo] = []
        self.mod_vars: dict[str, BooleanVar] = {}
        self.executable_path: Path | None = None

        self.game_dir_var = StringVar(value=str(self.game_dir))
        self.game_status_var = StringVar(value="")
        self.exe_status_var = StringVar(value="")
        self.mods_status_var = StringVar(value="")
        self.status_var = StringVar(value="Pret.")

        self._build_ui()
        self.refresh_all()

    def _build_ui(self) -> None:
        root = ttk.Frame(self, padding=12)
        root.pack(fill="both", expand=True)
        root.columnconfigure(0, weight=1)
        root.rowconfigure(1, weight=1)

        game_frame = ttk.LabelFrame(root, text="Jeu", padding=10)
        game_frame.grid(row=0, column=0, sticky="ew")
        game_frame.columnconfigure(1, weight=1)

        ttk.Label(game_frame, text="Dossier:").grid(row=0, column=0, sticky="w", padx=(0, 8))
        ttk.Entry(game_frame, textvariable=self.game_dir_var).grid(row=0, column=1, sticky="ew")
        ttk.Button(game_frame, text="Parcourir", command=self.browse_game_folder).grid(
            row=0, column=2, padx=(8, 0)
        )
        ttk.Button(game_frame, text="Sauvegarder", command=self.save_game_folder_from_entry).grid(
            row=0, column=3, padx=(8, 0)
        )
        ttk.Label(game_frame, textvariable=self.game_status_var).grid(row=1, column=1, columnspan=3, sticky="w")

        ttk.Label(game_frame, text="Executable:").grid(row=2, column=0, sticky="w", padx=(0, 8), pady=(6, 0))
        ttk.Label(game_frame, textvariable=self.exe_status_var, wraplength=720).grid(
            row=2, column=1, columnspan=3, sticky="w", pady=(6, 0)
        )

        mods_frame = ttk.LabelFrame(root, text="Mods", padding=10)
        mods_frame.grid(row=1, column=0, sticky="nsew", pady=(10, 0))
        mods_frame.columnconfigure(0, weight=1)
        mods_frame.rowconfigure(1, weight=1)

        toolbar = ttk.Frame(mods_frame)
        toolbar.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        toolbar.columnconfigure(0, weight=1)
        ttk.Label(toolbar, textvariable=self.mods_status_var).grid(row=0, column=0, sticky="w")
        ttk.Button(toolbar, text="Rafraichir", command=self.refresh_all).grid(row=0, column=1, padx=(8, 0))
        ttk.Button(toolbar, text="Ouvrir Mods", command=self.open_mods_folder).grid(row=0, column=2, padx=(8, 0))
        ttk.Button(toolbar, text="Rapport apply", command=self.open_applied_files_report).grid(
            row=0, column=3, padx=(8, 0)
        )
        ttk.Button(toolbar, text="Logs Unity", command=self.open_unity_logs).grid(row=0, column=4, padx=(8, 0))

        self.mods_canvas = tk.Canvas(mods_frame, borderwidth=0, highlightthickness=0)
        scrollbar = ttk.Scrollbar(mods_frame, orient="vertical", command=self.mods_canvas.yview)
        self.mods_canvas.configure(yscrollcommand=scrollbar.set)
        self.mods_canvas.grid(row=1, column=0, sticky="nsew")
        scrollbar.grid(row=1, column=1, sticky="ns")

        self.mods_list_frame = ttk.Frame(self.mods_canvas)
        self.mods_window = self.mods_canvas.create_window(
            (0, 0), window=self.mods_list_frame, anchor="nw"
        )
        self.mods_list_frame.bind(
            "<Configure>",
            lambda _event: self.mods_canvas.configure(scrollregion=self.mods_canvas.bbox("all")),
        )
        self.mods_canvas.bind(
            "<Configure>",
            lambda event: self.mods_canvas.itemconfigure(self.mods_window, width=event.width),
        )
        self.mods_canvas.bind_all("<MouseWheel>", self._on_mouse_wheel)

        actions = ttk.Frame(root)
        actions.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        actions.columnconfigure(0, weight=1)

        self.apply_button = ttk.Button(actions, text="Appliquer les mods", command=self.apply_selected_mods)
        self.apply_button.grid(row=0, column=1, padx=(8, 0))

        self.restore_button = ttk.Button(actions, text="Restaurer originaux", command=self.restore_originals)
        self.restore_button.grid(row=0, column=2, padx=(8, 0))

        self.launch_vanilla_button = ttk.Button(actions, text="Lancer sans mods", command=self.launch_without_mods)
        self.launch_vanilla_button.grid(row=0, column=3, padx=(8, 0))

        self.launch_button = ttk.Button(actions, text="Lancer le jeu", command=self.launch_game)
        self.launch_button.grid(row=0, column=4, padx=(8, 0))

        ttk.Label(root, textvariable=self.status_var).grid(row=3, column=0, sticky="ew", pady=(8, 0))

        log_frame = ttk.LabelFrame(root, text="Messages", padding=8)
        log_frame.grid(row=4, column=0, sticky="ew", pady=(8, 0))
        log_frame.columnconfigure(0, weight=1)
        self.log_text = tk.Text(log_frame, height=5, wrap="word", state="disabled")
        self.log_text.grid(row=0, column=0, sticky="ew")

    def _on_mouse_wheel(self, event: tk.Event) -> None:
        if self.mods_canvas.winfo_exists():
            self.mods_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def log(self, message: str) -> None:
        self.status_var.set(message)
        self.log_text.configure(state="normal")
        self.log_text.insert("end", f"[{datetime.now().strftime('%H:%M:%S')}] {message}\n")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")
        try:
            with LOG_PATH.open("a", encoding="utf-8") as file:
                file.write(f"[{now_iso()}] {message}\n")
        except OSError:
            pass

    def normalize_game_dir_input(self) -> Path:
        text = self.game_dir_var.get().strip().strip('"')
        if not text:
            raise LauncherError("Le chemin du jeu est vide.")
        return Path(text)

    def set_game_dir(self, game_dir: Path, save: bool) -> None:
        self.game_dir = game_dir
        self.manager = ModManager(self.game_dir)
        self.game_dir_var.set(str(self.game_dir))
        if save:
            save_config(self.selected_folder_names(), self.game_dir)
            self.log(f"Chemin du jeu sauvegarde: {self.game_dir}")
        self.refresh_all()

    def browse_game_folder(self) -> None:
        initial_path = self.game_dir if self.game_dir.exists() else DEFAULT_GAME_DIR.parent
        if not initial_path.exists():
            initial_path = Path.cwd()
        initial_dir = str(initial_path)
        selected = filedialog.askdirectory(
            title="Selectionner le dossier du jeu",
            initialdir=initial_dir,
        )
        if selected:
            self.game_dir_var.set(selected)
            self.save_game_folder_from_entry()

    def save_game_folder_from_entry(self) -> None:
        try:
            game_dir = self.normalize_game_dir_input()
            if not game_dir.exists() or not game_dir.is_dir():
                raise LauncherError(f"Dossier du jeu introuvable: {game_dir}")
            self.set_game_dir(game_dir, save=True)
        except (LauncherError, OSError) as exc:
            self.log(str(exc))
            messagebox.showerror("Erreur", str(exc))

    def refresh_all(self) -> None:
        self.config_data = load_config()
        game_exists = self.game_dir.exists() and self.game_dir.is_dir()

        if game_exists:
            self.game_status_var.set("Dossier trouve.")
            try:
                self.manager.ensure_game_ready()
                self.log(f"Dossier Mods pret: {self.manager.mods_dir}")
            except LauncherError as exc:
                self.game_status_var.set(str(exc))
                self.log(str(exc))
        else:
            self.game_status_var.set("Erreur: dossier du jeu introuvable.")
            self.log(f"Dossier du jeu introuvable: {self.game_dir}")

        self.executable_path = find_game_executable(self.game_dir)
        if self.executable_path:
            self.exe_status_var.set(str(self.executable_path))
        else:
            self.exe_status_var.set("Erreur: executable principal non trouve.")

        self.mods = load_mods(self.manager.mods_dir) if game_exists else []
        self._render_mods()
        self._update_buttons()

    def _render_mods(self) -> None:
        for child in self.mods_list_frame.winfo_children():
            child.destroy()

        self.mod_vars = {}
        enabled = set(self.config_data.get("enabled_mods", []))

        if not self.mods:
            ttk.Label(
                self.mods_list_frame,
                text="Aucun mod trouve. Placez chaque mod dans le dossier Mods du jeu.",
            ).pack(anchor="w", pady=8)
            self.mods_status_var.set("0 mod trouve")
            return

        valid_count = sum(1 for mod in self.mods if mod.valid)
        self.mods_status_var.set(f"{len(self.mods)} mod(s) trouve(s), {valid_count} valide(s)")

        for mod in self.mods:
            var = BooleanVar(value=mod.folder_name in enabled and mod.valid)
            self.mod_vars[mod.folder_name] = var

            row = ttk.Frame(self.mods_list_frame, padding=(0, 6))
            row.pack(fill="x", anchor="w")
            row.columnconfigure(1, weight=1)

            checkbox = ttk.Checkbutton(row, variable=var, command=self.on_selection_changed)
            checkbox.grid(row=0, column=0, rowspan=3, sticky="n", padx=(0, 8))
            if not mod.valid:
                checkbox.state(["disabled"])

            title = f"{mod.display_name} - v{mod.version} - {mod.author}"
            title_label = ttk.Label(row, text=title, font=("", 10, "bold"))
            title_label.grid(row=0, column=1, sticky="w")

            if mod.valid:
                description = mod.description or "Pas de description."
            else:
                description = f"Mod invalide: {mod.short_error}"
                title_label.configure(foreground="#9b1c1c")

            ttk.Label(row, text=description, wraplength=780).grid(row=1, column=1, sticky="w")
            ttk.Label(row, text=f"Dossier: {mod.folder_name}").grid(row=2, column=1, sticky="w")
            ttk.Separator(self.mods_list_frame).pack(fill="x", pady=2)

    def _update_buttons(self) -> None:
        game_ready = self.game_dir.exists() and self.game_dir.is_dir()
        apply_state = "normal" if game_ready else "disabled"
        launch_state = "normal" if game_ready and self.executable_path else "disabled"
        self.apply_button.configure(state=apply_state)
        self.restore_button.configure(state=apply_state)
        self.launch_vanilla_button.configure(state=launch_state)
        self.launch_button.configure(state=launch_state)

    def selected_valid_mods(self) -> list[ModInfo]:
        selected: list[ModInfo] = []
        mods_by_folder = {mod.folder_name: mod for mod in self.mods}
        for folder_name, var in self.mod_vars.items():
            mod = mods_by_folder.get(folder_name)
            if mod and mod.valid and var.get():
                selected.append(mod)
        return selected

    def selected_folder_names(self) -> list[str]:
        return [mod.folder_name for mod in self.selected_valid_mods()]

    def on_selection_changed(self) -> None:
        selected = self.selected_folder_names()
        try:
            save_config(selected, self.game_dir)
        except OSError as exc:
            self.log(f"Impossible de sauvegarder la configuration: {exc}")
            return
        self.log(f"Selection sauvegardee: {len(selected)} mod(s) coche(s).")

    def apply_selected_mods(self, show_success_message: bool = True) -> bool:
        selected = self.selected_valid_mods()
        risky_entries = self.collect_risky_entries(selected)
        if risky_entries and not self.confirm_risky_apply(risky_entries):
            self.log("Application annulee: fichier(s) Unity sensible(s) detecte(s).")
            return False

        try:
            apply_result = self.manager.apply_mods(selected)
            self.write_applied_files_report(selected, apply_result)
            save_config([mod.folder_name for mod in selected], self.game_dir)
        except LauncherError as exc:
            self.log(str(exc))
            messagebox.showerror("Erreur", str(exc))
            return False
        except OSError as exc:
            message = f"Probleme d'acces fichier: {exc}"
            self.log(message)
            messagebox.showerror("Erreur", message)
            return False

        if selected:
            message = f"{apply_result.copied_count} fichier(s) applique(s) pour {len(selected)} mod(s)."
        else:
            message = "Aucun mod actif. Les fichiers originaux ont ete restaures si necessaire."
        self.log(message)

        risky_files = [copied for copied in apply_result.copied_files if copied.risk_note]
        if risky_files:
            self.log(
                f"{len(risky_files)} fichier(s) sensible(s) detecte(s). Voir {APPLIED_FILES_PATH}."
            )
        else:
            self.log(f"Rapport d'application: {APPLIED_FILES_PATH}")

        if show_success_message:
            messagebox.showinfo("Mods appliques", message)
        return True

    def collect_risky_entries(self, mods: list[ModInfo]) -> list[tuple[str, str, str]]:
        risky_entries: list[tuple[str, str, str]] = []
        for mod in mods:
            if not mod.files_path:
                continue
            for source in sorted(mod.files_path.rglob("*")):
                if not source.is_file():
                    continue
                relative_path = source.relative_to(mod.files_path)
                risk_note = risk_note_for_mod_file(relative_path)
                if risk_note:
                    risky_entries.append((mod.display_name, relative_path_key(relative_path), risk_note))
        return risky_entries

    def confirm_risky_apply(self, risky_entries: list[tuple[str, str, str]]) -> bool:
        preview_lines = []
        for mod_name, relative_path, risk_note in risky_entries[:8]:
            preview_lines.append(f"- {mod_name}: {relative_path}\n  {risk_note}")

        hidden_count = len(risky_entries) - len(preview_lines)
        if hidden_count > 0:
            preview_lines.append(f"... et {hidden_count} autre(s) fichier(s) sensible(s).")

        message = (
            "Ce mod remplace au moins un fichier Unity sensible.\n\n"
            + "\n".join(preview_lines)
            + "\n\nSi le jeu ferme pendant le chargement, ce fichier est probablement incompatible "
            "avec la version actuelle du jeu.\n\nContinuer quand meme ?"
        )
        return messagebox.askyesno("Fichiers Unity sensibles", message)

    def write_applied_files_report(self, mods: list[ModInfo], result: ApplyResult) -> None:
        lines = [
            "Rapport d'application des mods",
            f"Date: {now_iso()}",
            f"Dossier du jeu: {self.game_dir}",
            f"Executable detecte: {self.executable_path or 'non detecte'}",
            "",
            "Mods actifs:",
        ]

        if mods:
            lines.extend(f"- {mod.display_name} ({mod.folder_name}) v{mod.version}" for mod in mods)
        else:
            lines.append("- Aucun mod actif")

        lines.extend(["", "Fichiers copies:"])
        if not result.copied_files:
            lines.append("- Aucun fichier copie; restauration des originaux uniquement.")
        else:
            for copied in result.copied_files:
                mode = "remplace un fichier existant" if copied.overwrote_original else "nouveau fichier"
                lines.append(f"- [{copied.mod_folder}] {copied.relative_path} -> {copied.target_path} ({mode})")
                if copied.risk_note:
                    lines.append(f"  AVERTISSEMENT: {copied.risk_note}")

        lines.extend(
            [
                "",
                "Lecture rapide:",
                "- Si le jeu vanilla fonctionne mais crash avec mod, testez un seul mod a la fois.",
                "- Les avertissements ne disent pas qu'un fichier est mauvais, seulement qu'il est sensible.",
                "- Un fichier Unity sensible incompatible avec la version du jeu peut provoquer UnityCrashHandler.",
            ]
        )

        try:
            APPLIED_FILES_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
        except OSError as exc:
            self.log(f"Impossible d'ecrire {APPLIED_FILES_PATH}: {exc}")

    def restore_originals(self) -> None:
        try:
            restored_count = self.manager.restore_originals()
            for var in self.mod_vars.values():
                var.set(False)
            save_config([], self.game_dir)
        except LauncherError as exc:
            self.log(str(exc))
            messagebox.showerror("Erreur", str(exc))
            return
        except OSError as exc:
            message = f"Probleme d'acces fichier: {exc}"
            self.log(message)
            messagebox.showerror("Erreur", message)
            return

        message = f"{restored_count} fichier(s) restaure(s)."
        self.log(message)
        messagebox.showinfo("Restauration terminee", message)

    def launch_game(self) -> None:
        if not self.executable_path or not self.executable_path.exists():
            message = "Executable principal non trouve. Rafraichissez ou verifiez le dossier du jeu."
            self.log(message)
            messagebox.showerror("Erreur", message)
            return

        if not self.apply_selected_mods(show_success_message=False):
            return

        selected_names = ", ".join(mod.display_name for mod in self.selected_valid_mods()) or "aucun"
        self.log(f"Lancement avec mods actifs: {selected_names}")
        self._start_game_process()

    def launch_without_mods(self) -> None:
        if not self.executable_path or not self.executable_path.exists():
            message = "Executable principal non trouve. Rafraichissez ou verifiez le dossier du jeu."
            self.log(message)
            messagebox.showerror("Erreur", message)
            return

        try:
            restored_count = self.manager.restore_originals()
        except LauncherError as exc:
            self.log(str(exc))
            messagebox.showerror("Erreur", str(exc))
            return
        except OSError as exc:
            message = f"Probleme d'acces fichier: {exc}"
            self.log(message)
            messagebox.showerror("Erreur", message)
            return

        self.log(f"Lancement sans mods apres restauration de {restored_count} fichier(s).")
        self._start_game_process()

    def _start_game_process(self) -> None:
        try:
            process = subprocess.Popen([str(self.executable_path)], cwd=str(self.game_dir))
        except OSError as exc:
            message = f"Impossible de lancer le jeu: {exc}"
            self.log(message)
            messagebox.showerror("Erreur", message)
            return

        self.log(f"Executable lance: {self.executable_path} (PID {process.pid})")
        self.log(f"Journal du launcher: {LOG_PATH}")
        started_at = time.monotonic()
        watcher = threading.Thread(
            target=self._watch_game_process,
            args=(process, started_at),
            daemon=True,
        )
        watcher.start()

    def _watch_game_process(self, process: subprocess.Popen, started_at: float) -> None:
        exit_code = process.wait()
        elapsed = int(time.monotonic() - started_at)

        def update_ui() -> None:
            self.log(f"Processus du jeu ferme apres {elapsed}s avec code de sortie {exit_code}.")
            if elapsed < 60:
                self.log(
                    "Fermeture rapide detectee: consultez last_applied_files.txt et les logs Unity."
                )

        try:
            self.after(0, update_ui)
        except tk.TclError:
            pass

    def open_applied_files_report(self) -> None:
        if not APPLIED_FILES_PATH.exists():
            message = "Aucun rapport d'application pour le moment. Appliquez un mod d'abord."
            self.log(message)
            messagebox.showinfo("Rapport apply", message)
            return

        try:
            if sys.platform.startswith("win"):
                os.startfile(APPLIED_FILES_PATH)  # type: ignore[attr-defined]
            else:
                messagebox.showinfo("Rapport apply", str(APPLIED_FILES_PATH))
        except OSError as exc:
            message = f"Impossible d'ouvrir le rapport: {exc}"
            self.log(message)
            messagebox.showerror("Erreur", message)

    def open_unity_logs(self) -> None:
        logs = find_recent_unity_logs()
        if not logs:
            message = "Aucun Player.log Unity trouve dans AppData\\LocalLow."
            self.log(message)
            messagebox.showinfo("Logs Unity", message)
            return

        latest_log = logs[0]
        report_path = Path(__file__).resolve().with_name("unity_logs_found.txt")
        try:
            lines = ["Logs Unity trouves:", ""]
            lines.extend(f"- {path}" for path in logs)
            report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        except OSError:
            pass

        self.log(f"Log Unity recent: {latest_log}")
        self.log(f"Liste des logs Unity: {report_path}")
        try:
            if sys.platform.startswith("win"):
                os.startfile(latest_log)  # type: ignore[attr-defined]
            else:
                messagebox.showinfo("Log Unity recent", str(latest_log))
        except OSError as exc:
            message = f"Impossible d'ouvrir le log Unity: {exc}"
            self.log(message)
            messagebox.showerror("Erreur", message)

    def open_mods_folder(self) -> None:
        try:
            self.manager.ensure_game_ready()
            if sys.platform.startswith("win"):
                os.startfile(self.manager.mods_dir)  # type: ignore[attr-defined]
            else:
                messagebox.showinfo("Dossier Mods", str(self.manager.mods_dir))
        except LauncherError as exc:
            self.log(str(exc))
            messagebox.showerror("Erreur", str(exc))
        except OSError as exc:
            message = f"Impossible d'ouvrir le dossier Mods: {exc}"
            self.log(message)
            messagebox.showerror("Erreur", message)


def main() -> None:
    app = LauncherApp()
    app.mainloop()


if __name__ == "__main__":
    main()
