
import asyncio
import json
import logging
import uuid

from contextlib import asynccontextmanager, suppress

import redis.asyncio as redis
from redis.exceptions import RedisError, ResponseError

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field


client = redis.Redis(
    host="localhost",
    port=6379,
    decode_responses=True
)

REQUEST_STREAM = "papers:search_requests"
RESULT_STREAM = "papers:completed"

GROUP = "query-api-workers"
CONSUMER = "query-api-1"

logger = logging.getLogger("uvicorn.error")


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)


def job_key(request_id):
    return f"papers:job:{request_id}"


async def consume_results():
    """Receive completed results from the Redis pipeline."""

    while True:
        try:
            events = await client.xreadgroup(
                GROUP,
                CONSUMER,
                {RESULT_STREAM: ">"},
                count=10,
                block=1000
            )

            for stream, messages in events:
                for message_id, data in messages:

                    try:
                        request_id = data["request_id"]
                        key = job_key(request_id)

                        existing = await client.get(key)

                        # Ignore results from CLI requests or old tests.
                        if existing is None:
                            await client.xack(
                                RESULT_STREAM, GROUP, message_id
                            )
                            continue

                        papers = json.loads(data["papers"])

                        if not isinstance(papers, list):
                            raise ValueError("Invalid paper list")

                        result = {
                            "request_id": request_id,
                            "query": json.loads(existing)["query"],
                            "status": "completed",
                            "papers": papers
                        }

                        # Store results and acknowledge the message.
                        async with client.pipeline() as pipe:
                            pipe.set(key, json.dumps(result))
                            pipe.xack(
                                RESULT_STREAM, GROUP, message_id
                            )
                            await pipe.execute()

                        logger.info(
                            "[API] Completed request %s",
                            request_id
                        )

                    except (KeyError, ValueError, TypeError):
                        logger.exception("[API] Invalid result message")

        except RedisError:
            logger.exception("[API] Redis communication error")
            await asyncio.sleep(2)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Start and stop the background Redis consumer."""

    await client.ping()

    try:
        await client.xgroup_create(
            RESULT_STREAM,
            GROUP,
            id="$",
            mkstream=True
        )
    except ResponseError as e:
        if "BUSYGROUP" not in str(e):
            raise

    task = asyncio.create_task(consume_results())

    logger.info("[API] Redis consumer started")

    try:
        yield
    finally:
        task.cancel()

        with suppress(asyncio.CancelledError):
            await task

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

    # Store the job and publish the request together.
    async with client.pipeline() as pipe:
        pipe.set(
            job_key(request_id),
            json.dumps(job)
        )

        pipe.xadd(REQUEST_STREAM, {
            "request_id": request_id,
            "query": query
        })

        await pipe.execute()

    logger.info("[API] Submitted request %s", request_id)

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
