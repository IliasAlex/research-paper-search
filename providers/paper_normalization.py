import re
import string
import unicodedata

from urllib.parse import urlsplit, unquote


ASCII_LOWERCASE = str.maketrans(
    string.ascii_uppercase,
    string.ascii_lowercase
)


def normalize_text(value):
    """Normalize Unicode and unnecessary whitespace."""

    value = unicodedata.normalize("NFC", value or "")

    return " ".join(value.split())


def normalize_doi(value):
    """Convert DOI representations into a common identifier."""

    if not isinstance(value, str):
        return None

    value = value.strip()

    if not value:
        return None

    # Remove the optional DOI prefix.
    if value.lower().startswith("doi:"):
        value = value[4:].strip()

    # Convert DOI resolver URLs into bare identifiers.
    try:

        parsed = urlsplit(value)

        if parsed.scheme.lower() in {"http", "https"}:

            if parsed.hostname not in {
                "doi.org",
                "dx.doi.org"
            }:
                return None

            value = unquote(
                parsed.path.lstrip("/"),
                errors="strict"
            )

    except (ValueError, UnicodeError):
        return None

    value = value.strip()

    # Perform basic structural validation.
    if not re.fullmatch(
        r"10\.[0-9]+(?:\.[0-9]+)*/\S+",
        value
    ):
        return None

    # DOI comparison is case-insensitive for ASCII letters.
    return value.translate(ASCII_LOWERCASE)


def normalize_string_list(values):
    """Clean a list of strings and remove exact duplicates."""

    result = []
    seen = set()

    for value in values:

        if not isinstance(value, str):
            continue

        value = normalize_text(value)

        if not value or value in seen:
            continue

        seen.add(value)
        result.append(value)

    return result


def extract_version(paper):
    """Extract the arXiv version from available paper URLs."""

    versions = []

    for field in ("url", "pdf_url"):

        url = paper.get(field)

        if not url:
            continue

        try:
            path = urlsplit(url).path

        except ValueError:
            continue

        match = re.search(
            r"v([1-9]\d*)(?:\.pdf)?$",
            path
        )

        if match:
            versions.append(int(match.group(1)))

    return max(versions, default=0)


def version_priority(paper):
    """Determine which version of a paper to retain."""

    return (
        extract_version(paper),
        paper.get("updated") or "",
        paper.get("published") or ""
    )


def deduplicate_papers(papers):
    """
    Remove duplicate papers by stable ID and normalized DOI.

    Preserve the first occurrence's position in retrieval
    order when replacing an older version.
    """

    # Stage 1: Deduplicate by stable paper identifier.
    unique_by_id = {}

    for paper in papers:

        paper_id = paper.get("id")

        if not paper_id:
            continue

        if not paper.get("title"):
            continue

        if paper_id not in unique_by_id:

            unique_by_id[paper_id] = paper

        elif (
            version_priority(paper)
            > version_priority(unique_by_id[paper_id])
        ):

            unique_by_id[paper_id] = paper

    # Stage 2: Deduplicate retained papers by normalized DOI.
    unique_papers = []
    seen_dois = set()

    for paper in unique_by_id.values():

        doi = normalize_doi(paper.get("doi"))

        if doi is not None:

            if doi in seen_dois:
                continue

            seen_dois.add(doi)

        unique_papers.append(paper)

    return unique_papers