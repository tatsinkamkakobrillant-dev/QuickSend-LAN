"""Tests for the shared repository storage and HTTP API."""

from __future__ import annotations

import io
import http.client
import sqlite3
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from feature.shared_repository import (
    SharedRepository,
    create_repository_server,
)
from feature.shared_repository_client import download_file, list_files, upload_file


class SharedRepositoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.repository = SharedRepository(
            self.root / "shared",
            retention_days=30,
            max_upload_bytes=2 * 1024 * 1024,
        )
        self.server = create_repository_server(
            "127.0.0.1",
            0,
            self.repository,
            cleanup_interval=60,
        )
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.server_url = f"http://127.0.0.1:{self.server.address[1]}"

    def tearDown(self) -> None:
        self.server.shutdown()
        self.thread.join(timeout=3)
        self.tmp.cleanup()

    def test_upload_search_download_and_database_persistence(self) -> None:
        source = self.root / "rapport été.txt"
        content = (b"Contenu du depot partage\x00" * 10_000)
        source.write_bytes(content)

        uploaded = upload_file(self.server_url, source)
        self.assertEqual(uploaded["filename"], source.name)
        self.assertEqual(uploaded["size"], len(content))
        uploaded_at = datetime.fromisoformat(str(uploaded["uploaded_at"]))
        expires_at = datetime.fromisoformat(str(uploaded["expires_at"]))
        self.assertEqual(expires_at - uploaded_at, timedelta(days=30))

        results = list_files(self.server_url, "été")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["id"], uploaded["id"])
        self.assertEqual(results[0]["filename"], source.name)

        target = self.root / "download" / source.name
        download_file(self.server_url, str(uploaded["id"]), target)
        self.assertEqual(target.read_bytes(), content)

        reopened = SharedRepository(self.root / "shared", retention_days=30)
        persisted = reopened.list_files()
        self.assertEqual(len(persisted), 1)
        self.assertEqual(persisted[0].filename, source.name)

    def test_expired_upload_is_removed_from_disk_and_database(self) -> None:
        item = self.repository.store_upload("ancienne-note.txt", io.BytesIO(b"archive"), 7)
        past = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
        connection = sqlite3.connect(self.repository.database_path)
        try:
            with connection:
                connection.execute(
                    "UPDATE shared_files SET expires_at = ? WHERE id = ?",
                    (past, item.id),
                )
        finally:
            connection.close()

        self.assertEqual(self.repository.cleanup_expired(), 1)
        self.assertFalse(self.repository.file_path(item.id).exists())
        self.assertEqual(self.repository.list_files(), [])

    def test_startup_removes_files_without_database_records(self) -> None:
        orphan = self.repository.files_dir / f"{'a' * 32}.bin"
        interrupted_upload = self.repository.files_dir / ".upload-interrupted"
        orphan.write_bytes(b"orphan")
        interrupted_upload.write_bytes(b"partial")

        SharedRepository(self.root / "shared", retention_days=30)

        self.assertFalse(orphan.exists())
        self.assertFalse(interrupted_upload.exists())

    def test_upload_normalizes_paths_and_rejects_mismatched_sizes(self) -> None:
        safe_item = self.repository.store_upload("../secret.txt", io.BytesIO(b"x"), 1)
        self.assertEqual(safe_item.filename, "secret.txt")
        self.assertTrue(self.repository.file_path(safe_item.id).is_file())

        with self.assertRaises(ValueError):
            self.repository.store_upload("short.txt", io.BytesIO(b"x"), 2)

        self.assertEqual(len(self.repository.list_files()), 1)
        stored_paths = list(self.repository.files_dir.iterdir())
        self.assertEqual(len(stored_paths), 1)

    def test_server_rejects_uploads_over_configured_limit(self) -> None:
        connection = http.client.HTTPConnection(
            "127.0.0.1",
            self.server.address[1],
            timeout=3,
        )
        connection.putrequest("POST", "/api/files")
        connection.putheader(
            "Content-Length",
            str(self.repository.max_upload_bytes + 1),
        )
        connection.putheader("X-File-Name", "too-large.bin")
        connection.endheaders()
        response = connection.getresponse()
        self.assertEqual(response.status, 413)
        response.read()
        connection.close()
        self.assertEqual(self.repository.list_files(), [])


if __name__ == "__main__":
    unittest.main()
