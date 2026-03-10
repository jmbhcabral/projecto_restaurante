# ./djangoapp/commerce/services/gcs_upload.py
from __future__ import annotations

import os
from dataclasses import dataclass

from google.cloud import storage
from google.oauth2 import service_account


@dataclass(frozen=True)
class GcsUploadResult:
    gcs_path: str
    public_url: str


def _get_required_env(name: str) -> str:
    v = (os.getenv(name) or "").strip()
    if not v:
        raise RuntimeError(f"Missing required env var: {name}")
    return v


def _build_storage_client() -> storage.Client:
    # English comment: Prefer explicit service-account credentials in containers.
    project = os.getenv("GOOGLE_CLOUD_PROJECT") or os.getenv("GCP_PROJECT") or ""
    cred_path = (os.getenv("GOOGLE_APPLICATION_CREDENTIALS") or "").strip()

    if cred_path:
        credentials = service_account.Credentials.from_service_account_file(cred_path)
        return storage.Client(project=project or credentials.project_id, credentials=credentials)

    # English comment: Fallback to ADC (works on GCE/GKE with metadata server).
    return storage.Client(project=project or None)


def upload_file_to_gcs(*, file_obj, content_type: str, folder: str) -> GcsUploadResult:
    bucket_name = _get_required_env("GCS_BUCKET_NAME")

    client = _build_storage_client()
    bucket = client.bucket(bucket_name)

    filename = getattr(file_obj, "name", "upload.bin")
    filename = filename.replace("\\", "/").split("/")[-1]
    blob_path = f"{folder}/{filename}"

    blob = bucket.blob(blob_path)
    blob.upload_from_file(file_obj, content_type=content_type)

    # English comment: If you serve via CDN, you might store a public_url separately.
    public_url = blob.public_url

    return GcsUploadResult(gcs_path=blob_path, public_url=public_url)