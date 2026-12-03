import os
import json
import sys
import time
import uuid

import redis

client = redis.Redis(
    host=os.getenv("REDIS_HOST", "127.0.0.1"),
    port=int(os.getenv("REDIS_PORT", "6379")),
    password=os.getenv("REDIS_PASSWORD") or None,
    decode_responses=True
)

REQUEST_CHANNEL = "papers:search_requests"
RESULT_CHANNEL = "papers:completed"

TIMEOUT = int(os.getenv("QUERY_TIMEOUT", "120"))


def main():

    query = " ".join(sys.argv[1:]) or "distributed systems"
    request_id = str(uuid.uuid4())

    try:
        client.ping()

        with client.pubsub() as pubsub:

            # Subscribe before publishing the request.
            pubsub.subscribe(RESULT_CHANNEL)

            # Wait for subscription confirmation.
            deadline = time.monotonic() + 5

            while time.monotonic() < deadline:

                message = pubsub.get_message(timeout=1)

                if (
                    message
                    and message["type"] == "subscribe"
                    and message["channel"] == RESULT_CHANNEL
                ):
                    break

            else:
                print("[QUERY] Subscription failed.")
                return

            print(f"[QUERY] Subscribed to {RESULT_CHANNEL}")

            request = {
                "request_id": request_id,
                "query": query
            }

            subscribers = client.publish(
                REQUEST_CHANNEL,
                json.dumps(request)
            )

            print(f"[QUERY] Published request: {query}")
            print(f"[QUERY] Request ID: {request_id}")

            if subscribers == 0:
                print("[QUERY] No active Search Service.")
                return

            print("[QUERY] Waiting for completed results...")

            deadline = time.monotonic() + TIMEOUT

            while time.monotonic() < deadline:

                message = pubsub.get_message(timeout=1)

                if not message:
                    continue

                if message["type"] != "message":
                    continue

                try:
                    data = json.loads(message["data"])

                    # Ignore responses belonging to other requests.
                    if data["request_id"] != request_id:
                        continue

                    status = data.get("status", "completed")

                    if status == "failed":

                        print(
                            f"\n[QUERY] Search failed: {data['error']}"
                        )

                        return

                    if status != "completed":
                        raise ValueError("Invalid result status")

                    papers = data["papers"]

                    if not isinstance(papers, list):
                        raise ValueError("Invalid paper list")

                    print(f"\n[QUERY] Received {len(papers)} papers:")

                    print(json.dumps(
                        papers,
                        indent=4,
                        ensure_ascii=False
                    ))

                    return

                except (KeyError, ValueError, TypeError) as e:
                    print(f"[QUERY] Invalid message: {e}")

            print("[QUERY] Timed out waiting for results.")

    except redis.exceptions.RedisError as e:
        print(f"[QUERY] Redis error: {e}")

    except KeyboardInterrupt:
        print("\n[QUERY] Request cancelled.")

    finally:
        client.close()


if __name__ == "__main__":
    main()
