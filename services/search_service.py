import json

import redis

client = redis.Redis(
    host="localhost",
    port=6379,
    decode_responses=True
)

REQUEST_STREAM = "papers:search_requests"
RESULT_STREAM = "papers:retrieved"
GROUP = "search-workers"
CONSUMER = "search-worker-1"

# Create consumer group if it does not exist.
try:
    client.xgroup_create(
        REQUEST_STREAM,
        GROUP,
        id="0",
        mkstream=True
    )
except redis.exceptions.ResponseError as e:
    if "BUSYGROUP" not in str(e):
        raise

print("[SEARCH] Service started. Waiting for requests...")

while True:
    events = client.xreadgroup(
        GROUP,
        CONSUMER,
        {REQUEST_STREAM: ">"},
        count=1,
        block=5000
    )

    for stream, messages in events:
        for message_id, data in messages:
            request_id = data["request_id"]
            query = data["query"]

            print(f"[SEARCH] Received query: {query}")

            # Dummy research papers
            papers = [
                {
                    "id": "paper-001",
                    "title": "Cell segmentation in Microscopy Images",
                    "abstract": "A comprehensive study on cell segmentation techniques."
                },
                {
                    "id": "paper-002",
                    "title": "Audio Enhancement using Deep Learning",
                    "abstract": "Exploring deep learning methods for audio signal enhancement."
                },
                {
                    "id": "paper-003",
                    "title": "Energy-aware Image Processing",
                    "abstract": "Techniques for reducing energy consumption in image processing tasks."
                }
            ]

            # Publish results
            client.xadd(RESULT_STREAM, {
                "request_id": request_id,
                "query": query,
                "papers": json.dumps(papers)
            })

            # Acknowledge successful processing
            client.xack(
                REQUEST_STREAM,
                GROUP,
                message_id
            )

            print("[SEARCH] Published 3 papers to Redis.")
