import json
import unittest

from unittest.mock import patch

from providers.arxiv_provider import search_papers
from services import search_service


def create_entry(identifier, title, doi=None):

    doi_xml = (
        f"<arxiv:doi>{doi}</arxiv:doi>"
        if doi else ""
    )

    return f"""
    <entry>
        <id>https://arxiv.org/abs/{identifier}</id>

        <title>  {title}  </title>

        <summary>
            Example research paper abstract.
        </summary>

        <published>2024-01-01T10:00:00Z</published>
        <updated>2024-02-01T10:00:00Z</updated>

        <author>
            <name>Author One</name>
        </author>

        <author>
            <name>  Author One  </name>
        </author>

        <category term="cs.DC"/>
        <category term="cs.DC"/>

        {doi_xml}

        <link
            href="https://arxiv.org/pdf/{identifier}"
            rel="related"
            type="application/pdf"
            title="pdf"
        />
    </entry>
    """


DUPLICATE_XML = (
    """
    <feed xmlns="http://www.w3.org/2005/Atom"
          xmlns:arxiv="http://arxiv.org/schemas/atom">
    """
    + create_entry(
        "2401.12345v1",
        "Paper A Old Version"
    )
    + create_entry(
        "2402.12345v1",
        "Paper B",
        "10.1109/ABC"
    )
    + create_entry(
        "2401.12345v3",
        "Paper A New Version"
    )
    + create_entry(
        "2403.12345v1",
        "Paper C",
        "https://doi.org/10.1109/abc"
    )
    + create_entry(
        "2404.12345v1",
        "Paper D"
    )
    + create_entry(
        "2404.12345v1",
        "Paper D"
    )
    + "</feed>"
)


class TestProviderIntegration(unittest.TestCase):

    @patch(
        "providers.arxiv_provider.fetch_response"
    )
    def test_normalization_and_deduplication(
        self,
        mock_fetch
    ):

        mock_fetch.return_value = (
            DUPLICATE_XML.encode()
        )

        papers = search_papers(
            "distributed systems"
        )

        # Six entries must become three papers.
        self.assertEqual(len(papers), 3)

        # Preserve original retrieval order.
        self.assertEqual(
            [paper["id"] for paper in papers],
            [
                "arxiv:2401.12345",
                "arxiv:2402.12345",
                "arxiv:2404.12345"
            ]
        )

        # Retain the latest version.
        self.assertEqual(
            papers[0]["title"],
            "Paper A New Version"
        )

        self.assertEqual(
            papers[0]["url"],
            "https://arxiv.org/abs/2401.12345v3"
        )

        # Normalize DOI.
        self.assertEqual(
            papers[1]["doi"],
            "10.1109/abc"
        )

        for paper in papers:

            self.assertEqual(
                paper["authors"],
                ["Author One"]
            )

            self.assertEqual(
                paper["categories"],
                ["cs.DC"]
            )

        mock_fetch.assert_called_once()

    @patch(
        "services.search_service.client.publish"
    )
    @patch(
        "providers.arxiv_provider.fetch_response"
    )
    def test_publish_unique_papers(
        self,
        mock_fetch,
        mock_publish
    ):

        mock_fetch.return_value = (
            DUPLICATE_XML.encode()
        )

        mock_publish.return_value = 1

        search_service.process_request(
            "integration-test-001",
            "distributed systems"
        )

        mock_publish.assert_called_once()

        channel, message = (
            mock_publish.call_args.args
        )

        self.assertEqual(
            channel,
            "papers:retrieved"
        )

        result = json.loads(message)

        self.assertEqual(
            result["request_id"],
            "integration-test-001"
        )

        self.assertEqual(
            result["query"],
            "distributed systems"
        )

        papers = result["papers"]

        self.assertEqual(len(papers), 3)

        ids = [paper["id"] for paper in papers]

        dois = [
            paper["doi"]
            for paper in papers
            if paper["doi"] is not None
        ]

        self.assertEqual(
            len(ids),
            len(set(ids))
        )

        self.assertEqual(
            len(dois),
            len(set(dois))
        )


if __name__ == "__main__":
    unittest.main()