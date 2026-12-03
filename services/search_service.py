import os
import json

import redis

client = redis.Redis(
    host=os.getenv("REDIS_HOST", "127.0.0.1"),
    port=int(os.getenv("REDIS_PORT", "6379")),
    password=os.getenv("REDIS_PASSWORD") or None,
    decode_responses=True
)

INPUT_CHANNEL = "papers:search_requests"
OUTPUT_CHANNEL = "papers:retrieved"


def search_papers(query):
    """Return dummy research papers."""

    return [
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


def main():

    client.ping()

    try:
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

                    print(f"[SEARCH] Received query: {query}")
                    print(f"[SEARCH] Request ID: {request_id}")

                    papers = search_papers(query)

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
                        f"to {OUTPUT_CHANNEL}"
                    )

                    print(f"[SEARCH] Subscribers: {subscribers}")

                    if subscribers == 0:
                        print("[SEARCH] Warning: No active subscribers")

                except (KeyError, ValueError, TypeError) as e:
                    print(f"[SEARCH] Invalid message: {e}")

    except KeyboardInterrupt:
        print("\n[SEARCH] Service stopped.")

    finally:
        client.close()


if __name__ == "__main__":
    main()
