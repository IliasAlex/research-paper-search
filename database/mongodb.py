
import os

from pymongo import AsyncMongoClient
from pymongo.errors import PyMongoError


MONGO_URI = os.getenv(
    "MONGO_URI",
    "mongodb://127.0.0.1:27017"
)

DATABASE_NAME = "research_paper_search"
COLLECTION_NAME = "search_jobs"

_client = None


def get_collection():
    """Return the search jobs collection."""

    if _client is None:
        raise RuntimeError("MongoDB is not connected")

    return _client[DATABASE_NAME][COLLECTION_NAME]


async def connect_db():
    """Connect to MongoDB and initialize indexes."""

    global _client

    if _client is not None:
        return

    client = AsyncMongoClient(
        MONGO_URI,
        serverSelectionTimeoutMS=5000
    )

    try:
        await client.admin.command("ping")

        collection = client[DATABASE_NAME][COLLECTION_NAME]

        await collection.create_index(
            "request_id",
            unique=True
        )

    except PyMongoError:
        await client.close()
        raise

    _client = client

    print("[MONGODB] Connected successfully")


async def close_db():
    """Close the MongoDB connection."""

    global _client

    if _client is not None:
        await _client.close()
        _client = None

        print("[MONGODB] Connection closed")


async def ping_db():
    """Verify database connectivity."""

    if _client is None:
        return False

    result = await _client.admin.command("ping")

    return result["ok"] == 1


async def create_job(request_id, query):
    """Store a new pending search request."""

    collection = get_collection()

    document = {
        "request_id": request_id,
        "query": query,
        "status": "pending",
        "papers": []
    }

    await collection.insert_one(document)

    print(f"[MONGODB] Created job: {request_id}")


async def complete_job(request_id, papers):
    """Update a pending search request with completed results."""

    collection = get_collection()

    result = await collection.update_one(
        {
            "request_id": request_id,
            "status": "pending"
        },
        {
            "$set": {
                "status": "completed",
                "papers": papers
            }
        }
    )

    if result.matched_count == 0:
        return False

    print(f"[MONGODB] Completed job: {request_id}")

    return True


async def get_job(request_id):
    """Retrieve a search request and its results."""

    collection = get_collection()

    return await collection.find_one(
        {"request_id": request_id},
        {"_id": 0}
    )

async def fail_job(request_id, error):
    """Mark a pending search request as failed."""

    collection = get_collection()

    result = await collection.update_one(
        {
            "request_id": request_id,
            "status": "pending"
        },
        {
            "$set": {
                "status": "failed",
                "error": error
            }
        }
    )

    return result.matched_count > 0