import asyncio

from stitch.client import AsyncStitchClient, env_bearer_token_headers_provider

from .client import post_payloads
from .config import configure_logging, load_config, logger
from .payloads import iter_payloads


async def run() -> None:
    configure_logging()
    cfg = load_config()

    logger.info("Seed starting")
    logger.info("API_BASE_URL=%s", cfg.api_base_url)
    logger.info("FACILITY_COUNT=%s", cfg.facility_count)

    payloads = iter_payloads(
        static_payload_dir=cfg.static_payload_dir,
        facility_count=cfg.facility_count,
        random_seed=cfg.random_seed,
    )
    headers_provider = env_bearer_token_headers_provider()
    headers_provider()

    async with AsyncStitchClient(
        base_url=cfg.api_base_url,
        timeout=cfg.http_timeout_seconds,
        headers_provider=headers_provider,
    ) as client:
        await client.wait_for_health()
        await post_payloads(client, payloads)

    logger.info("Seed finished successfully")


def main() -> None:
    asyncio.run(run())


if __name__ == "__main__":
    main()
