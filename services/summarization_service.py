
import json
import redis

client = redis.Redis(
    host="localhost",
    port=6379,
    decode_responses=True
)

INPUT_STREAM = "papers:ranked"
OUTPUT_STREAM = "papers:completed"

GROUP = "summarization-workers"
CONSUMER = "summarization-worker-1"


def summarize_paper(paper):
    """Generate a simple summary from the abstract."""
    abstract = paper.get("abstract", "")

    if not abstract:
        return "No abstract available."

    words = abstract.split()

    if len(words) <= 30:
        return abstract

    return " ".join(words[:30]) + "..."


def summarize_papers(papers):
    """Add summaries without changing ranking or scores."""
    for paper in papers:
        paper["summary"] = summarize_paper(paper)

    return papers


def main():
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

    print("[SUMMARY] Service started. Waiting for ranked papers...")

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

                    print(f"[SUMMARY] Processing query: {query}")

                    completed_papers = summarize_papers(papers)

                    client.xadd(OUTPUT_STREAM, {
                        "request_id": request_id,
                        "query": query,
                        "papers": json.dumps(completed_papers)
                    })

                    client.xack(
                        INPUT_STREAM,
                        GROUP,
                        message_id
                    )

                    print(
                        f"[SUMMARY] Published "
                        f"{len(completed_papers)} summarized papers."
                    )

                except Exception as e:
                    print(f"[SUMMARY] Error: {e}")


if __name__ == "__main__":
    main()
