# Common Research Paper Schema

## Objective

Define a common paper document structure used by the Search, Ranking, and Summarization services.

The schema allows different academic paper providers to be integrated without requiring changes to the downstream processing services.

## Paper Metadata

| Field | Type | Description |
|---|---|---|
| id | string | Stable provider-prefixed paper identifier |
| source | string | Academic paper provider |
| title | string | Research paper title |
| abstract | string | Original paper abstract |
| authors | list of strings | Paper authors |
| published | string or null | Initial provider submission or publication date |
| updated | string or null | Latest provider update date |
| year | integer or null | Year derived from the published field |
| url | string | Paper landing page |
| pdf_url | string or null | Link to PDF document |
| doi | string or null | Digital Object Identifier |
| categories | list of strings | Research subject categories |
| relevance_score | float | Ranking score added by Ranking Service |
| summary | string | Summary added by Summarization Service |

## Example Search Service Output

The following is an illustrative document.

```json
{
    "id": "arxiv:2401.12345",
    "source": "arxiv",
    "title": "Example Research Paper",
    "abstract": "An example abstract.",
    "authors": [
        "Author One",
        "Author Two"
    ],
    "published": "2024-01-22",
    "updated": "2024-02-15",
    "year": 2024,
    "url": "https://arxiv.org/abs/2401.12345",
    "pdf_url": "https://arxiv.org/pdf/2401.12345",
    "doi": null,
    "categories": [
        "cs.AI",
        "cs.LG"
    ]
}
```

## Field Ownership

### Search Service

The Search Service is responsible for retrieving and normalizing all original paper metadata.

### Ranking Service

The Ranking Service adds the `relevance_score` field and sorts the papers by relevance.

The score must be between 0 and 1.

All original metadata must be preserved.

### Summarization Service

The Summarization Service adds the `summary` field using the original abstract.

The original abstract, metadata, relevance score, and ranking order must be preserved.

### Query Service

The Query Service stores completed paper documents in MongoDB and returns them through the REST API.

## Normalization Rules

- Paper identifiers must be prefixed with the source name.
- arXiv version suffixes are removed from stable identifiers.
- Version-specific paper and PDF links may be preserved.
- Titles and abstracts use Unicode NFC and whitespace normalization.
- Dates use the YYYY-MM-DD format.
- DOI resolver prefixes are removed.
- DOI ASCII letters are normalized to lowercase.
- Invalid or missing DOIs are represented using null.
- Duplicate authors and categories are removed.
- Missing optional scalar metadata is represented using null.
- Missing lists are represented using empty lists.
- Missing abstracts are represented using an empty string.
- Papers without valid identifiers or titles are excluded.
- Duplicate papers are removed using stable identifiers and normalized DOIs.
- The highest available arXiv version is retained.
- Original retrieval order is preserved during deduplication.

For arXiv records, the published field represents the initial
arXiv submission date, not necessarily the date of peer-reviewed
publication.

For additional implementation details, see
[Metadata Normalization and Deduplication](metadata_normalization.md).

## Redis Message Format

The existing Redis Pub/Sub message structure remains unchanged:

```json
{
    "request_id": "unique-request-id",
    "query": "distributed systems",
    "papers": []
}
```

The papers field contains a list of paper documents.

### Communication Channels

| Channel | Publisher | Subscriber |
|---|---|---|
| papers:search_requests | Query Service | Search Service |
| papers:retrieved | Search Service | Ranking Service |
| papers:ranked | Ranking Service | Summarization Service |
| papers:completed | Summarization Service | Query Service |

## Backward Compatibility

The fields `id`, `title`, and `abstract` remain compatible with the existing dummy paper implementation.

Additional metadata fields do not require a MongoDB schema migration.

The existing REST API endpoints and Redis Pub/Sub channel names remain unchanged.