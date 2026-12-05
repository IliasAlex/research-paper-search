# Real Research Paper Pipeline Integration Testing

## Objective

Verify the complete research paper processing pipeline using
real research papers retrieved from arXiv.

The integration tests validate the communication between
microservices, asynchronous request processing, metadata
preservation, ranking, failure propagation, and persistent
storage.

## Testing Environment

The complete application was deployed on Vicky's computer,
which will also be used for the final project demonstration.

Testing date: December 5, 2026.

| Component | Environment |
|---|---|
| Operating system | Windows with Ubuntu WSL |
| Python | 3.14.4 |
| Redis | Local Redis server |
| MongoDB | MongoDB 8.0 Docker container |
| NGINX | 1.28.3 |
| REST API | FastAPI and Uvicorn |
| Academic data provider | arXiv |

All application services were executed as independent
processes on the same computer.

## Architecture

```mermaid
flowchart TD
    C[Client] --> N[NGINX API Gateway]
    N --> Q[Query API]
    Q -->|Create pending job| M[(MongoDB)]
    Q -->|papers:search_requests| R[Redis Pub/Sub]
    R --> S[Search Service]
    S <-->|HTTP API| A[arXiv]
    S -->|papers:retrieved| R
    R --> K[Ranking Service]
    K -->|papers:ranked| R
    R --> U[Summarization Service]
    U -->|papers:completed| R
    R --> Q
    Q -->|Persist final results| M
```

## Automated Regression Testing

All 67 automated tests passed.

| Test module | Tests passed |
|---|---:|
| arXiv provider | 20 |
| Search Service | 3 |
| Paper normalization | 19 |
| Provider integration | 2 |
| BM25 ranking | 15 |
| Ranking Service | 3 |
| Summarization Service | 5 |
| Total | 67 |

Total automated test execution time: 0.072 seconds.

## Infrastructure Verification

The following infrastructure checks passed:

- Redis connectivity.
- MongoDB connectivity.
- NGINX configuration validation.
- FastAPI health endpoint.
- NGINX gateway health endpoint.
- Active Redis subscribers on all four processing channels.

| Redis channel | Active subscribers |
|---|---:|
| papers:search_requests | 1 |
| papers:retrieved | 1 |
| papers:ranked | 1 |
| papers:completed | 1 |

## End-to-End Processing

A search request for "distributed systems" was submitted
through the NGINX gateway.

The request returned HTTP 202 Accepted and a unique
request identifier.

The job transitioned from pending to completed.

| Metric | Result |
|---|---:|
| Retrieved papers | 20 |
| Unique paper IDs | 20 |
| Unique non-null DOIs | 6 |
| Duplicate paper IDs | 0 |
| Duplicate non-null DOIs | 0 |
| Unique relevance scores | 20 |
| Complete abstracts preserved | 20 |

All returned relevance scores were within the expected
range and sorted in descending order.

## Concurrent Request Processing

Three search requests were submitted concurrently through
the REST API.

The evaluated queries were:

- Machine learning.
- Audio enhancement.
- Distributed consensus.

| Metric | Result |
|---|---:|
| Submitted requests | 3 |
| Completed requests | 3 |
| Unique request IDs | 3 |
| Total returned paper records | 60 |
| Mean request latency | 3.799 seconds |
| Total execution time | 7.190 seconds |

All requests completed independently with correct request
identifiers and query values.

Ranking, deduplication, and abstract preservation were
validated for each request.

External arXiv requests were processed sequentially to
respect the configured request interval.

## Input Validation

| Test | Expected | Actual | Result |
|---|---|---|---|
| Empty query | HTTP 422 | HTTP 422 | Passed |
| Whitespace query | HTTP 400 | HTTP 400 | Passed |
| Missing query | HTTP 422 | HTTP 422 | Passed |
| Unknown request ID | HTTP 404 | HTTP 404 | Passed |

## Failure Propagation

A query containing only a quotation mark was submitted.

The request passed REST API validation but was rejected
during query preparation by the arXiv provider.

The Search Service published a failure event through Redis.

The Query API persisted the failed job in MongoDB.

The client received the following final state:

```json
{
    "status": "failed",
    "papers": [],
    "error": "Academic paper retrieval failed."
}
```

The test confirmed that controlled processing failures
are propagated to the client instead of leaving the
request indefinitely pending.

This test did not simulate an actual arXiv outage.

## Database Persistence and Recovery

Four completed search jobs and one failed search job
were selected for persistence testing.

The complete API responses were saved before restarting
FastAPI and MongoDB.

After restarting both components, the same requests
were retrieved through the NGINX gateway.

| Metric | Before restart | After restart |
|---|---:|---:|
| Completed jobs | 4 | 4 |
| Failed jobs | 1 | 1 |
| Total jobs | 5 | 5 |
| Returned paper records | 80 | 80 |

All five JSON responses were identical before and after
the restart.

The test confirmed preservation of:

- Request identifiers.
- Original queries.
- Job statuses.
- Paper metadata.
- Ranking scores.
- Complete abstracts.
- Error messages.

The health endpoint also returned a healthy status
after restarting the components.

## Known Limitations

- Redis Pub/Sub does not provide durable message delivery.
- Messages may be lost when subscribers are disconnected.
- Automatic recovery of interrupted in-flight jobs is
  not implemented.
- Redis and MongoDB remain centralized infrastructure
  components.
- External paper retrieval depends on arXiv availability.
- Concurrent testing was limited to three requests.
- Persistence was tested using completed and failed jobs,
  rather than requests interrupted during processing.
- The updated real-paper pipeline was tested locally
  on one computer.

An earlier project milestone demonstrated microservice
communication across two physical computers.

## Conclusion

The integration tests demonstrated successful real
research paper retrieval, asynchronous request processing,
metadata normalization, deduplication, ranking, complete
abstract preservation, controlled failure propagation,
and persistent result storage.

The backend provides the REST API required for the
subsequent web interface implementation.