
import asyncio
import json
import logging
import uuid

from contextlib import asynccontextmanager, suppress

import redis.asyncio as redis
from redis.exceptions import RedisError

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field


client = redis.Redis(
    host="localhost",
    port=6379,
    decode_responses=True
)

REQUEST_CHANNEL = "papers:search_requests"
RESULT_CHANNEL = "papers:completed"

logger = logging.getLogger("uvicorn.error")


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)


def job_key(request_id):
    return f"papers:job:{request_id}"


async def consume_results(pubsub):
    """Receive completed results through Redis Pub/Sub."""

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
                key = job_key(request_id)

                existing = await client.get(key)

                # Ignore results belonging to CLI requests.
                if existing is None:
                    continue

                papers = data["papers"]

                if not isinstance(papers, list):
                    raise ValueError("Invalid paper list")

                job = json.loads(existing)

                result = {
                    "request_id": request_id,
                    "query": job["query"],
                    "status": "completed",
                    "papers": papers
                }

                await client.set(
                    key,
                    json.dumps(result)
                )

                logger.info(
                    "[API] Completed request %s",
                    request_id
                )

            except (KeyError, ValueError, TypeError):
                logger.exception("[API] Invalid result message")

        except RedisError:
            logger.exception("[API] Redis communication error")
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
    """Initialize and close the Pub/Sub subscriber."""

    try:
        await client.ping()

        async with client.pubsub() as pubsub:

            await pubsub.subscribe(RESULT_CHANNEL)

            # Confirm subscription before accepting HTTP requests.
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
        await client.aclose()


app = FastAPI(
    title="Research Paper Search API",
    version="0.1.0",
    lifespan=lifespan
)


@app.exception_handler(RedisError)
async def redis_error_handler(request: Request, exc: RedisError):

    return JSONResponse(
        status_code=503,
        content={"detail": "Redis is unavailable"}
    )


@app.get("/health")
async def health():

    await client.ping()

    return {
        "status": "healthy",
        "redis": "connected"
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

    job = {
        "request_id": request_id,
        "query": query,
        "status": "pending",
        "papers": []
    }

    message = {
        "request_id": request_id,
        "query": query
    }

    # Store the pending job before publishing the request.
    async with client.pipeline(transaction=True) as pipe:

        pipe.set(
            job_key(request_id),
            json.dumps(job)
        )

        pipe.publish(
            REQUEST_CHANNEL,
            json.dumps(message)
        )

        _, subscribers = await pipe.execute()

    if subscribers == 0:

        await client.delete(job_key(request_id))

        raise HTTPException(
            status_code=503,
            detail="Search Service is unavailable"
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

    result = await client.get(job_key(request_id))

    if result is None:
        raise HTTPException(
            status_code=404,
            detail="Request not found"
        )

    return json.loads(result)
