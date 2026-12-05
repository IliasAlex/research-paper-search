import os
import json

import redis

client = redis.Redis(
    host=os.getenv("REDIS_HOST", "127.0.0.1"),
    port=int(os.getenv("REDIS_PORT", "6379")),
    password=os.getenv("REDIS_PASSWORD") or None,
    decode_responses=True
)

INPUT_CHANNEL = "papers:ranked"
OUTPUT_CHANNEL = "papers:completed"


def summarize_paper(paper):
    """Return the original abstract without truncation."""

    abstract = paper.get("abstract", "")

    if not isinstance(abstract, str) or not abstract.strip():
        return "No abstract available."

    return abstract


def summarize_papers(papers):
    """Add summaries without changing ranking or scores."""

    for paper in papers:
        paper["summary"] = summarize_paper(paper)

    return papers


def main():

    client.ping()

    try:
        with client.pubsub() as pubsub:

            pubsub.subscribe(INPUT_CHANNEL)

            for message in pubsub.listen():

                if message["type"] == "subscribe":
                    print(
                        f"[SUMMARY] Subscribed to {INPUT_CHANNEL}",
                        flush=True
                    )
                    continue

                if message["type"] != "message":
                    continue

                try:
                    data = json.loads(message["data"])

                    request_id = data["request_id"]
                    query = data["query"]
                    papers = data["papers"]

                    print(f"[SUMMARY] Processing query: {query}")
                    print(f"[SUMMARY] Request ID: {request_id}")

                    completed_papers = summarize_papers(papers)

                    result = {
                        "request_id": request_id,
                        "query": query,
                        "papers": completed_papers
                    }

                    subscribers = client.publish(
                        OUTPUT_CHANNEL,
                        json.dumps(result)
                    )

                    print(
                        f"[SUMMARY] Published {len(completed_papers)} "
                        f"summarized papers to {OUTPUT_CHANNEL}"
                    )

                    print(f"[SUMMARY] Subscribers: {subscribers}")

                    if subscribers == 0:
                        print("[SUMMARY] Warning: No active subscribers")

                except (KeyError, ValueError, TypeError) as e:
                    print(f"[SUMMARY] Invalid message: {e}")

    except KeyboardInterrupt:
        print("\n[SUMMARY] Service stopped.")

    finally:
        client.close()


if __name__ == "__main__":
    main()
