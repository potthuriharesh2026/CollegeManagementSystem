from __future__ import annotations

import hashlib
import os
import re
import socket
import struct
from dataclasses import dataclass
from typing import ClassVar, Protocol
from uuid import UUID

import boto3
from botocore.config import Config
from django.conf import settings

from apps.core.errors import ValidationDomainError

_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")
_ALLOWED_EXTENSIONS = frozenset({".pdf", ".jpg", ".jpeg", ".png", ".webp", ".csv", ".xlsx"})


@dataclass(frozen=True, slots=True)
class ScanResult:
    """Result of malware scanning an uploaded file payload."""

    clean: bool
    engine: str
    detail: str = "OK"


class MalwareScanner(Protocol):
    """Protocol for pluggable malware scanners."""

    def scan_bytes(self, data: bytes) -> ScanResult:
        """Inspect raw file bytes and return scan verdict."""
        ...


class StubCleanScanner:
    """Deterministic scanner for local development/tests; flags EICAR test signature."""

    EICAR_SIGNATURE = b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"

    def scan_bytes(self, data: bytes) -> ScanResult:
        if self.EICAR_SIGNATURE in data:
            return ScanResult(clean=False, engine="stub", detail="EICAR-Test-Signature")
        return ScanResult(clean=True, engine="stub", detail="OK")


class ClamAVScanner:
    """ClamAV clamd INSTREAM TCP scanner adapter."""

    def __init__(
        self, host: str | None = None, port: int | None = None, timeout: float = 10.0
    ) -> None:
        self.host = host or settings.CLAMAV_HOST
        self.port = port or settings.CLAMAV_PORT
        self.timeout = timeout

    def scan_bytes(self, data: bytes) -> ScanResult:
        with socket.create_connection((self.host, self.port), timeout=self.timeout) as sock:
            sock.sendall(b"zINSTREAM\x00")
            chunk_size = 8192
            for offset in range(0, len(data), chunk_size):
                chunk = data[offset : offset + chunk_size]
                sock.sendall(struct.pack("!I", len(chunk)) + chunk)
            sock.sendall(struct.pack("!I", 0))
            response = sock.recv(4096).decode("utf-8", errors="replace").strip("\x00\r\n ")

        if response.endswith("OK"):
            return ScanResult(clean=True, engine="clamav", detail=response)
        return ScanResult(clean=False, engine="clamav", detail=response or "Malware detected")


def get_malware_scanner() -> MalwareScanner:
    """Return configured malware scanner backend."""
    backend = getattr(settings, "MALWARE_SCANNER_BACKEND", "stub")
    if backend == "clamav":
        return ClamAVScanner()
    return StubCleanScanner()


def sanitize_filename(filename: str) -> str:
    """Strip path components and unsafe characters from uploaded filenames."""
    base = os.path.basename(filename or "upload.bin").strip()
    cleaned = _SAFE_FILENAME_RE.sub("_", base)
    return cleaned[:120] or "upload.bin"


def validate_upload(*, filename: str, content_type: str, size_bytes: int) -> tuple[str, str]:
    """Validate uploaded filename extension, MIME type, and size limit."""
    safe_name = sanitize_filename(filename)
    _, ext = os.path.splitext(safe_name.lower())
    if ext not in _ALLOWED_EXTENSIONS:
        raise ValidationDomainError(f"Unsupported file extension: {ext or '(none)'}")

    normalized_mime = (content_type or "").split(";", 1)[0].strip().lower()
    allowed_mimes: set[str] = set(getattr(settings, "ALLOWED_UPLOAD_MIME_TYPES", set()))
    if normalized_mime not in allowed_mimes:
        raise ValidationDomainError(f"Unsupported content type: {normalized_mime or '(unknown)'}")

    max_size = int(getattr(settings, "BOLT_MAX_UPLOAD_SIZE", 10 * 1024 * 1024))
    if size_bytes <= 0 or size_bytes > max_size:
        raise ValidationDomainError(f"File size must be between 1 and {max_size} bytes")

    return safe_name, normalized_mime


def compute_sha256(data: bytes) -> str:
    """Return hex SHA-256 digest for uploaded bytes."""
    return hashlib.sha256(data).hexdigest()


class StorageBackend(Protocol):
    """Protocol for object storage operations."""

    def put_bytes(self, *, key: str, data: bytes, content_type: str) -> None: ...

    def generate_download_url(self, *, key: str, expires_in: int | None = None) -> str: ...


class InMemoryStorageBackend:
    """In-memory object store for fast deterministic tests."""

    _objects: ClassVar[dict[str, tuple[bytes, str]]] = {}

    @classmethod
    def clear(cls) -> None:
        cls._objects.clear()

    def put_bytes(self, *, key: str, data: bytes, content_type: str) -> None:
        self._objects[key] = (data, content_type)

    def get_bytes(self, key: str) -> bytes | None:
        entry = self._objects.get(key)
        return entry[0] if entry else None

    def generate_download_url(self, *, key: str, expires_in: int | None = None) -> str:
        ttl = expires_in or int(getattr(settings, "S3_PRESIGNED_EXPIRY_SECONDS", 300))
        return f"https://storage.local/{key}?expires_in={ttl}"


class S3StorageBackend:
    """Thin boto3 S3/MinIO wrapper for tenant-prefixed object storage and signed URLs."""

    def __init__(self) -> None:
        self._client = boto3.client(
            "s3",
            endpoint_url=settings.S3_ENDPOINT_URL,
            aws_access_key_id=settings.S3_ACCESS_KEY_ID,
            aws_secret_access_key=settings.S3_SECRET_ACCESS_KEY,
            region_name=settings.S3_REGION_NAME,
            config=Config(signature_version="s3v4"),
        )
        self._bucket = settings.S3_BUCKET_NAME

    @staticmethod
    def build_object_key(*, institution_id: UUID, document_id: UUID, safe_filename: str) -> str:
        return f"tenants/{institution_id}/documents/{document_id}/{safe_filename}"

    def put_bytes(self, *, key: str, data: bytes, content_type: str) -> None:
        self._client.put_object(
            Bucket=self._bucket,
            Key=key,
            Body=data,
            ContentType=content_type,
        )

    def generate_download_url(self, *, key: str, expires_in: int | None = None) -> str:
        ttl = expires_in or int(getattr(settings, "S3_PRESIGNED_EXPIRY_SECONDS", 300))
        return self._client.generate_presigned_url(
            "get_object",
            Params={"Bucket": self._bucket, "Key": key},
            ExpiresIn=ttl,
        )


def get_storage_backend() -> StorageBackend:
    """Return configured storage backend ('s3' or 'memory')."""
    if getattr(settings, "STORAGE_BACKEND", "s3") == "memory":
        return InMemoryStorageBackend()
    return S3StorageBackend()
