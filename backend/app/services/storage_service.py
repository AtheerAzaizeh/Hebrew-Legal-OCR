"""File storage service.

Uses Supabase Storage when credentials are configured; otherwise falls back to
the local filesystem (./storage) so the app runs end-to-end without cloud creds.
"""
from __future__ import annotations

import uuid
from pathlib import Path

from app.core.config import settings


class StorageService:
    def __init__(self) -> None:
        self._use_supabase = bool(settings.supabase_url and settings.supabase_service_key)
        if self._use_supabase:
            from supabase import create_client

            self._client = create_client(
                settings.supabase_url, settings.supabase_service_key
            )
            self._bucket = settings.supabase_bucket
        else:
            self._root = Path(settings.local_storage_dir)
            self._root.mkdir(parents=True, exist_ok=True)

    def upload(self, user_id: str, filename: str, data: bytes, content_type: str) -> str:
        """Store bytes and return a storage path/key."""
        key = f"{user_id}/{uuid.uuid4()}_{filename}"
        if self._use_supabase:
            self._client.storage.from_(self._bucket).upload(
                key, data, {"content-type": content_type, "upsert": "true"}
            )
            return key
        dest = self._root / key
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        return str(dest)

    def download(self, storage_path: str) -> bytes:
        if self._use_supabase:
            return self._client.storage.from_(self._bucket).download(storage_path)
        return Path(storage_path).read_bytes()


_storage: StorageService | None = None


def get_storage() -> StorageService:
    global _storage
    if _storage is None:
        _storage = StorageService()
    return _storage
