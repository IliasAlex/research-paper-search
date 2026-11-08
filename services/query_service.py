import json
import sys
import uuid

import redis

client = redis.Redis(
    host="localhost",
    port=6379,
    decode_responses=True
)

REQUEST_STREAM = "papers:search_requests"
RESULT_STREAM = "papers:search_results"


def main():
    query = " ".join(sys.argv[1:]) or "cell segmentation"
    request_id = str(uuid.uuid4())

    # Record the latest result before submitting our request.
    existing = client.xrevrange(RESULT_STREAM, count=1)
    last_id = existing[0][0] if existing else "0-0"

    # Publish request
    client.xadd(REQUEST_STREAM, {
        "request_id": request_id,
        "query": query
    })

    print(f"[QUERY] Published request: {query}")
    print(f"[QUERY] Request ID: {request_id}")
    print("[QUERY] Waiting for Search Service...")

    # Wait for a matching response
    while True:
        events = client.xread(
            {RESULT_STREAM: last_id},
            count=10,
            block=30000
        )

        if not events:
            print("[QUERY] Timed out waiting for results.")
            return

        for stream, messages in events:
            for message_id, data in messages:
                last_id = message_id

                if data["request_id"] == request_id:
                    papers = json.loads(data["papers"])

                    print("\n[QUERY] Received papers:")
                    print(json.dumps(papers, indent=2))
                    return


if __name__ == "__main__":
    main()
