from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse


PROJECT_ROOT = Path(__file__).resolve().parent.parent
EVALUATION_ROOT = Path(__file__).resolve().parent
RAGAS_ENV_PATH = EVALUATION_ROOT / ".env.ragas"


@dataclass(frozen=True)
class ApiSettings:
    api_key: str
    base_url: str
    model: str

    def validate(self, label: str) -> None:
        missing = [name for name, value in (
            ("API_KEY", self.api_key), ("BASE_URL", self.base_url), ("MODEL", self.model),
        ) if not value]
        if missing:
            raise ValueError(f"{label} missing: {', '.join(missing)}")
        parsed = urlparse(self.base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError(f"{label} BASE_URL must be a valid HTTP(S) URL")


@dataclass(frozen=True)
class RagasSettings:
    judge: ApiSettings
    dataset_generator: ApiSettings
    embedding: ApiSettings
    timeout_seconds: int
    max_workers: int
    batch_size: int
    dataset_batch_size: int
    dataset_max_tokens: int
    judge_max_tokens: int
    random_seed: int
    remote_data_transfer_approved: bool

    def validate_remote(self, *, require_embedding: bool) -> None:
        if not self.remote_data_transfer_approved:
            raise ValueError(
                "RAGAS_REMOTE_DATA_TRANSFER_APPROVED must be true before external calls"
            )
        self.judge.validate("RAGAS judge")
        if require_embedding:
            self.embedding.validate("RAGAS embedding")


def load_ragas_settings() -> RagasSettings:
    _load_environment()
    judge = _api("RAGAS_JUDGE")
    dataset = ApiSettings(
        api_key=os.environ.get("RAGAS_DATASET_API_KEY", "") or judge.api_key,
        base_url=os.environ.get("RAGAS_DATASET_BASE_URL", "") or judge.base_url,
        model=os.environ.get("RAGAS_DATASET_MODEL", "") or judge.model,
    )
    embedding = ApiSettings(
        api_key=os.environ.get("RAGAS_EMBEDDING_API_KEY", "")
        or os.environ.get("RAG_EMBEDDING_API_KEY", ""),
        base_url=os.environ.get("RAGAS_EMBEDDING_BASE_URL", "")
        or os.environ.get("RAG_EMBEDDING_BASE_URL", ""),
        model=os.environ.get("RAGAS_EMBEDDING_MODEL", "")
        or os.environ.get("RAG_EMBEDDING_MODEL", ""),
    )
    return RagasSettings(
        judge=judge,
        dataset_generator=dataset,
        embedding=embedding,
        timeout_seconds=_integer("RAGAS_TIMEOUT_SECONDS", 120, minimum=1),
        max_workers=_integer("RAGAS_MAX_WORKERS", 2, minimum=1),
        batch_size=_integer("RAGAS_BATCH_SIZE", 20, minimum=1),
        dataset_batch_size=_integer("RAGAS_DATASET_BATCH_SIZE", 5, minimum=1),
        dataset_max_tokens=_integer("RAGAS_DATASET_MAX_TOKENS", 2048, minimum=128),
        judge_max_tokens=_integer("RAGAS_JUDGE_MAX_TOKENS", 2048, minimum=128),
        random_seed=_integer("RAGAS_RANDOM_SEED", 42, minimum=0),
        remote_data_transfer_approved=os.environ.get(
            "RAGAS_REMOTE_DATA_TRANSFER_APPROVED", "false"
        ).strip().lower() in {"1", "true", "yes", "on"},
    )


def _api(prefix: str) -> ApiSettings:
    return ApiSettings(
        api_key=os.environ.get(f"{prefix}_API_KEY", ""),
        base_url=os.environ.get(f"{prefix}_BASE_URL", "").rstrip("/"),
        model=os.environ.get(f"{prefix}_MODEL", ""),
    )


def _integer(name: str, default: int, *, minimum: int) -> int:
    try:
        value = int(os.environ.get(name, str(default)))
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer") from exc
    if value < minimum:
        raise ValueError(f"{name} must be at least {minimum}")
    return value


def _load_environment() -> None:
    values = _read_env(PROJECT_ROOT / ".env")
    values.update(_read_env(RAGAS_ENV_PATH))
    for key, value in values.items():
        os.environ.setdefault(key, value)


def _read_env(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    values: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values
