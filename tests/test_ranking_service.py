import json
import unittest

from unittest.mock import patch

from ranking.bm25 import rank_papers
from services import ranking_service


class TestRankingService(unittest.TestCase):

    def execute_service(self, messages):

        with patch(
            "services.ranking_service.client"
        ) as mock_client:

            pubsub = (
                mock_client.pubsub.return_value
                .__enter__.return_value
            )

            pubsub.listen.return_value = messages

            mock_client.publish.return_value = 1

            ranking_service.main()

            mock_client.ping.assert_called_once()

            pubsub.subscribe.assert_called_once_with(
                "papers:retrieved"
            )

            mock_client.close.assert_called_once()

            return mock_client.publish.call_args_list

    def create_message(self, data):

        return {
            "type": "message",
            "data": json.dumps(data)
        }

    def test_rank_and_publish(self):

        papers = [
            {
                "id": "arxiv:2401.12345",
                "source": "arxiv",
                "title": "Image Processing",
                "abstract": "Image enhancement.",
                "authors": ["Author A"],
                "year": 2024,
                "doi": None
            },
            {
                "id": "arxiv:2402.12345",
                "source": "arxiv",
                "title": "Distributed Systems",
                "abstract": "Distributed systems communication.",
                "authors": ["Author B"],
                "year": 2024,
                "doi": "10.1109/example"
            }
        ]

        query = "distributed systems"

        message = self.create_message({
            "request_id": "ranking-test-001",
            "query": query,
            "papers": papers
        })

        calls = self.execute_service([message])

        self.assertEqual(len(calls), 1)

        channel, payload = calls[0].args

        self.assertEqual(channel, "papers:ranked")

        result = json.loads(payload)

        self.assertEqual(
            result["request_id"],
            "ranking-test-001"
        )

        self.assertEqual(result["query"], query)

        self.assertEqual(
            result["papers"],
            rank_papers(query, papers)
        )

        self.assertEqual(
            result["papers"][0]["id"],
            "arxiv:2402.12345"
        )

        self.assertEqual(
            result["papers"][1]["relevance_score"],
            0.0
        )

    def test_empty_paper_list(self):

        message = self.create_message({
            "request_id": "ranking-test-002",
            "query": "unknown topic",
            "papers": []
        })

        calls = self.execute_service([message])

        self.assertEqual(len(calls), 1)

        channel, payload = calls[0].args

        self.assertEqual(channel, "papers:ranked")

        result = json.loads(payload)

        self.assertEqual(
            result["request_id"],
            "ranking-test-002"
        )

        self.assertEqual(result["papers"], [])

    def test_invalid_message_does_not_stop_service(self):

        invalid_message = {
            "type": "message",
            "data": "invalid JSON"
        }

        valid_message = self.create_message({
            "request_id": "ranking-test-003",
            "query": "distributed systems",
            "papers": []
        })

        calls = self.execute_service([
            invalid_message,
            valid_message
        ])

        self.assertEqual(len(calls), 1)

        channel, payload = calls[0].args

        self.assertEqual(channel, "papers:ranked")

        result = json.loads(payload)

        self.assertEqual(
            result["request_id"],
            "ranking-test-003"
        )


if __name__ == "__main__":
    unittest.main()
