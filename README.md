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