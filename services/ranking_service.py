import os
import json
import re

import redis

client = redis.Redis(
    host=os.getenv("REDIS_HOST", "127.0.0.1"),
    port=int(os.getenv("REDIS_PORT", "6379")),
    password=os.getenv("REDIS_PASSWORD") or None,
    decode_responses=True
)

INPUT_CHANNEL = "papers:retrieved"
OUTPUT_CHANNEL = "papers:ranked"


def calculate_score(query, paper):
    query_words = set(
        re.findall(r"\w+", query.lower())
    )

    title_words = set(
        re.findall(r"\w+", paper["title"].lower())
    )

    abstract_words = set(
        re.findall(r"\w+", paper["abstract"].lower())
    )

    if not query_words:
        return 0.0

    title_matches = len(query_words & title_words)
    abstract_matches = len(query_words & abstract_words)

    score = (
        2 * title_matches + abstract_matches
    ) / (3 * len(query_words))

    return round(score, 4)


def rank_papers(query, papers):
    for paper in papers:
        paper["relevance_score"] = calculate_score(
            query, paper
        )

    return sorted(
        papers,
        key=lambda p: p["relevance_score"],
        reverse=True
    )


def main():

    client.ping()

    try:
        with client.pubsub() as pubsub:

            pubsub.subscribe(INPUT_CHANNEL)

            for message in pubsub.listen():

                if message["type"] == "subscribe":
                    print(
                        f"[RANKING] Subscribed to {INPUT_CHANNEL}",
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

                    print(f"[RANKING] Processing query: {query}")
                    print(f"[RANKING] Request ID: {request_id}")

                    ranked_papers = rank_papers(query, papers)

                    result = {
                        "request_id": request_id,
                        "query": query,
                        "papers": ranked_papers
                    }

                    subscribers = client.publish(
                        OUTPUT_CHANNEL,
                        json.dumps(result)
                    )

                    print(
                        f"[RANKING] Published {len(ranked_papers)} "
                        f"ranked papers to {OUTPUT_CHANNEL}"
                    )

                    print(f"[RANKING] Subscribers: {subscribers}")

                    if subscribers == 0:
                        print("[RANKING] Warning: No active subscribers")

                except (KeyError, ValueError, TypeError) as e:
                    print(f"[RANKING] Invalid message: {e}")

    except KeyboardInterrupt:
        print("\n[RANKING] Service stopped.")

    finally:
        client.close()


if __name__ == "__main__":
    main()
