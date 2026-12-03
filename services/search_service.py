import os
import json

import redis

from providers.arxiv_provider import (
    search_papers,
    ArxivProviderError
)


client = redis.Redis(
    host=os.getenv("REDIS_HOST", "127.0.0.1"),
    port=int(os.getenv("REDIS_PORT", "6379")),
    password=os.getenv("REDIS_PASSWORD") or None,
    decode_responses=True
)


INPUT_CHANNEL = "papers:search_requests"
OUTPUT_CHANNEL = "papers:retrieved"
RESULT_CHANNEL = "papers:completed"


def process_request(request_id, query):
    """Retrieve papers and publish a result or failure."""

    print(f"[SEARCH] Received query: {query}", flush=True)
    print(f"[SEARCH] Request ID: {request_id}", flush=True)

    try:

        papers = search_papers(query)

    except (ArxivProviderError, ValueError) as e:

        print(
            f"[SEARCH] Retrieval failed for {request_id}: {e}",
            flush=True
        )

        result = {
            "request_id": request_id,
            "query": query,
            "status": "failed",
            "papers": [],
            "error": "Academic paper retrieval failed."
        }

        subscribers = client.publish(
            RESULT_CHANNEL,
            json.dumps(result)
        )

        print(
            f"[SEARCH] Published failure to {RESULT_CHANNEL}",
            flush=True
        )

    else:

        result = {
            "request_id": request_id,
            "query": query,
            "papers": papers
        }

        subscribers = client.publish(
            OUTPUT_CHANNEL,
            json.dumps(result)
        )

        print(
            f"[SEARCH] Published {len(papers)} papers "
            f"to {OUTPUT_CHANNEL}",
            flush=True
        )

    print(f"[SEARCH] Subscribers: {subscribers}", flush=True)

    if subscribers == 0:
        print(
            "[SEARCH] Warning: No active subscribers",
            flush=True
        )


def main():

    try:

        client.ping()

        with client.pubsub() as pubsub:

            pubsub.subscribe(INPUT_CHANNEL)

            for message in pubsub.listen():

                if message["type"] == "subscribe":

                    print(
                        f"[SEARCH] Subscribed to {INPUT_CHANNEL}",
                        flush=True
                    )

                    continue

                if message["type"] != "message":
                    continue

                try:

                    data = json.loads(message["data"])

                    request_id = data["request_id"]
                    query = data["query"]

                    if not isinstance(request_id, str):
                        raise ValueError("Invalid request ID")

                    if not request_id.strip():
                        raise ValueError("Empty request ID")

                    if not isinstance(query, str):
                        raise ValueError("Invalid query")

                    process_request(request_id, query)

                except (KeyError, ValueError, TypeError) as e:

                    print(
                        f"[SEARCH] Invalid message: {e}",
                        flush=True
                    )

    except redis.exceptions.RedisError as e:

        print(f"[SEARCH] Redis error: {e}", flush=True)

    except KeyboardInterrupt:

        print("\n[SEARCH] Service stopped.")

    finally:

        client.close()


if __name__ == "__main__":
    main()