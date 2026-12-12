"""HTTP file repository for sharing files with other devices on a LAN."""

from __future__ import annotations

import ipaddress
import json
import logging
import os
import re
import shutil
import sqlite3
import tempfile
import threading
import uuid
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import BinaryIO, Iterator
from urllib.parse import parse_qs, quote, unquote, urlsplit


_LOGGER = logging.getLogger(__name__)
MAX_UPLOAD_BYTES = 2 * 1024 * 1024 * 1024
_COPY_CHUNK_SIZE = 64 * 1024
_FILE_ID_PATTERN = re.compile(r"^[0-9a-f]{32}$")


@dataclass(frozen=True)
class SharedFile:
    id: str
    filename: str
    size: int
    uploaded_at: str
    expires_at: str

    def as_dict(self) -> dict[str, str | int]:
        return asdict(self)


class SharedRepository:
    """Stores uploaded file bytes on disk and searchable metadata in SQLite."""

    def __init__(
        self,
        storage_dir: str | Path,
        retention_days: int = 30,
        max_upload_bytes: int = MAX_UPLOAD_BYTES,
    ) -> None:
        if retention_days < 1:
            raise ValueError("La durée de conservation doit être positive.")
        if max_upload_bytes < 1:
            raise ValueError("La taille maximale doit être positive.")

        self.storage_dir = Path(storage_dir).expanduser()
        self.files_dir = self.storage_dir / "files"
        self.database_path = self.storage_dir / "repository.sqlite3"
        self.retention = timedelta(days=retention_days)
        self.max_upload_bytes = max_upload_bytes

        self.files_dir.mkdir(parents=True, exist_ok=True)
        self._initialize_database()
        self.cleanup_expired()
        self._cleanup_orphaned_files()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.database_path, timeout=30)
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def _initialize_database(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS shared_files (
                    id TEXT PRIMARY KEY,
                    filename TEXT NOT NULL,
                    size INTEGER NOT NULL CHECK (size >= 0),
                    uploaded_at TEXT NOT NULL,
                    expires_at TEXT NOT NULL
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS shared_files_expires_at "
                "ON shared_files (expires_at)"
            )

    @staticmethod
    def _safe_filename(filename: str) -> str:
        filename = filename.replace("\\", "/").rsplit("/", 1)[-1].strip()
        if (
            not filename
            or filename in {".", ".."}
            or len(filename.encode("utf-8")) > 255
            or any(ord(character) < 32 or ord(character) == 127 for character in filename)
        ):
            raise ValueError("Nom de fichier invalide.")
        return filename

    @staticmethod
    def _file_from_row(row: sqlite3.Row) -> SharedFile:
        return SharedFile(
            id=row["id"],
            filename=row["filename"],
            size=row["size"],
            uploaded_at=row["uploaded_at"],
            expires_at=row["expires_at"],
        )

    def store_upload(self, filename: str, source: BinaryIO, size: int) -> SharedFile:
        if size < 0 or size > self.max_upload_bytes:
            raise ValueError(
                f"La taille du fichier doit être comprise entre 0 et "
                f"{self.max_upload_bytes} octets."
            )
        safe_name = self._safe_filename(filename)
        file_id = uuid.uuid4().hex
        final_path = self.files_dir / f"{file_id}.bin"
        temporary_path: str | None = None

        try:
            with tempfile.NamedTemporaryFile(
                mode="wb",
                dir=self.files_dir,
                prefix=".upload-",
                delete=False,
            ) as temporary:
                temporary_path = temporary.name
                remaining = size
                while remaining:
                    chunk = source.read(min(_COPY_CHUNK_SIZE, remaining))
                    if not chunk:
                        raise ValueError("Le contenu reçu est plus court que prévu.")
                    temporary.write(chunk)
                    remaining -= len(chunk)

            os.replace(temporary_path, final_path)
            temporary_path = None
            uploaded_at = datetime.now(timezone.utc)
            item = SharedFile(
                id=file_id,
                filename=safe_name,
                size=size,
                uploaded_at=uploaded_at.isoformat(),
                expires_at=(uploaded_at + self.retention).isoformat(),
            )

            with self._connect() as connection:
                connection.execute(
                    """
                    INSERT INTO shared_files (id, filename, size, uploaded_at, expires_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        item.id,
                        item.filename,
                        item.size,
                        item.uploaded_at,
                        item.expires_at,
                    ),
                )
            return item
        except Exception:
            final_path.unlink(missing_ok=True)
            raise
        finally:
            if temporary_path:
                Path(temporary_path).unlink(missing_ok=True)

    def list_files(self, query: str = "") -> list[SharedFile]:
        self.cleanup_expired()
        query = query.strip()
        if len(query) > 200:
            raise ValueError("La recherche ne peut pas dépasser 200 caractères.")

        with self._connect() as connection:
            connection.row_factory = sqlite3.Row
            if query:
                escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
                rows = connection.execute(
                    """
                    SELECT id, filename, size, uploaded_at, expires_at
                    FROM shared_files
                    WHERE filename LIKE ? ESCAPE '\\'
                    ORDER BY uploaded_at DESC, id DESC
                    """,
                    (f"%{escaped}%",),
                ).fetchall()
            else:
                rows = connection.execute(
                    """
                    SELECT id, filename, size, uploaded_at, expires_at
                    FROM shared_files
                    ORDER BY uploaded_at DESC, id DESC
                    """
                ).fetchall()
        return [self._file_from_row(row) for row in rows]

    def get_file(self, file_id: str) -> SharedFile | None:
        if not _FILE_ID_PATTERN.fullmatch(file_id):
            return None
        self.cleanup_expired()
        with self._connect() as connection:
            connection.row_factory = sqlite3.Row
            row = connection.execute(
                """
                SELECT id, filename, size, uploaded_at, expires_at
                FROM shared_files
                WHERE id = ?
                """,
                (file_id,),
            ).fetchone()
        return self._file_from_row(row) if row else None

    def file_path(self, file_id: str) -> Path:
        if not _FILE_ID_PATTERN.fullmatch(file_id):
            raise ValueError("Identifiant de fichier invalide.")
        return self.files_dir / f"{file_id}.bin"

    def cleanup_expired(self) -> int:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as connection:
            connection.row_factory = sqlite3.Row
            expired = connection.execute(
                "SELECT id FROM shared_files WHERE expires_at <= ?",
                (now,),
            ).fetchall()

            removed = 0
            for row in expired:
                path = self.file_path(row["id"])
                try:
                    path.unlink(missing_ok=True)
                except OSError:
                    _LOGGER.exception("Impossible de supprimer le fichier expiré %s.", path)
                    continue
                connection.execute(
                    "DELETE FROM shared_files WHERE id = ?",
                    (row["id"],),
                )
                removed += 1
        return removed

    def _cleanup_orphaned_files(self) -> None:
        with self._connect() as connection:
            known_ids = {
                row[0] for row in connection.execute("SELECT id FROM shared_files")
            }

        for path in self.files_dir.iterdir():
            if not path.is_file():
                continue
            if path.name.startswith(".upload-") or (
                path.suffix == ".bin" and path.stem not in known_ids
            ):
                path.unlink()


class _RepositoryHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True
    block_on_close = False

    def __init__(self, address, repository: SharedRepository) -> None:
        self.repository = repository
        super().__init__(address, _RepositoryRequestHandler)


class _RepositoryRequestHandler(BaseHTTPRequestHandler):
    server_version = "QuickSendRepository"
    sys_version = ""

    @property
    def repository(self) -> SharedRepository:
        return self.server.repository  # type: ignore[attr-defined]

    def _send_json(self, status: int, value: object) -> None:
        body = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _require_lan_client(self) -> bool:
        try:
            address = ipaddress.ip_address(self.client_address[0])
        except ValueError:
            self._send_json(403, {"error": "Accès réservé au réseau local."})
            return False
        if not (
            address.is_private
            or address.is_loopback
            or address.is_link_local
        ):
            self._send_json(403, {"error": "Accès réservé au réseau local."})
            return False
        return True

    def do_GET(self) -> None:
        if not self._require_lan_client():
            return
        parsed = urlsplit(self.path)
        if parsed.path == "/api/files":
            query = parse_qs(parsed.query).get("q", [""])[0]
            try:
                files = self.repository.list_files(query)
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
                return
            except sqlite3.Error:
                _LOGGER.exception("Impossible de lire la base du dépôt partagé.")
                self._send_json(500, {"error": "Erreur lors de la lecture du dépôt."})
                return
            self._send_json(200, {"files": [item.as_dict() for item in files]})
            return

        match = re.fullmatch(r"/api/files/([0-9a-f]{32})/download", parsed.path)
        if not match:
            self._send_json(404, {"error": "Fichier introuvable."})
            return

        try:
            item = self.repository.get_file(match.group(1))
        except sqlite3.Error:
            _LOGGER.exception("Impossible de lire la base du dépôt partagé.")
            self._send_json(500, {"error": "Erreur lors de la lecture du dépôt."})
            return
        if item is None:
            self._send_json(404, {"error": "Fichier introuvable ou expiré."})
            return

        try:
            source = self.repository.file_path(item.id).open("rb")
        except FileNotFoundError:
            self._send_json(404, {"error": "Le fichier n’est plus disponible."})
            return

        with source:
            self.send_response(200)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(item.size))
            self.send_header(
                "Content-Disposition",
                f"attachment; filename*=UTF-8''{quote(item.filename, safe='')}",
            )
            self.end_headers()
            try:
                shutil.copyfileobj(source, self.wfile, _COPY_CHUNK_SIZE)
            except (BrokenPipeError, ConnectionResetError):
                return

    def do_POST(self) -> None:
        if not self._require_lan_client():
            return
        if urlsplit(self.path).path != "/api/files":
            self._send_json(404, {"error": "Route introuvable."})
            return

        try:
            size = int(self.headers.get("Content-Length", ""))
        except ValueError:
            self._send_json(400, {"error": "Taille de fichier invalide."})
            return
        if size < 0 or size > self.repository.max_upload_bytes:
            self._send_json(
                413,
                {
                    "error": (
                        f"La taille maximale autorisée est "
                        f"{self.repository.max_upload_bytes} octets."
                    )
                },
            )
            return

        encoded_name = self.headers.get("X-File-Name", "")
        try:
            filename = unquote(encoded_name, errors="strict")
            item = self.repository.store_upload(filename, self.rfile, size)
        except (UnicodeDecodeError, ValueError) as exc:
            self._send_json(400, {"error": str(exc)})
            return
        except sqlite3.Error:
            _LOGGER.exception("Impossible d’enregistrer les métadonnées du dépôt.")
            self._send_json(500, {"error": "Erreur lors de l’enregistrement du dépôt."})
            return
        except OSError as exc:
            self._send_json(500, {"error": f"Écriture impossible sur le serveur : {exc}"})
            return

        self._send_json(201, item.as_dict())


class SharedRepositoryServer:
    """Owns the HTTP listener and periodic cleanup worker."""

    def __init__(
        self,
        host: str,
        port: int,
        repository: SharedRepository,
        cleanup_interval: float = 3600,
    ) -> None:
        if cleanup_interval <= 0:
            raise ValueError("L’intervalle de nettoyage doit être positif.")
        self._httpd = _RepositoryHTTPServer((host, port), repository)
        self._cleanup_interval = cleanup_interval
        self._stop_event = threading.Event()
        self._cleanup_thread = threading.Thread(
            target=self._cleanup_loop,
            name="QuickSendRepositoryCleanup",
            daemon=True,
        )

    @property
    def address(self) -> tuple[str, int]:
        return self._httpd.server_address[:2]

    def serve_forever(self) -> None:
        self._cleanup_thread.start()
        try:
            self._httpd.serve_forever()
        finally:
            self.close()

    def shutdown(self) -> None:
        self._httpd.shutdown()
        self.close()

    def close(self) -> None:
        self._stop_event.set()
        self._httpd.server_close()
        if self._cleanup_thread.is_alive():
            self._cleanup_thread.join(timeout=2)

    def _cleanup_loop(self) -> None:
        while not self._stop_event.wait(self._cleanup_interval):
            try:
                self._httpd.repository.cleanup_expired()
            except (OSError, sqlite3.Error):
                _LOGGER.exception("Le nettoyage des fichiers expirés a échoué.")


def create_repository_server(
    host: str,
    port: int,
    repository: SharedRepository,
    cleanup_interval: float = 3600,
) -> SharedRepositoryServer:
    return SharedRepositoryServer(host, port, repository, cleanup_interval)
