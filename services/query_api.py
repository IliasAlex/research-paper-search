import os
import asyncio
import json
import logging
import uuid

from contextlib import asynccontextmanager, suppress

import redis.asyncio as redis
from redis.exceptions import RedisError
from pymongo.errors import PyMongoError

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from database.mongodb import (
    connect_db,
    close_db,
    ping_db,
    create_job,
    complete_job,
    get_job,
    fail_job
)


client = redis.Redis(
    host=os.getenv("REDIS_HOST", "127.0.0.1"),
    port=int(os.getenv("REDIS_PORT", "6379")),
    password=os.getenv("REDIS_PASSWORD") or None,
    decode_responses=True
)

REQUEST_CHANNEL = "papers:search_requests"
RESULT_CHANNEL = "papers:completed"

logger = logging.getLogger("uvicorn.error")


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)


async def consume_results(pubsub):
    """Receive final results and store them in MongoDB."""

    while True:

        try:

            message = await pubsub.get_message(
                ignore_subscribe_messages=True,
                timeout=1.0
            )

            if not message:
                continue

            if message["type"] != "message":
                continue

            try:

                data = json.loads(message["data"])

                request_id = data["request_id"]
                papers = data["papers"]

                status = data.get("status", "completed")

                if not isinstance(request_id, str):
                    raise ValueError("Invalid request ID")

                if not isinstance(papers, list):
                    raise ValueError("Invalid paper list")

                if status == "failed":

                    error = data["error"]

                    if not isinstance(error, str) or not error.strip():
                        raise ValueError("Invalid error message")

                    if papers:
                        raise ValueError(
                            "Failed result cannot contain papers"
                        )

                    updated = await fail_job(
                        request_id,
                        error
                    )

                elif status == "completed":

                    updated = await complete_job(
                        request_id,
                        papers
                    )

                else:

                    raise ValueError(
                        f"Invalid result status: {status}"
                    )

                # CLI requests are not stored in MongoDB.
                # Already finalized jobs are also ignored.
                if not updated:
                    continue

                logger.info(
                    "[API] Finalized request %s with status %s",
                    request_id,
                    status
                )

            except (KeyError, ValueError, TypeError):

                logger.exception(
                    "[API] Invalid result message"
                )

            except PyMongoError:

                logger.exception(
                    "[API] Failed to persist final result"
                )

        except RedisError:

            logger.exception(
                "[API] Redis communication error"
            )

            await asyncio.sleep(2)


async def confirm_subscription(pubsub):
    """Wait until Redis confirms the subscription."""

    while True:
        message = await pubsub.get_message(timeout=1.0)

        if (
            message
            and message["type"] == "subscribe"
            and message["channel"] == RESULT_CHANNEL
        ):
            return


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize Redis and MongoDB connections."""

    try:
        # Initialize MongoDB.
        await connect_db()

        logger.info("[API] MongoDB connected")

        # Initialize Redis.
        await client.ping()

        logger.info("[API] Redis connected")

        async with client.pubsub() as pubsub:

            await pubsub.subscribe(RESULT_CHANNEL)

            await asyncio.wait_for(
                confirm_subscription(pubsub),
                timeout=5
            )

            logger.info(
                "[API] Subscribed to %s",
                RESULT_CHANNEL
            )

            task = asyncio.create_task(
                consume_results(pubsub)
            )

            try:
                yield

            finally:
                task.cancel()

                with suppress(asyncio.CancelledError):
                    await task

    finally:
        try:
            await close_db()
        finally:
            await client.aclose()


app = FastAPI(
    title="Research Paper Search API",
    version="0.2.0",
    lifespan=lifespan
)


@app.exception_handler(RedisError)
async def redis_error_handler(
    request: Request,
    exc: RedisError
):
    return JSONResponse(
        status_code=503,
        content={"detail": "Redis is unavailable"}
    )


@app.exception_handler(PyMongoError)
async def mongodb_error_handler(
    request: Request,
    exc: PyMongoError
):
    return JSONResponse(
        status_code=503,
        content={"detail": "MongoDB is unavailable"}
    )


@app.get("/health")
async def health():

    await client.ping()

    if not await ping_db():
        raise HTTPException(
            status_code=503,
            detail="MongoDB is unavailable"
        )

    return {
        "status": "healthy",
        "redis": "connected",
        "mongodb": "connected"
    }


@app.post("/search", status_code=202)
async def submit_search(request: SearchRequest):

    query = request.query.strip()

    if not query:
        raise HTTPException(
            status_code=400,
            detail="Query cannot be empty"
        )

    request_id = str(uuid.uuid4())

    # Persist the pending job before publishing.
    await create_job(request_id, query)

    message = {
        "request_id": request_id,
        "query": query
    }

    try:
        subscribers = await client.publish(
            REQUEST_CHANNEL,
            json.dumps(message)
        )

    except RedisError:
        # Publication may or may not have succeeded.
        # Keep the job pending rather than incorrectly
        # marking it as failed.

        logger.exception(
            "[API] Uncertain publication for request %s",
            request_id
        )

        raise HTTPException(
            status_code=503,
            detail="Redis publication failed",
            headers={"X-Request-ID": request_id}
        )

    if subscribers == 0:

        await fail_job(
            request_id,
            "Search Service is unavailable"
        )

        raise HTTPException(
            status_code=503,
            detail="Search Service is unavailable",
            headers={"X-Request-ID": request_id}
        )

    logger.info(
        "[API] Submitted request %s",
        request_id
    )

    return {
        "request_id": request_id,
        "status": "pending"
    }


@app.get("/search/{request_id}")
async def get_results(request_id: str):

    job = await get_job(request_id)

    if job is None:
        raise HTTPException(
            status_code=404,
            detail="Request not found"
        )

    return job
