import json
import unittest

from unittest.mock import patch

from services import summarization_service
from services.summarization_service import (
    summarize_paper,
    summarize_papers
)


class TestSummarizationService(unittest.TestCase):

    def test_preserve_full_abstract(self):

        abstract = "Example research sentence. " * 50

        self.assertEqual(
            summarize_paper({"abstract": abstract}),
            abstract
        )

    def test_missing_abstract(self):

        for paper in [
            {},
            {"abstract": ""},
            {"abstract": None},
            {"abstract": "   "}
        ]:
            with self.subTest(paper=paper):
                self.assertEqual(
                    summarize_paper(paper),
                    "No abstract available."
                )

    def test_preserve_metadata_and_ranking(self):

        papers = [
            {
                "id": "paper-001",
                "title": "Distributed Systems",
                "abstract": "First research abstract.",
                "relevance_score": 0.8
            },
            {
                "id": "paper-002",
                "title": "Computer Networks",
                "abstract": "Second research abstract.",
                "relevance_score": 0.4
            }
        ]

        expected = [
            dict(paper, summary=paper["abstract"])
            for paper in papers
        ]

        self.assertEqual(
            summarize_papers(papers),
            expected
        )

    def test_empty_results(self):

        self.assertEqual(
            summarize_papers([]),
            []
        )

    @patch("services.summarization_service.client")
    def test_redis_publication(self, mock_client):

        papers = [
            {
                "id": "paper-001",
                "abstract": "Complete research abstract.",
                "relevance_score": 0.8
            }
        ]

        message = {
            "request_id": "summary-test-001",
            "query": "distributed systems",
            "papers": papers
        }

        pubsub = (
            mock_client.pubsub.return_value
            .__enter__.return_value
        )

        pubsub.listen.return_value = [
            {
                "type": "message",
                "data": json.dumps(message)
            }
        ]

        mock_client.publish.return_value = 1

        summarization_service.main()

        mock_client.publish.assert_called_once()

        channel, payload = (
            mock_client.publish.call_args.args
        )

        result = json.loads(payload)

        self.assertEqual(channel, "papers:completed")
        self.assertEqual(
            result["request_id"],
            message["request_id"]
        )
        self.assertEqual(result["query"], message["query"])
        self.assertEqual(
            result["papers"],
            [
                dict(paper, summary=paper["abstract"])
                for paper in papers
            ]
        )


if __name__ == "__main__":
    unittest.main()
