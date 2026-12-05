# Research Paper Search

Distributed microservices system for searching,
ranking, and summarizing research papers.

## Technologies
- Python
- Redis Streams
- NGINX (planned)
- MongoDB (planned)

## Current milestone
Communication between Query Service and Search Service
using dummy research papers.


## MongoDB Database

MongoDB provides persistent storage for search requests,
ranked research papers, and summaries.

### Prerequisites

- Docker Desktop
- WSL2 integration enabled

### Start MongoDB

```bash
docker run -d \
  --name research-mongodb \
  -p 127.0.0.1:27017:27017 \
  -v research-mongodb-data:/data/db \
  mongodb/mongodb-community-server:8.0-ubi8
```

### Start an existing container

```bash
docker start research-mongodb
```

### Stop MongoDB

```bash
docker stop research-mongodb
```

### Verify connectivity

```bash
docker exec research-mongodb mongosh \
  --eval 'db.runCommand({ping: 1})'
```

### Database configuration

- Host: localhost
- Port: 27017
- Database: research_paper_search
- Collection: search_jobs
- Connection URI: mongodb://localhost:27017
- Docker volume: research-mongodb-data

The Docker volume preserves database contents across
container restarts.

This configuration is intended for local development.
Database authentication is not enabled.

## Distributed Deployment

The application supports deployment across multiple physical computers through configurable Redis connection parameters.

### Environment Variables

| Variable | Default | Description |
|---|---|---|
| `REDIS_HOST` | `127.0.0.1` | Redis server address |
| `REDIS_PORT` | `6379` | Redis server port |
| `REDIS_PASSWORD` | None | Optional Redis authentication |
| `MONGO_URI` | `mongodb://127.0.0.1:27017` | MongoDB connection URI |

### Two-Node Deployment

The distributed deployment was tested using two physical computers running Windows and Ubuntu WSL.

Node 1 hosts:

- NGINX
- FastAPI Query Service
- Redis Pub/Sub
- MongoDB
- Search Service

Node 2 hosts:

- Ranking Service
- Summarization Service
- HTTP client

### Secure Network Communication

An SSH tunnel provides encrypted communication between the two computers without directly exposing Redis or MongoDB ports to the local network.

The SSH server must be configured on Node 1 with an authorized SSH account and appropriate port-forwarding permissions.

From Node 2, establish the tunnel:

```bash
ssh -N \
  -i ~/.ssh/distributed_systems \
  -o IdentitiesOnly=yes \
  -o ExitOnForwardFailure=yes \
  -o ServerAliveInterval=30 \
  -L 127.0.0.1:6380:127.0.0.1:6379 \
  -L 127.0.0.1:8080:127.0.0.1:80 \
  ds-tunnel@NODE_1_IP
```

Start the Ranking Service on Node 2:

```bash
REDIS_HOST=127.0.0.1 REDIS_PORT=6380 \
python services/ranking_service.py
```

Start the Summarization Service on Node 2:

```bash
REDIS_HOST=127.0.0.1 REDIS_PORT=6380 \
python services/summarization_service.py
```

Only one instance of each processing service should subscribe to the shared broker.

Verify remote Redis connectivity:

```bash
redis-cli -p 6380 ping
```

Verify remote API connectivity:

```bash
curl http://127.0.0.1:8080/health
```

Submit a distributed search request:

```bash
curl -X POST http://127.0.0.1:8080/search \
  -H "Content-Type: application/json" \
  -d '{"query":"audio enhancement"}'
```

Retrieve the results using the generated request ID:

```bash
curl http://127.0.0.1:8080/search/REQUEST_ID
```

### Integration Testing

The following scenarios were successfully tested:

- Single-node and two-node deployments.
- Asynchronous communication between remote microservices.
- Ten concurrent search requests.
- Unique request IDs and correct result correlation.
- Persistent storage in MongoDB.
- Partial processing service failure.
- Independent service restart and recovery.
- Availability of previously completed results after service failure.

### Known Limitations

Redis Pub/Sub provides at-most-once message delivery. Messages published while a subscriber is disconnected are not retained.

Restarting an unavailable processing service allows new requests to be processed but does not automatically recover previously interrupted requests.

Redis and MongoDB remain centralized components and represent single points of failure.

Additional reliability mechanisms will be addressed in a subsequent development milestone.

## Academic Paper Retrieval

The project uses arXiv as the initial academic paper provider.

- [Academic API Selection](docs/api_selection.md)
- [Common Research Paper Schema](docs/paper_schema.md)

The integration of real research paper retrieval is part of
Milestone 3.

## Academic Paper Retrieval

The Search Service retrieves real research papers from
arXiv through a dedicated provider module.

Each search retrieves up to 20 research papers, including
titles, abstracts, authors, submission dates, categories,
DOIs when available, and links to the original papers.

The retrieved papers are ranked, summarized, and stored
in MongoDB through the existing distributed processing
pipeline.

### Documentation

- [Academic API Selection](docs/api_selection.md)
- [Common Research Paper Schema](docs/paper_schema.md)
- [arXiv Integration](docs/arxiv_integration.md)
- [Metadata Normalization and Deduplication](docs/metadata_normalization.md)

### Automated Tests

```bash
python -m unittest discover -s tests -v
```

### Example CLI Search

```bash
python -m services.query_service "distributed systems"
```

### Example REST API Search

```bash
curl -X POST http://127.0.0.1/search \
  -H "Content-Type: application/json" \
  -d '{"query":"distributed systems"}'
```

Retrieve the results using the returned request ID:

```bash
curl http://127.0.0.1/search/REQUEST_ID
```

## Research Paper Ranking

The Ranking Service uses a field-weighted BM25-style
algorithm to calculate research paper relevance.

The algorithm considers term frequency, inverse document
frequency, document length, and separate title and abstract
weights.

The ranked papers retain their original metadata and are
forwarded to the Summarization Service through Redis.

Start the Ranking Service from the repository root:

```bash
python -m services.ranking_service
```

For implementation details and evaluation results, see
[Research Paper Ranking](docs/ranking.md).

## Pipeline Integration Testing

The complete research paper processing pipeline has been
tested using real arXiv research papers.

Testing includes asynchronous request processing,
concurrent searches, input validation, failure propagation,
metadata preservation, and MongoDB persistence.

All 67 automated regression tests passed.

For detailed integration results, see
[Pipeline Integration Testing](docs/pipeline_integration.md).