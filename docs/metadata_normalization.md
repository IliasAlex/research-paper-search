# Paper Metadata Normalization and Deduplication

## Objective

Ensure that retrieved research papers have consistent metadata
and that duplicate papers are removed before being published
to the distributed processing pipeline.

## Implementation

Metadata normalization and deduplication are implemented in
`providers/paper_normalization.py`.

The normalization module is integrated into the arXiv provider
and executes before the Search Service publishes its results
to Redis.

No additional Python dependencies are required.

## Normalization Rules

| Metadata | Normalization |
|---|---|
| Paper identifier | Stable provider-prefixed identifier |
| arXiv version | Removed from stable identifier |
| Title | Unicode NFC and whitespace normalization |
| Abstract | Unicode NFC and whitespace normalization |
| Authors | Whitespace normalization and duplicate removal |
| Categories | Whitespace normalization and duplicate removal |
| DOI | Resolver prefix removal and ASCII case normalization |
| Dates | YYYY-MM-DD format |
| Paper URLs | HTTPS with version information preserved when available |
| Missing optional scalar fields | null |
| Missing lists | Empty list |
| Missing abstract | Empty string |

Papers without valid identifiers or titles are excluded
during provider parsing.

Unicode NFC normalization preserves scientific symbols
and mathematical notation without applying aggressive
compatibility transformations.

## DOI Normalization

Different representations of the same DOI are converted
into a consistent identifier.

| Original DOI | Normalized DOI |
|---|---|
| 10.1109/ABC | 10.1109/abc |
| DOI:10.1109/ABC | 10.1109/abc |
| https://doi.org/10.1109/ABC | 10.1109/abc |
| Invalid identifier | null |

DOI validation is structural and does not require external
DOI resolution requests.

## Deduplication Strategy

Deduplication is performed in two stages.

### Stage 1: Stable Paper Identifier

Papers sharing the same stable identifier are considered
duplicates.

When multiple arXiv versions are available, the highest
available version is retained.

If version numbers are identical, the update and publication
dates are used as secondary selection criteria.

If all selection criteria are identical, the first retrieved
record is retained.

The position of the first occurrence is preserved when an
older version is replaced.

### Stage 2: DOI

After stable identifier deduplication, papers sharing the
same normalized non-null DOI are treated as duplicates.

The first paper in the remaining retrieval order is retained.

Papers without DOIs are not considered duplicates solely
because their DOI fields are missing.

Identical titles alone are not sufficient to classify
two papers as duplicates.

## Integration Architecture

```mermaid
flowchart TD
    A[External arXiv API] --> B[Atom XML Parser]
    B --> C[Metadata Normalization]
    C --> D[Stable ID Deduplication]
    D --> E[DOI Deduplication]
    E --> F[Search Service]
    F --> G[Redis: papers:retrieved]
    G --> H[Ranking Service]
    H --> I[Summarization Service]
    I --> J[Query API]
    J --> K[(MongoDB)]
```

The existing Redis channels, REST API endpoints, and paper
document schema remain compatible.

The Ranking and Summarization services do not require
modifications for this implementation.

## Automated Testing

Execute the automated tests from the repository root:

```bash
python -m unittest discover -s tests -v
```

| Test Module | Tests | Result |
|---|---:|---|
| test_arxiv_provider.py | 20 | Passed |
| test_search_service.py | 3 | Passed |
| test_paper_normalization.py | 19 | Passed |
| test_provider_integration.py | 2 | Passed |
| Total | 44 | Passed |

The tests cover:

- Unicode normalization.
- Preservation of scientific characters.
- Whitespace normalization.
- DOI normalization and structural validation.
- Duplicate author and category removal.
- Stable identifier deduplication.
- DOI-based deduplication.
- Selection of the latest available arXiv version.
- Preservation of retrieval order.
- Missing metadata handling.
- Integration with the arXiv XML parser.
- Publication of unique papers through the Search Service.

## Controlled Duplicate Testing

A synthetic XML response containing six paper entries
was used to verify the complete provider implementation.

The response contained:

- Multiple versions of the same arXiv paper.
- Different arXiv identifiers sharing the same DOI.
- An exact duplicate paper entry.
- Duplicate authors and categories.

| Metric | Result |
|---|---:|
| Input paper entries | 6 |
| Output unique papers | 3 |
| Duplicate entries removed | 3 |
| Duplicate IDs remaining | 0 |
| Duplicate DOIs remaining | 0 |

The controlled integration tests passed successfully.

## Live Integration Testing

Live integration testing was performed on December 2, 2026,
using the search query `distributed systems`.

| Metric | Provider | REST API | MongoDB |
|---|---:|---:|---:|
| Retrieved papers | 20 | 20 | 20 |
| Unique paper IDs | 20 | 20 | 20 |
| Papers with DOI | 6 | 6 | 6 |
| Unique DOIs | 6 | 6 | 6 |
| Duplicate IDs | 0 | 0 | 0 |
| Duplicate DOIs | 0 | 0 | 0 |

The complete search request successfully reached the
completed state in MongoDB.

The results confirm that normalized metadata and unique
paper identifiers are preserved throughout the existing
ranking, summarization, persistence, and REST API pipeline.

The live response did not require demonstrated duplicate
removal. Duplicate removal was verified separately using
controlled synthetic responses.

## Known Limitations

- Deduplication is performed within individual search
  responses.
- Duplicate papers across historical MongoDB jobs are
  not removed.
- DOI-based deduplication assumes that records sharing
  the same DOI represent the same publication.
- Fuzzy title matching is not implemented.
- Missing metadata is not merged between duplicate records.
- Additional API requests are not issued to replace
  removed duplicate papers.
- DOI identifiers are not verified through external
  resolution services.
- Version selection is based on the versions available
  in the retrieved response, not all versions on arXiv.