import re
import time
import threading
import urllib.request
import urllib.parse
import urllib.error
import xml.etree.ElementTree as ET

from datetime import date

from providers.paper_normalization import (
    normalize_text,
    normalize_doi,
    normalize_string_list,
    deduplicate_papers
)


ARXIV_API_URL = "https://export.arxiv.org/api/query"

DEFAULT_MAX_RESULTS = 20
REQUEST_TIMEOUT = 30
MIN_REQUEST_INTERVAL = 3.0

NAMESPACES = {
    "atom": "http://www.w3.org/2005/Atom",
    "arxiv": "http://arxiv.org/schemas/atom",
    "opensearch": "http://a9.com/-/spec/opensearch/1.1/"
}

_request_lock = threading.Lock()
_next_request_time = 0.0


class ArxivProviderError(Exception):
    """Raised when arXiv retrieval fails."""
    pass


def extract_date(value):
    """Convert an arXiv timestamp to YYYY-MM-DD."""

    if not value:
        return None

    try:
        return date.fromisoformat(value[:10]).isoformat()
    except ValueError:
        return None


def extract_arxiv_id(url):
    """Extract a stable arXiv identifier without its version."""

    parsed = urllib.parse.urlsplit(url)

    if parsed.hostname not in {"arxiv.org", "www.arxiv.org"}:
        return None

    if not parsed.path.startswith("/abs/"):
        return None

    identifier = parsed.path[len("/abs/"):]

    # Remove version suffix, e.g. v1 or v5.
    identifier = re.sub(r"v\d+$", "", identifier)

    # Support both modern and legacy arXiv identifiers.
    pattern = r"(?:\d{4}\.\d{4,5}|[a-zA-Z][a-zA-Z0-9.-]*/\d{7})"

    if not re.fullmatch(pattern, identifier):
        return None

    return identifier


def parse_entry(entry):
    """Convert one Atom entry into a paper document."""

    raw_id = entry.findtext("atom:id", "", NAMESPACES)

    arxiv_id = extract_arxiv_id(raw_id)

    title = normalize_text(
        entry.findtext("atom:title", "", NAMESPACES)
    )

    if not arxiv_id or not title:
        return None

    abstract = normalize_text(
        entry.findtext("atom:summary", "", NAMESPACES)
    )

    published = extract_date(
        entry.findtext("atom:published", "", NAMESPACES)
    )

    updated = extract_date(
        entry.findtext("atom:updated", "", NAMESPACES)
    )

    authors = []

    for author in entry.findall("atom:author", NAMESPACES):

        name = normalize_text(
            author.findtext("atom:name", "", NAMESPACES)
        )

        if name:
            authors.append(name)

    categories = []

    for category in entry.findall("atom:category", NAMESPACES):

        term = category.get("term")

        if term:
            categories.append(term)

    doi = normalize_doi(
        entry.findtext("arxiv:doi", "", NAMESPACES)
    )

    versioned_id = urllib.parse.urlsplit(
        raw_id
    ).path[len("/abs/"):]

    paper_url = f"https://arxiv.org/abs/{versioned_id}"
    pdf_url = None

    for link in entry.findall("atom:link", NAMESPACES):

        href = link.get("href", "")
        parsed = urllib.parse.urlsplit(href)

        if parsed.hostname not in {"arxiv.org", "www.arxiv.org"}:
            continue

        if parsed.scheme not in {"http", "https"}:
            continue

        secure_url = parsed._replace(scheme="https").geturl()

        if link.get("rel") == "alternate":
            if parsed.path.startswith("/abs/"):
                paper_url = secure_url

        if (
            link.get("title") == "pdf"
            or link.get("type") == "application/pdf"
        ):
            if parsed.path.startswith("/pdf/"):
                pdf_url = secure_url

    return {
        "id": f"arxiv:{arxiv_id}",
        "source": "arxiv",
        "title": title,
        "abstract": abstract,
        "authors": normalize_string_list(authors),
        "published": published,
        "updated": updated,
        "year": int(published[:4]) if published else None,
        "url": paper_url,
        "pdf_url": pdf_url,
        "doi": doi,
        "categories": normalize_string_list(categories)
    }


def parse_response(xml_data):
    """Parse an arXiv Atom XML response."""

    try:
        root = ET.fromstring(xml_data)

    except ET.ParseError as exc:
        raise ArxivProviderError(
            "Invalid XML response from arXiv."
        ) from exc

    if root.tag != f"{{{NAMESPACES['atom']}}}feed":
        raise ArxivProviderError(
            "Unexpected response format from arXiv."
        )

    entries = root.findall("atom:entry", NAMESPACES)

    papers = []

    for entry in entries:

        raw_id = entry.findtext("atom:id", "", NAMESPACES)

        if "/api/errors" in raw_id:

            message = entry.findtext(
                "atom:summary",
                "Unknown arXiv API error.",
                NAMESPACES
            )

            raise ArxivProviderError(message)

        paper = parse_entry(entry)

        if paper is not None:
            papers.append(paper)

    if entries and not papers:
        raise ArxivProviderError(
            "arXiv returned entries without usable paper metadata."
        )

    return deduplicate_papers(papers)


def build_query(query):
    """Convert a plain-text query into an arXiv search query."""

    query = normalize_text(query)

    # Remove characters that could interfere with phrase syntax.
    query = query.replace('"', " ").replace("\\", " ")
    query = normalize_text(query)

    if not query:
        raise ValueError("Search query cannot be empty.")

    return f'all:"{query}"'


def fetch_response(url):
    """Execute a rate-limited HTTP request to arXiv."""

    global _next_request_time

    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "ResearchPaperSearch-CourseProject/1.0",
            "Accept": "application/atom+xml"
        }
    )

    with _request_lock:

        waiting_time = _next_request_time - time.monotonic()

        if waiting_time > 0:
            time.sleep(waiting_time)

        try:

            with urllib.request.urlopen(
                request,
                timeout=REQUEST_TIMEOUT
            ) as response:

                return response.read()

        except urllib.error.HTTPError as exc:
            status = exc.code
            exc.close()

            raise ArxivProviderError(
                f"arXiv returned HTTP error {status}."
            ) from exc

        except (urllib.error.URLError, OSError) as exc:

            raise ArxivProviderError(
                f"Could not connect to arXiv: {exc}"
            ) from exc

        finally:

            _next_request_time = (
                time.monotonic() + MIN_REQUEST_INTERVAL
            )


def search_papers(query, max_results=DEFAULT_MAX_RESULTS):
    """Retrieve research papers from the arXiv API."""

    if (
        isinstance(max_results, bool)
        or not isinstance(max_results, int)
        or not 1 <= max_results <= DEFAULT_MAX_RESULTS
    ):
        raise ValueError(
            f"max_results must be between 1 and "
            f"{DEFAULT_MAX_RESULTS}."
        )

    params = urllib.parse.urlencode({
        "search_query": build_query(query),
        "start": 0,
        "max_results": max_results,
        "sortBy": "relevance",
        "sortOrder": "descending"
    })

    url = f"{ARXIV_API_URL}?{params}"

    xml_data = fetch_response(url)

    return parse_response(xml_data)[:max_results]