import logging
import os
from dataclasses import dataclass


logger = logging.getLogger("stitch.seed")


def env_int(name: str, default: int | None) -> int | None:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError:
        logger.warning("%s=%r is not an int; using %s", name, raw, default)
        return default


def configure_logging() -> None:
    level_name = os.getenv("LOG_LEVEL", "INFO").upper()
    level = getattr(logging, level_name, logging.INFO)
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )


@dataclass(frozen=True)
class SeedConfig:
    api_base_url: str
    facility_count: int | None
    http_timeout_seconds: float
    static_payload_dir: str | None
    random_seed: int | None


def load_config() -> SeedConfig:
    api_base_url = os.getenv("API_BASE_URL", "http://api:8000/api/v1")
    facility_count = env_int("FACILITY_COUNT", 200)
    http_timeout_seconds = float(os.getenv("HTTP_TIMEOUT_SECONDS", "10"))
    static_payload_dir = os.getenv("STATIC_PAYLOAD_DIR")
    random_seed = env_int("RANDOM_SEED", None)
    return SeedConfig(
        api_base_url=api_base_url,
        facility_count=facility_count,
        http_timeout_seconds=http_timeout_seconds,
        static_payload_dir=static_payload_dir,
        random_seed=random_seed,
    )
