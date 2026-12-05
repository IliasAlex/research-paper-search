# arXiv Integration

## Objective

Replace dummy research paper retrieval with real academic paper
retrieval using the arXiv API while maintaining compatibility
with the existing distributed microservices architecture.

## Implementation

The arXiv provider is implemented in
`providers/arxiv_provider.py` using Python's standard HTTP
and XML libraries.

The provider is responsible for:

- Constructing arXiv search queries.
- Sending HTTPS requests.
- Enforcing API request rate limits.
- Parsing Atom XML responses.
- Extracting research paper metadata.
- Handling missing optional metadata.
- Handling HTTP errors, connection failures, and timeouts.

No additional Python dependencies are required.

## Configuration

| Parameter | Value |
|---|---|
| API endpoint | https://export.arxiv.org/api/query |
| Maximum papers per request | 20 |
| Minimum interval between requests | 3 seconds |
| HTTP timeout | 30 seconds |
| Simultaneous API connections | 1 |
| Default CLI timeout | 120 seconds |
| Search strategy | Exact phrase |
| Sorting | Relevance |

The CLI timeout can be configured through the
`QUERY_TIMEOUT` environment variable.

## Architecture

The existing Redis Pub/Sub communication channels remain
unchanged.

```mermaid
flowchart TD
    A[Query API or CLI] --> B[Redis: papers:search_requests]
    B --> C[Search Service]
    C <--> D[arXiv Provider]
    D <--> E[External arXiv API]
    C -->|Success| F[Redis: papers:retrieved]
    F --> G[Ranking Service]
    G --> H[Redis: papers:ranked]
    H --> I[Summarization Service]
    I --> J[Redis: papers:completed]
    C -->|Failure| J
    J --> K[Query API]
    J --> L[CLI]
    K --> M[(MongoDB)]
```

Successful searches continue through the Ranking and
Summarization services.

Failed retrievals bypass these services and publish an
explicit failure message to the final results channel.

## Metadata

Retrieved papers follow the common paper schema defined in
[paper_schema.md](paper_schema.md).

The Ranking Service adds the `relevance_score` field.

The Summarization Service adds the `summary` field.

Both services preserve the original paper metadata.

## Failure Handling

The Search Service distinguishes successful searches with
zero results from unsuccessful API retrievals.

A failed retrieval produces a message with the following
structure:

```json
{
    "request_id": "unique-request-id",
    "query": "example query",
    "status": "failed",
    "papers": [],
    "error": "Academic paper retrieval failed."
}
```

The Query API persists the corresponding failed status
in MongoDB.

Database updates are conditional on the current job status
being pending.

The supported job state transitions are:

```mermaid
stateDiagram-v2
    [*] --> pending
    pending --> completed
    pending --> failed
    completed --> [*]
    failed --> [*]
```

Completed and failed jobs cannot be overwritten by subsequent
result messages through the normal completion and failure
operations.

## Automated Testing

Execute the automated tests from the repository root:

```bash
python -m unittest discover -s tests -v
```

| Test module | Tests | Result |
|---|---:|---|
| test_arxiv_provider.py | 20 | Passed |
| test_search_service.py | 3 | Passed |
| Total | 23 | Passed |

The automated tests cover:

- Text, identifier, and date normalization.
- Query construction and validation.
- XML parsing.
- Missing optional metadata.
- Empty search results.
- HTTP errors and connection failures.
- Request timeouts.
- Rate-limiting calculations.
- Successful Redis result publication.
- Empty result publication.
- Failed result publication.

## Integration Testing

Integration tests were performed on December 2, 2026,
using the complete local backend.

| Test | Result |
|---|---|
| Live arXiv retrieval | Passed |
| REST API integration | Passed |
| Ranking compatibility | Passed |
| Summarization compatibility | Passed |
| Metadata preservation | Passed |
| Concurrent search requests | Passed |
| Request ID correlation | Passed |
| CLI integration | Passed |
| Failure propagation | Passed |
| MongoDB persistence | Passed |

A search for `distributed systems` successfully retrieved
20 real research papers.

A search for `deep learning` through the CLI also retrieved
20 real research papers.

Failure propagation was tested using a query rejected by
the provider during query construction.

External HTTP failures were simulated in automated tests.

## Concurrent Search Results

Three HTTP search requests were submitted concurrently.

| Query | Papers | Response Time (s) |
|---|---:|---:|
| Machine learning | 20 | 1.126 |
| Audio enhancement | 20 | 4.142 |
| Image processing | 20 | 8.161 |

- Successful requests: 3/3
- Total paper results: 60
- Mean response time: 4.476 seconds
- Total execution time: 8.166 seconds

The HTTP requests were submitted concurrently, while external
arXiv requests were processed sequentially to respect the
API rate limits.

The measured response times include queueing, network
communication, paper processing, database persistence,
and HTTP polling delays.

These results represent a preliminary functional concurrency
test rather than a comprehensive performance evaluation.

## Known Limitations

- Only arXiv is currently supported.
- The search strategy uses exact-phrase matching.
- Citation counts are not available.
- Metadata deduplication is limited to individual search responses.
- Duplicate records across historical search jobs are not removed.
- API responses are not cached.
- Automatic API retries are not implemented.
- The API rate limiter operates within a single process.
- Only one Search Service instance should access arXiv.
- Redis Pub/Sub does not guarantee delivery to disconnected
  subscribers.
- Interrupted requests may remain pending.
- The existing ranking algorithm may assign identical scores
  to multiple papers.
- The existing summarization algorithm truncates abstracts
  after 30 words.

Additional metadata normalization, ranking, summarization,
and reliability improvements will be addressed in separate
development issues.