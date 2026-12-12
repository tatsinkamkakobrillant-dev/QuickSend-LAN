"""HTTP client for the shared QuickSend file repository."""

from __future__ import annotations

import http.client
import json
import os
import tempfile
from pathlib import Path
from urllib.parse import quote, urlencode, urlsplit

from feature.shared_repository import MAX_UPLOAD_BYTES


_CHUNK_SIZE = 64 * 1024


def _connection(server_url: str, timeout: float = 30) -> tuple[http.client.HTTPConnection, str]:
    parsed = urlsplit(server_url.strip())
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("Adresse du serveur invalide. Utilisez http://IP:port.")

    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError("Le port du serveur est invalide.") from exc

    if parsed.scheme == "https":
        connection: http.client.HTTPConnection = http.client.HTTPSConnection(
            parsed.hostname,
            port,
            timeout=timeout,
        )
    else:
        connection = http.client.HTTPConnection(
            parsed.hostname,
            port,
            timeout=timeout,
        )
    base_path = parsed.path.rstrip("/")
    return connection, base_path


def _response_error(response: http.client.HTTPResponse) -> str:
    body = response.read()
    try:
        message = json.loads(body.decode("utf-8")).get("error")
    except (UnicodeDecodeError, json.JSONDecodeError, AttributeError):
        message = None
    return str(message or response.reason or f"Erreur HTTP {response.status}")


def list_files(server_url: str, query: str = "") -> list[dict[str, str | int]]:
    connection, base_path = _connection(server_url)
    endpoint = f"{base_path}/api/files"
    if query:
        endpoint = f"{endpoint}?{urlencode({'q': query})}"

    try:
        connection.request("GET", endpoint)
        response = connection.getresponse()
        if response.status != 200:
            raise RuntimeError(_response_error(response))
        value = json.loads(response.read().decode("utf-8"))
        files = value.get("files")
        if not isinstance(files, list):
            raise RuntimeError("Réponse invalide du serveur de fichiers.")
        return files
    finally:
        connection.close()


def upload_file(server_url: str, source_path: str | Path) -> dict[str, str | int]:
    path = Path(source_path).expanduser()
    if not path.is_file():
        raise FileNotFoundError(f"Fichier introuvable : {path}")

    connection, base_path = _connection(server_url, timeout=60)
    size = path.stat().st_size
    if size > MAX_UPLOAD_BYTES:
        raise ValueError(
            f"La taille maximale autorisée est {MAX_UPLOAD_BYTES} octets."
        )
    try:
        connection.putrequest("POST", f"{base_path}/api/files")
        connection.putheader("Content-Type", "application/octet-stream")
        connection.putheader("Content-Length", str(size))
        connection.putheader("X-File-Name", quote(path.name, safe=""))
        connection.endheaders()

        with path.open("rb") as source:
            while True:
                chunk = source.read(_CHUNK_SIZE)
                if not chunk:
                    break
                connection.send(chunk)

        response = connection.getresponse()
        if response.status != 201:
            raise RuntimeError(_response_error(response))
        result = json.loads(response.read().decode("utf-8"))
        if not isinstance(result, dict) or not result.get("id"):
            raise RuntimeError("Réponse invalide du serveur de fichiers.")
        return result
    finally:
        connection.close()


def download_file(
    server_url: str,
    file_id: str,
    destination: str | Path,
) -> Path:
    if len(file_id) != 32 or any(character not in "0123456789abcdef" for character in file_id):
        raise ValueError("Identifiant de fichier invalide.")

    connection, base_path = _connection(server_url, timeout=60)
    path = Path(destination).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: str | None = None

    try:
        connection.request("GET", f"{base_path}/api/files/{file_id}/download")
        response = connection.getresponse()
        if response.status != 200:
            raise RuntimeError(_response_error(response))

        expected_size = response.getheader("Content-Length")
        try:
            expected_size = int(expected_size) if expected_size is not None else None
        except ValueError as exc:
            raise RuntimeError("Taille de téléchargement invalide.") from exc

        received = 0
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".part",
            delete=False,
        ) as temporary:
            temporary_path = temporary.name
            while True:
                chunk = response.read(_CHUNK_SIZE)
                if not chunk:
                    break
                temporary.write(chunk)
                received += len(chunk)

        if expected_size is not None and received != expected_size:
            raise RuntimeError("Le fichier téléchargé est incomplet.")
        os.replace(temporary_path, path)
        temporary_path = None
        return path
    finally:
        connection.close()
        if temporary_path:
            Path(temporary_path).unlink(missing_ok=True)
