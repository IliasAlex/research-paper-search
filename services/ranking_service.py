import json
import re
import redis

client = redis.Redis(
    host="localhost",
    port=6379,
    decode_responses=True
)

INPUT_STREAM = "papers:retrieved"
OUTPUT_STREAM = "papers:ranked"

GROUP = "ranking-workers"
CONSUMER = "ranking-worker-1"


def calculate_score(query, paper):
    # Convert text into lowercase words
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

    # Give title matches more importance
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


# Create consumer group
try:
    client.xgroup_create(
        INPUT_STREAM,
        GROUP,
        id="0",
        mkstream=True
    )
except redis.exceptions.ResponseError as e:
    if "BUSYGROUP" not in str(e):
        raise

print("[RANKING] Service started. Waiting for papers...")

while True:
    events = client.xreadgroup(
        GROUP,
        CONSUMER,
        {INPUT_STREAM: ">"},
        count=1,
        block=5000
    )

    for stream, messages in events:
        for message_id, data in messages:
            try:
                request_id = data["request_id"]
                query = data["query"]
                papers = json.loads(data["papers"])

                print(f"[RANKING] Processing: {query}")

                ranked_papers = rank_papers(query, papers)

                # Publish ranked results
                client.xadd(OUTPUT_STREAM, {
                    "request_id": request_id,
                    "query": query,
                    "papers": json.dumps(ranked_papers)
                })

                # Acknowledge after successful publishing
                client.xack(INPUT_STREAM, GROUP, message_id)

                print("[RANKING] Ranked papers published.")

            except Exception as e:
                print(f"[RANKING] Error: {e}")