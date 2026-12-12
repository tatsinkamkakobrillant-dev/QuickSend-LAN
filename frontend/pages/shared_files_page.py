"""Shared repository page for uploading, searching, and downloading files."""

from __future__ import annotations

import json
import threading
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk

from feature.shared_repository_client import download_file, list_files, upload_file


_DEFAULT_SERVER_URL = ""
_CLIENT_CONFIG = Path.home() / ".quicksend-lan" / "repository.json"


class SharedFilesPage(ctk.CTkFrame):
    def __init__(self, parent, on_navigate=None, state=None):
        super().__init__(parent, fg_color="transparent")
        self.on_navigate = on_navigate
        self.state = state
        self._busy = False
        self._server_url = self._load_server_url()

        ctk.CTkLabel(
            self,
            text="Espace partagé",
            font=("Arial", 23, "bold"),
            text_color="#142D4E",
        ).pack(anchor="w", padx=20, pady=(20, 8))

        ctk.CTkLabel(
            self,
            text="Déposez des fichiers sur le serveur du réseau local, puis recherchez-les et téléchargez-les.",
            font=("Arial", 13),
            text_color="#52647A",
            wraplength=800,
        ).pack(anchor="w", padx=20, pady=(0, 12))

        self.repository_frame = ctk.CTkFrame(
            self,
            fg_color="white",
            corner_radius=12,
            border_width=1,
            border_color="#DCE5F2",
        )
        self.repository_frame.pack(fill="both", expand=True, padx=20, pady=10)

        connection_row = ctk.CTkFrame(self.repository_frame, fg_color="transparent")
        connection_row.pack(fill="x", padx=16, pady=(16, 8))
        ctk.CTkLabel(
            connection_row,
            text="Adresse du serveur",
            font=("Arial", 12, "bold"),
            text_color="#142D4E",
        ).pack(side="left", padx=(0, 10))
        self.server_entry = ctk.CTkEntry(
            connection_row,
            width=300,
            placeholder_text="http://192.168.1.10:8765",
        )
        if self._server_url:
            self.server_entry.insert(0, self._server_url)
        self.server_entry.pack(side="left", padx=(0, 8))

        self.refresh_button = ctk.CTkButton(
            connection_row,
            text="↻ Actualiser",
            height=34,
            command=self.refresh,
        )
        self.refresh_button.pack(side="left", padx=(0, 8))

        self.upload_button = ctk.CTkButton(
            connection_row,
            text="Déposer un fichier",
            height=34,
            fg_color="#168653",
            hover_color="#116B42",
            command=self.choose_upload,
        )
        self.upload_button.pack(side="right")

        search_row = ctk.CTkFrame(self.repository_frame, fg_color="transparent")
        search_row.pack(fill="x", padx=16, pady=(0, 8))
        self.search_entry = ctk.CTkEntry(
            search_row,
            placeholder_text="Rechercher par nom de fichier",
            width=320,
        )
        self.search_entry.pack(side="left", padx=(0, 8))
        ctk.CTkButton(
            search_row,
            text="Rechercher",
            height=32,
            command=self.refresh,
        ).pack(side="left")

        self.status_label = ctk.CTkLabel(
            self.repository_frame,
            text="La date d’expiration est indiquée pour chaque fichier.",
            font=("Arial", 12),
            text_color="#52647A",
            anchor="w",
        )
        self.status_label.pack(fill="x", padx=18, pady=(4, 6))

        self.files_frame = ctk.CTkScrollableFrame(
            self.repository_frame,
            fg_color="#F8FAFD",
            corner_radius=8,
        )
        self.files_frame.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        if self._server_url:
            self.refresh()
        else:
            self.status_label.configure(
                text="Saisissez l’adresse affichée par le PC serveur, puis actualisez."
            )

    @staticmethod
    def _load_server_url() -> str:
        try:
            config = json.loads(_CLIENT_CONFIG.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return _DEFAULT_SERVER_URL
        except (OSError, json.JSONDecodeError):
            return _DEFAULT_SERVER_URL
        url = config.get("server_url") if isinstance(config, dict) else None
        return url if isinstance(url, str) and url else _DEFAULT_SERVER_URL

    def _alive(self) -> bool:
        try:
            return bool(self.winfo_exists())
        except Exception:
            return False

    def _current_server_url(self) -> str:
        url = self.server_entry.get().strip().rstrip("/")
        if not url:
            raise ValueError("Saisissez l’adresse du serveur QuickSend.")
        return url

    def _save_server_url(self, url: str) -> None:
        _CLIENT_CONFIG.parent.mkdir(parents=True, exist_ok=True)
        _CLIENT_CONFIG.write_text(
            json.dumps({"server_url": url}, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def refresh(self) -> None:
        if self._busy:
            return
        try:
            url = self._current_server_url()
            query = self.search_entry.get().strip()
            self._save_server_url(url)
        except ValueError as exc:
            self.status_label.configure(text=str(exc))
            return
        except OSError as exc:
            messagebox.showerror("Espace partagé", str(exc))
            return

        self._set_busy(True, "Connexion au serveur…")
        threading.Thread(
            target=self._refresh_worker,
            args=(url, query),
            daemon=True,
        ).start()

    def _refresh_worker(self, url: str, query: str) -> None:
        try:
            files = list_files(url, query)
        except Exception as exc:
            self.after(0, lambda error=exc: self._show_error(error))
            return
        self.after(0, lambda: self._show_files(files))

    def _show_files(self, files: list[dict[str, str | int]]) -> None:
        if not self._alive():
            return
        self._clear_files()
        if not files:
            ctk.CTkLabel(
                self.files_frame,
                text="Aucun fichier trouvé dans l’espace partagé.",
                font=("Arial", 13),
                text_color="#718096",
            ).pack(pady=32)
        else:
            for item in files:
                self._add_file_row(item)
        self._set_busy(
            False,
            f"{len(files)} fichier(s) disponible(s) · date d’expiration indiquée pour chacun.",
        )

    def _add_file_row(self, item: dict[str, str | int]) -> None:
        row = ctk.CTkFrame(self.files_frame, fg_color="white", corner_radius=8)
        row.pack(fill="x", padx=6, pady=4)
        row.grid_columnconfigure(0, weight=1)
        filename = str(item["filename"])
        size = int(item["size"])
        size_label = self._format_size(size)

        ctk.CTkLabel(
            row,
            text=filename,
            font=("Arial", 12, "bold"),
            text_color="#142D4E",
            anchor="w",
        ).grid(row=0, column=0, padx=12, pady=(8, 0), sticky="ew")
        ctk.CTkLabel(
            row,
            text=f"{size_label} · expire le {self._format_date(str(item['expires_at']))}",
            font=("Arial", 11),
            text_color="#718096",
            anchor="w",
        ).grid(row=1, column=0, padx=12, pady=(0, 8), sticky="ew")
        ctk.CTkButton(
            row,
            text="Télécharger",
            width=110,
            height=32,
            command=lambda entry=dict(item): self.choose_download(entry),
        ).grid(row=0, column=1, rowspan=2, padx=12, pady=8)

    @staticmethod
    def _format_size(size: int) -> str:
        if size < 1024:
            return f"{size} o"
        if size < 1024 * 1024:
            return f"{size / 1024:.1f} Ko"
        if size < 1024 * 1024 * 1024:
            return f"{size / (1024 * 1024):.1f} Mo"
        return f"{size / (1024 * 1024 * 1024):.1f} Go"

    @staticmethod
    def _format_date(value: str) -> str:
        try:
            from datetime import datetime

            return datetime.fromisoformat(value).astimezone().strftime("%d/%m/%Y %H:%M")
        except ValueError:
            return value

    def choose_upload(self) -> None:
        if self._busy:
            return
        source = filedialog.askopenfilename(title="Choisir le fichier à déposer")
        if not source:
            return
        try:
            url = self._current_server_url()
            self._save_server_url(url)
        except (OSError, ValueError) as exc:
            messagebox.showerror("Espace partagé", str(exc))
            return

        self._set_busy(True, f"Envoi de {Path(source).name}…")
        threading.Thread(
            target=self._upload_worker,
            args=(url, source),
            daemon=True,
        ).start()

    def _upload_worker(self, url: str, source: str) -> None:
        try:
            result = upload_file(url, source)
        except Exception as exc:
            self.after(0, lambda error=exc: self._show_error(error))
            return
        self.after(0, lambda: self._upload_complete(str(result["filename"])))

    def _upload_complete(self, filename: str) -> None:
        if not self._alive():
            return
        self._set_busy(False, f"Fichier déposé : {filename}")
        messagebox.showinfo("Espace partagé", f"« {filename} » est disponible sur le serveur.")
        self.refresh()

    def choose_download(self, item: dict[str, str | int]) -> None:
        if self._busy:
            return
        destination = filedialog.asksaveasfilename(
            title="Enregistrer le fichier",
            initialfile=str(item["filename"]),
        )
        if not destination:
            return
        try:
            url = self._current_server_url()
            self._save_server_url(url)
        except (OSError, ValueError) as exc:
            messagebox.showerror("Espace partagé", str(exc))
            return

        self._set_busy(True, f"Téléchargement de {item['filename']}…")
        threading.Thread(
            target=self._download_worker,
            args=(url, str(item["id"]), destination),
            daemon=True,
        ).start()

    def _download_worker(self, url: str, file_id: str, destination: str) -> None:
        try:
            path = download_file(url, file_id, destination)
        except Exception as exc:
            self.after(0, lambda error=exc: self._show_error(error))
            return
        self.after(0, lambda: self._download_complete(path))

    def _download_complete(self, path: Path) -> None:
        if not self._alive():
            return
        self._set_busy(False, f"Fichier téléchargé : {path.name}")
        messagebox.showinfo("Espace partagé", f"Fichier enregistré dans :\n{path}")

    def _show_error(self, error: Exception) -> None:
        if not self._alive():
            return
        self._set_busy(False, "Impossible de joindre le serveur ou de traiter la demande.")
        messagebox.showerror("Espace partagé", str(error))

    def _clear_files(self) -> None:
        for widget in self.files_frame.winfo_children():
            widget.destroy()

    def _set_busy(self, busy: bool, message: str) -> None:
        if not self._alive():
            return
        self._busy = busy
        state = "disabled" if busy else "normal"
        self.refresh_button.configure(state=state)
        self.upload_button.configure(state=state)
        self.status_label.configure(text=message)
