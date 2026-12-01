# Author: Amol Navgire
import hashlib
import uuid
import base64
import logging
from pathlib import Path
from abc import ABC, abstractmethod
from typing import Optional, Tuple

logger = logging.getLogger("documind.storage")


class StorageAbstraction(ABC):
    """Abstract base for storage backends."""

    @staticmethod
    def _validate_stored_filename(stored_filename: str) -> str:
        candidate = Path(stored_filename)
        if not stored_filename or candidate.is_absolute() or candidate.name != stored_filename or stored_filename in {".", ".."}:
            raise ValueError("Invalid stored filename")
        return stored_filename
    
    @abstractmethod
    def save_upload(self, content: bytes, original_filename: str) -> Tuple[str, str]:
        """Save uploaded file, return (stored_filename, sha256_digest).
        
        Subclasses must ensure safe filename generation and path traversal protection.
        """
        pass
    
    @abstractmethod
    def get_download_url(self, stored_filename: str, expires_in: int = 3600) -> str:
        """Get signed download URL for a stored file."""
        pass
    
    @abstractmethod
    def file_exists(self, stored_filename: str) -> bool:
        """Check if a stored file exists."""
        pass
    
    @abstractmethod
    def delete_file(self, stored_filename: str) -> bool:
        """Delete a stored file. Returns True if file was deleted."""
        pass


class LocalStorage(StorageAbstraction):
    """Local file system storage for development."""
    
    def __init__(self, upload_dir: str = "backend/uploads"):
        self.upload_dir = Path(upload_dir)
        self.upload_dir.mkdir(parents=True, exist_ok=True)
    
    def _safe_filename(self, original_filename: str) -> str:
        """Generate safe filename using UUID, preserving extension."""
        suffix = Path(original_filename).suffix.lower() or ".bin"
        return f"{uuid.uuid4().hex}{suffix}"
    
    def save_upload(self, content: bytes, original_filename: str) -> Tuple[str, str]:
        stored_filename = self._safe_filename(original_filename)
        path = self.upload_dir / stored_filename
        path.write_bytes(content)
        digest = hashlib.sha256(content).hexdigest()
        return stored_filename, digest
    
    def get_download_url(self, stored_filename: str, expires_in: int = 3600) -> str:
        # Return local file path; in production, this would be a signed URL
        stored_filename = self._validate_stored_filename(stored_filename)
        path = self.upload_dir / stored_filename
        if path.exists():
            return str(path)
        return ""
    
    def file_exists(self, stored_filename: str) -> bool:
        stored_filename = self._validate_stored_filename(stored_filename)
        return (self.upload_dir / stored_filename).exists()
    
    def delete_file(self, stored_filename: str) -> bool:
        stored_filename = self._validate_stored_filename(stored_filename)
        path = self.upload_dir / stored_filename
        if path.exists():
            path.unlink()
            return True
        return False


class S3Storage(StorageAbstraction):
    """S3-compatible object storage for production."""
    
    def __init__(self, bucket_name: str, access_key: str, secret_key: str, 
                 region: str = "us-east-1", endpoint_url: str | None = None):
        import boto3
        self.s3 = boto3.client(
            "s3",
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            region_name=region,
            endpoint_url=endpoint_url,
        )
        self.bucket_name = bucket_name
    
    def _safe_filename(self, original_filename: str) -> str:
        suffix = Path(original_filename).suffix.lower() or ".bin"
        return f"{uuid.uuid4().hex}{suffix}"
    
    def save_upload(self, content: bytes, original_filename: str) -> Tuple[str, str]:
        stored_filename = self._safe_filename(original_filename)
        self.s3.put_object(
            Bucket=self.bucket_name,
            Key=stored_filename,
            Body=content,
            ContentType=self._get_mime_type(original_filename),
        )
        digest = hashlib.sha256(content).hexdigest()
        return stored_filename, digest
    
    def get_download_url(self, stored_filename: str, expires_in: int = 3600) -> str:
        stored_filename = self._validate_stored_filename(stored_filename)
        import urllib.parse
        return self.s3.generate_presigned_url(
            "get_object",
            Params={"Bucket": self.bucket_name, "Key": stored_filename},
            ExpiresIn=expires_in,
        )
    
    def file_exists(self, stored_filename: str) -> bool:
        stored_filename = self._validate_stored_filename(stored_filename)
        try:
            self.s3.head_object(Bucket=self.bucket_name, Key=stored_filename)
            return True
        except Exception as exc:
            error = getattr(exc, "response", {}).get("Error", {})
            if error.get("Code") in {"404", "NoSuchKey", "NotFound"}:
                return False
            logger.exception("Object-storage existence check failed")
            raise
    
    def delete_file(self, stored_filename: str) -> bool:
        stored_filename = self._validate_stored_filename(stored_filename)
        try:
            self.s3.delete_object(Bucket=self.bucket_name, Key=stored_filename)
            return True
        except Exception:
            logger.exception("Object-storage delete failed")
            raise
    
    def _get_mime_type(self, filename: str) -> str:
        suffix = Path(filename).suffix.lower()
        mime_map = {
            ".pdf": "application/pdf",
            ".txt": "text/plain",
            ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            ".csv": "text/csv",
            ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        }
        return mime_map.get(suffix, "application/octet-stream")


def get_storage_adapter(backend: str = "local", **kwargs) -> StorageAbstraction:
    """Factory function to get the appropriate storage adapter."""
    if backend == "s3":
        return S3Storage(
            bucket_name=kwargs.get("bucket_name", "documind-uploads"),
            access_key=kwargs.get("access_key", ""),
            secret_key=kwargs.get("secret_key", ""),
            region=kwargs.get("region", "us-east-1"),
            endpoint_url=kwargs.get("endpoint_url"),
        )
    return LocalStorage(upload_dir=kwargs.get("upload_dir", "backend/uploads"))
