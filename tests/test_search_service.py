import json
import unittest

from unittest.mock import patch

from services import search_service
from providers.arxiv_provider import ArxivProviderError


class TestSearchService(unittest.TestCase):

    @patch("services.search_service.client.publish")
    @patch("services.search_service.search_papers")
    def test_successful_retrieval(
        self,
        mock_search,
        mock_publish
    ):

        papers = [
            {
                "id": "arxiv:2108.08395",
                "source": "arxiv",
                "title": "Distributed Systems",
                "abstract": "Example abstract."
            }
        ]

        mock_search.return_value = papers
        mock_publish.return_value = 1

        search_service.process_request(
            "request-001",
            "distributed systems"
        )

        mock_search.assert_called_once_with(
            "distributed systems"
        )

        mock_publish.assert_called_once()

        channel, message = mock_publish.call_args.args

        self.assertEqual(channel, "papers:retrieved")

        result = json.loads(message)

        self.assertEqual(
            result["request_id"],
            "request-001"
        )

        self.assertEqual(
            result["query"],
            "distributed systems"
        )

        self.assertEqual(result["papers"], papers)

    @patch("services.search_service.client.publish")
    @patch("services.search_service.search_papers")
    def test_empty_retrieval(
        self,
        mock_search,
        mock_publish
    ):

        mock_search.return_value = []
        mock_publish.return_value = 1

        search_service.process_request(
            "request-002",
            "unknown research topic"
        )

        mock_publish.assert_called_once()

        channel, message = mock_publish.call_args.args

        self.assertEqual(channel, "papers:retrieved")

        result = json.loads(message)

        self.assertEqual(result["papers"], [])
        self.assertNotIn("error", result)

    @patch("services.search_service.client.publish")
    @patch("services.search_service.search_papers")
    def test_failed_retrieval(
        self,
        mock_search,
        mock_publish
    ):

        mock_search.side_effect = ArxivProviderError(
            "HTTP error 503"
        )

        mock_publish.return_value = 1

        search_service.process_request(
            "request-003",
            "distributed systems"
        )

        mock_publish.assert_called_once()

        channel, message = mock_publish.call_args.args

        self.assertEqual(channel, "papers:completed")

        result = json.loads(message)

        self.assertEqual(
            result["request_id"],
            "request-003"
        )

        self.assertEqual(result["status"], "failed")
        self.assertEqual(result["papers"], [])

        self.assertEqual(
            result["error"],
            "Academic paper retrieval failed."
        )


if __name__ == "__main__":
    unittest.main()