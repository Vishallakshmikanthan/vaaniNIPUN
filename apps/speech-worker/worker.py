"""
MOD-05: Optional Standalone Async Speech Worker (`apps/speech-worker/worker.py`).
Consumes Redis `vaani:speech_jobs` queue when `REDIS_URL` is configured, invokes the
configured optional ASR adapter (e.g. `WHISPER_URL` or `SARVAM_API_KEY`) inside `tmpfs` RAM,
and explicitly zero-wipes raw audio buffers immediately after transcription.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os

logging.basicConfig(level=logging.INFO, format="%(asctime)s [speech-worker] %(levelname)s %(message)s")
logger = logging.getLogger("vaani.speech_worker")


async def run_worker_loop() -> None:
    redis_url = os.getenv("REDIS_URL", "").strip()
    logger.info("Starting VaaniNIPUN MOD-05 Dual-Pass Speech Worker (AUDIO_RETENTION_DAYS=%s)", os.getenv("AUDIO_RETENTION_DAYS", "0"))
    if not redis_url:
        logger.info("No REDIS_URL set — API handles in-process async tmpfs Dual-Pass jobs directly. Worker standing by.")
        while True:
            await asyncio.sleep(30)

    import redis.asyncio as aioredis  # type: ignore[import-untyped]
    from apps.api.services.speech import run_dual_pass_on_audio

    client = aioredis.from_url(redis_url, decode_responses=False)
    logger.info("Connected to Redis queue at %s", redis_url)
    while True:
        item = await client.blpop("vaani:speech_jobs", timeout=5)
        if not item:
            continue
        _, raw_payload = item
        job = json.loads(raw_payload.decode("utf-8"))
        scored, meta = await run_dual_pass_on_audio(
            assessment_id=job["assessment_id"],
            student_id=job["student_id"],
            lang=job["lang"],
            passage_id=job["passage_id"],
            raw_audio_bytes=bytes.fromhex(job["audio_hex"]),
            hint_transcript=job.get("hint_transcript"),
        )
        await client.setex(
            f"vaani:speech_result:{job['assessment_id']}",
            3600,
            json.dumps({"result": scored.model_dump(by_alias=True), "meta": meta}),
        )
        logger.info("Completed speech job %s in %sms (RAM wiped=%s)", job["assessment_id"], meta["latency_ms"], meta["audio_zeroed_in_ram"])


if __name__ == "__main__":
    asyncio.run(run_worker_loop())
