import unittest
import urllib.error
import urllib.parse

from unittest.mock import patch, MagicMock

from providers import arxiv_provider as provider


SAMPLE_XML = """
<feed xmlns="http://www.w3.org/2005/Atom"
      xmlns:arxiv="http://arxiv.org/schemas/atom">

    <entry>
        <id>http://arxiv.org/abs/2108.08395v1</id>

        <title>
            What Distributed Systems Say:
            A Study of Seven Spark Application Logs
        </title>

        <summary>
            This paper studies distributed systems
            and application execution logs.
        </summary>

        <published>2021-08-18T21:20:04Z</published>
        <updated>2021-08-19T10:00:00Z</updated>

        <author>
            <name>Sina Gholamian</name>
        </author>

        <author>
            <name>Paul A. S. Ward</name>
        </author>

        <category term="cs.DC"/>
        <category term="cs.SE"/>

        <link
            href="http://arxiv.org/abs/2108.08395v1"
            rel="alternate"
            type="text/html"
        />

        <link
            href="http://arxiv.org/pdf/2108.08395v1"
            rel="related"
            type="application/pdf"
            title="pdf"
        />

    </entry>
</feed>
"""


class TestArxivProvider(unittest.TestCase):

    def setUp(self):
        provider._next_request_time = 0.0

    def test_normalize_text(self):

        result = provider.normalize_text(
            "  Distributed   \n Systems  "
        )

        self.assertEqual(result, "Distributed Systems")

    def test_modern_arxiv_id(self):

        result = provider.extract_arxiv_id(
            "https://arxiv.org/abs/2108.08395v3"
        )

        self.assertEqual(result, "2108.08395")

    def test_legacy_arxiv_id(self):

        result = provider.extract_arxiv_id(
            "https://arxiv.org/abs/hep-th/9901001v2"
        )

        self.assertEqual(result, "hep-th/9901001")

    def test_invalid_arxiv_id(self):

        result = provider.extract_arxiv_id(
            "https://example.com/abs/2108.08395"
        )

        self.assertIsNone(result)

    def test_date_extraction(self):

        result = provider.extract_date(
            "2021-08-18T21:20:04Z"
        )

        self.assertEqual(result, "2021-08-18")

    def test_invalid_date(self):

        self.assertIsNone(
            provider.extract_date("invalid-date")
        )

    def test_query_construction(self):

        result = provider.build_query(
            "  distributed   systems "
        )

        self.assertEqual(
            result,
            'all:"distributed systems"'
        )

    def test_empty_query(self):

        with self.assertRaises(ValueError):
            provider.build_query("   ")

    def test_parse_valid_response(self):

        papers = provider.parse_response(SAMPLE_XML)

        self.assertEqual(len(papers), 1)

        paper = papers[0]

        self.assertEqual(paper["id"], "arxiv:2108.08395")
        self.assertEqual(paper["source"], "arxiv")

        self.assertEqual(
            paper["title"],
            "What Distributed Systems Say: "
            "A Study of Seven Spark Application Logs"
        )

        self.assertEqual(
            paper["authors"],
            ["Sina Gholamian", "Paul A. S. Ward"]
        )

        self.assertEqual(paper["published"], "2021-08-18")
        self.assertEqual(paper["updated"], "2021-08-19")
        self.assertEqual(paper["year"], 2021)

        self.assertEqual(
            paper["url"],
            "https://arxiv.org/abs/2108.08395v1"
        )

        self.assertEqual(
            paper["pdf_url"],
            "https://arxiv.org/pdf/2108.08395v1"
        )

        self.assertEqual(
            paper["categories"],
            ["cs.DC", "cs.SE"]
        )

        self.assertIsNone(paper["doi"])

    def test_missing_optional_metadata(self):

        xml = """
        <feed xmlns="http://www.w3.org/2005/Atom">
            <entry>
                <id>https://arxiv.org/abs/2108.08395v1</id>
                <title>Example Paper</title>
            </entry>
        </feed>
        """

        paper = provider.parse_response(xml)[0]

        self.assertEqual(paper["abstract"], "")
        self.assertEqual(paper["authors"], [])
        self.assertEqual(paper["categories"], [])

        self.assertIsNone(paper["published"])
        self.assertIsNone(paper["updated"])
        self.assertIsNone(paper["year"])
        self.assertIsNone(paper["doi"])
        self.assertIsNone(paper["pdf_url"])

    def test_empty_results(self):

        xml = """
        <feed xmlns="http://www.w3.org/2005/Atom">
        </feed>
        """

        self.assertEqual(
            provider.parse_response(xml),
            []
        )

    def test_invalid_xml(self):

        with self.assertRaises(provider.ArxivProviderError):
            provider.parse_response("<invalid")

    def test_unexpected_response_format(self):

        with self.assertRaises(provider.ArxivProviderError):
            provider.parse_response("<html></html>")

    def test_api_error_response(self):

        xml = """
        <feed xmlns="http://www.w3.org/2005/Atom">
            <entry>
                <id>
                    https://arxiv.org/api/errors#incorrect_id_format
                </id>
                <title>Error</title>
                <summary>Incorrect identifier format.</summary>
            </entry>
        </feed>
        """

        with self.assertRaises(provider.ArxivProviderError):
            provider.parse_response(xml)

    @patch("providers.arxiv_provider.fetch_response")
    def test_search_papers(self, mock_fetch):

        mock_fetch.return_value = SAMPLE_XML.encode()

        papers = provider.search_papers(
            "distributed systems",
            max_results=5
        )

        self.assertEqual(len(papers), 1)

        requested_url = mock_fetch.call_args.args[0]

        params = urllib.parse.parse_qs(
            urllib.parse.urlsplit(requested_url).query
        )

        self.assertEqual(
            params["search_query"],
            ['all:"distributed systems"']
        )

        self.assertEqual(params["max_results"], ["5"])
        self.assertEqual(params["sortBy"], ["relevance"])
        self.assertEqual(params["sortOrder"], ["descending"])

        mock_fetch.assert_called_once()

    def test_invalid_max_results(self):

        for value in [0, -1, 21, "five", True]:

            with self.subTest(value=value):

                with self.assertRaises(ValueError):

                    provider.search_papers(
                        "distributed systems",
                        max_results=value
                    )

    @patch("providers.arxiv_provider.urllib.request.urlopen")
    def test_connection_error(self, mock_urlopen):

        mock_urlopen.side_effect = urllib.error.URLError(
            "Connection unavailable"
        )

        with self.assertRaises(provider.ArxivProviderError):

            provider.fetch_response(provider.ARXIV_API_URL)

    @patch("providers.arxiv_provider.urllib.request.urlopen")
    def test_http_error(self, mock_urlopen):

        mock_urlopen.side_effect = urllib.error.HTTPError(
            url=provider.ARXIV_API_URL,
            code=429,
            msg="Too Many Requests",
            hdrs=None,
            fp=None
        )

        with self.assertRaisesRegex(
            provider.ArxivProviderError,
            "429"
        ):

            provider.fetch_response(provider.ARXIV_API_URL)

    @patch("providers.arxiv_provider.urllib.request.urlopen")
    def test_timeout(self, mock_urlopen):

        mock_urlopen.side_effect = TimeoutError(
            "Request timed out"
        )

        with self.assertRaises(provider.ArxivProviderError):

            provider.fetch_response(provider.ARXIV_API_URL)

    @patch("providers.arxiv_provider.time.sleep")
    @patch("providers.arxiv_provider.time.monotonic")
    @patch("providers.arxiv_provider.urllib.request.urlopen")
    def test_rate_limiting(
        self,
        mock_urlopen,
        mock_monotonic,
        mock_sleep
    ):

        response = MagicMock()

        response.__enter__.return_value.read.return_value = (
            SAMPLE_XML.encode()
        )

        mock_urlopen.return_value = response

        mock_monotonic.side_effect = [
            100.0,
            101.0,
            102.0,
            105.0
        ]

        provider.fetch_response(provider.ARXIV_API_URL)
        provider.fetch_response(provider.ARXIV_API_URL)

        mock_sleep.assert_called_once_with(2.0)

        self.assertEqual(mock_urlopen.call_count, 2)


if __name__ == "__main__":
    unittest.main()