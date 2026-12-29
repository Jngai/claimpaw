"""Runtime configuration loaded from environment variables."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


def _detect_repo_root() -> Path:
    here = Path(__file__).resolve()
    packaged = here.parents[1]
    source_tree = here.parents[2]
    if (source_tree / "sample-data").exists() or (source_tree / "backend").exists():
        return source_tree
    if (packaged / "sample-data").exists():
        return packaged
    return source_tree


REPO_ROOT = _detect_repo_root()
DEFAULT_DATA_DIR = REPO_ROOT / "sample-data"


def data_dir() -> Path:
    override = os.getenv("CLAIMPAW_DATA_DIR")
    if override:
        path = Path(override)
        return path if path.is_absolute() else REPO_ROOT / path
    return DEFAULT_DATA_DIR


def default_user_id() -> str:
    return os.getenv("CLAIMPAW_USER_ID", "owner-alex-rivera")


def aws_region() -> str:
    return os.getenv("AWS_REGION") or os.getenv("AWS_DEFAULT_REGION") or "us-east-1"


def model_id() -> str:
    return os.getenv("CLAIMPAW_MODEL_ID", "us.amazon.nova-2-lite-v1:0")


def max_tokens() -> int:
    return int(os.getenv("CLAIMPAW_MAX_TOKENS", "2048"))


def max_agent_turns() -> int:
    return int(os.getenv("CLAIMPAW_MAX_AGENT_TURNS", "12"))


def document_store_dir() -> Path:
    override = os.getenv("CLAIMPAW_DOCUMENT_STORE")
    if override:
        path = Path(override)
        return path if path.is_absolute() else REPO_ROOT / path
    return REPO_ROOT / ".data" / "documents"


def max_upload_bytes() -> int:
    return int(os.getenv("CLAIMPAW_MAX_UPLOAD_BYTES", str(10 * 1024 * 1024)))


def aws_document_extraction_enabled() -> bool:
    return os.getenv("CLAIMPAW_ENABLE_AWS_DOCUMENT_EXTRACTION", "").lower() in {"1", "true", "yes"}


def rag_index_dir() -> Path:
    override = os.getenv("CLAIMPAW_RAG_INDEX")
    if override:
        path = Path(override)
        return path if path.is_absolute() else REPO_ROOT / path
    return REPO_ROOT / ".data" / "rag"


def workflow_store_dir() -> Path:
    override = os.getenv("CLAIMPAW_WORKFLOW_STORE")
    if override:
        path = Path(override)
        return path if path.is_absolute() else REPO_ROOT / path
    return REPO_ROOT / ".data" / "workflows"


def cors_origins() -> list[str]:
    raw = os.getenv("CLAIMPAW_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    return [item.strip() for item in raw.split(",") if item.strip()]
