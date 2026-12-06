# Research Paper Search

A distributed microservices application for discovering and ranking research
papers from arXiv. The system processes search requests asynchronously,
normalizes paper metadata, removes duplicates, ranks results using BM25-style
scoring, preserves complete abstracts, and stores REST API search results in
MongoDB.

## Architecture

```mermaid
flowchart TD
    C[Browser or HTTP client] --> N[NGINX]
    N -->|REST API| Q[FastAPI Query Service]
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
    Q -->|Store final results| M
    Q -->|Return job status and papers| N
```

The Summarization Service preserves the complete abstract in the `summary`
field for backward compatibility. It does not generate new text or truncate
abstracts.

## Technologies

| Technology | Purpose |
|---|---|
| Python | Microservices and processing logic |
| Redis Pub/Sub | Asynchronous inter-service communication |
| FastAPI / Uvicorn | REST API and result consumer |
| NGINX | API gateway and static web interface, when deployed |
| MongoDB | Persistent storage of REST API search jobs and results |
| Docker | MongoDB container deployment |
| arXiv API | Research paper retrieval |
| BM25-style scoring | Field-weighted paper ranking |
| HTML, CSS, JavaScript | Lightweight web interface, when available |
| unittest | Automated testing |
| Git and GitHub | Version control and collaboration |

## 1. Installation

The backend was tested on Windows with Ubuntu WSL2 and Python 3.14.4.
The following instructions use Ubuntu. Run the commands inside Ubuntu (WSL2
or native Linux), unless otherwise stated.

### 1.1 Prerequisites

- Python 3.14.4 (tested version) with virtual environment support.
- Git, Redis, NGINX and curl.
- A working Docker installation. On Windows, start Docker Desktop and enable
  integration with the Ubuntu WSL2 distribution, or use a native Docker Engine
  installation inside Ubuntu.
- Internet access for installing dependencies and querying arXiv.
- Access to the GitHub repository.

Install system packages:

```bash
sudo apt update
sudo apt install -y git python3 python3-venv redis-server nginx curl
```

Verify the installed tools and Docker daemon:

```bash
python3 --version
redis-server --version
nginx -v
docker info
```

If the tested Python version is not available through the distribution's default
packages, install it separately with virtual environment support or use a
compatible Python version and verify it with the automated tests.

If using Docker Desktop, make sure it is running before executing Docker commands.
For a native Docker Engine that requires administrator privileges, prefix the
Docker commands below with `sudo`.

### 1.2 Clone the repository and install Python dependencies

```bash
git clone https://github.com/IliasAlex/research-paper-search.git
cd research-paper-search
git switch master

python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Use the interpreter that matches the tested Python version when creating the
virtual environment, if it differs from `python3`.

Run the automated regression tests:

```bash
python -m unittest discover -s tests -v
```

The verified backend contains 67 automated tests. All passed during integration
testing.

### 1.3 Start Redis

```bash
sudo service redis-server start
redis-cli -h 127.0.0.1 -p 6379 ping
```

Expected response: `PONG`.

### 1.4 Configure MongoDB

Create the MongoDB container once:

```bash
docker volume create research-mongodb-data

docker run -d \
  --name research-mongodb \
  -p 127.0.0.1:27017:27017 \
  -v research-mongodb-data:/data/db \
  mongodb/mongodb-community-server:8.0-ubi8
```

If the container already exists, do not recreate it. Start it instead:

```bash
docker start research-mongodb
```

Verify connectivity (retry if MongoDB is still initializing):

```bash
docker exec research-mongodb mongosh \
  --eval 'db.adminCommand({ping: 1})'
```

Expected response: `{ ok: 1 }`.

| Setting | Value |
|---|---|
| Host | `127.0.0.1` |
| Port | `27017` |
| Database | `research_paper_search` |
| Collection | `search_jobs` |
| Connection URI | `mongodb://127.0.0.1:27017` |
| Docker volume | `research-mongodb-data` |

The named volume preserves data across container restarts and container
replacement when the same volume is mounted. Do not delete the volume if you
want to retain search results. This local configuration does not enable database
authentication; do not expose it publicly.

### 1.5 Configure NGINX

Create or update `/etc/nginx/sites-available/research-paper-search`.
If an existing configuration is present, back it up and preserve any necessary
site-specific settings.

```bash
sudo nano /etc/nginx/sites-available/research-paper-search
```

Use the following configuration for a fresh local installation:

```nginx
server {
    listen 80;
    server_name localhost 127.0.0.1;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Enable the project configuration:

```bash
sudo ln -sfn /etc/nginx/sites-available/research-paper-search \
  /etc/nginx/sites-enabled/research-paper-search
```

On a dedicated development machine, disable the default NGINX site if it is
still enabled and conflicts with this project (do not remove other sites):

```bash
sudo rm -f /etc/nginx/sites-enabled/default
```

Validate and start NGINX:

```bash
sudo nginx -t && sudo service nginx start
sudo service nginx reload
```

### 1.6 Deploy the web interface (when available)

If the frontend has been merged into the repository, deploy it from the
repository root:

```bash
sudo install -D -m 644 frontend/index.html \
  /var/www/research-paper-search/index.html
```

Add this exact-match location inside the existing NGINX `server` block, keeping
the existing `location /` reverse proxy unchanged:

```nginx
location = / {
    root /var/www/research-paper-search;
    try_files /index.html =404;
}
```

If this location already exists, do not add it again. Validate and reload:

```bash
sudo nginx -t && sudo service nginx reload
```

The homepage is served by NGINX while `/health`, `/search` and
`/search/{request_id}` are forwarded to FastAPI. No additional frontend packages
or CORS configuration are required for this same-origin setup.

After editing `frontend/index.html`, repeat the `install` command to deploy the
updated file. Skip this subsection if the frontend has not yet been merged.

## 2. Running the Application

### 2.1 Start infrastructure

On subsequent runs, there is no need to recreate the MongoDB container or
reconfigure NGINX. Ensure Docker is running, then execute:

```bash
sudo service redis-server start
docker start research-mongodb
sudo service nginx start
```

Verify Redis and MongoDB are ready using the ping commands in Section 1.

### 2.2 Start the application services

Open four separate Ubuntu terminals. In **each** terminal, navigate to the
repository root and activate the virtual environment:

```bash
cd ~/research-paper-search
source .venv/bin/activate

export REDIS_HOST=127.0.0.1
export REDIS_PORT=6379
unset REDIS_PASSWORD
```

Adjust the repository path if you cloned it elsewhere. These settings select the
local development Redis server without authentication.

**Terminal 1 — Search Service**

```bash
python -m services.search_service
```

**Terminal 2 — Ranking Service**

```bash
python -m services.ranking_service
```

**Terminal 3 — Summarization Service**

```bash
python -m services.summarization_service
```

**Terminal 4 — Query API**

```bash
export MONGO_URI=mongodb://127.0.0.1:27017
python -m uvicorn services.query_api:app --host 127.0.0.1 --port 8000
```

Keep all four terminals running. Start only one instance of each processing
service: Redis Pub/Sub broadcasts messages to all subscribers, rather than
load-balancing jobs across workers.

### 2.3 Verify application health

In a fifth terminal, check the Redis subscriptions:

```bash
redis-cli PUBSUB NUMSUB \
  papers:search_requests papers:retrieved papers:ranked papers:completed
```

Each channel should have one subscriber when only the four application
processes above are running and no CLI client is connected.

Check FastAPI directly and through NGINX:

```bash
curl -fsS http://127.0.0.1:8000/health
curl -fsS http://localhost/health
```

Expected response:

```json
{"status":"healthy","redis":"connected","mongodb":"connected"}
```

The health endpoint checks infrastructure connectivity, not individual worker
availability. Check Redis subscriptions separately.

### 2.4 Use the web interface

If Section 1.6 was completed, open http://localhost/ in your browser. On Windows
with WSL2, use the Windows browser with localhost forwarding enabled.

Enter a query such as `distributed systems` and submit the search. The frontend
polls the REST API until the job completes and displays the ranked papers.

### 2.5 Use the REST API

Submit a search through the NGINX gateway:

```bash
curl -i -X POST http://localhost/search \
  -H 'Content-Type: application/json' \
  -d '{"query":"distributed systems"}'
```

Expected HTTP status: `202 Accepted`.

```json
{"request_id":"<generated UUID>","status":"pending"}
```

Copy the returned request ID into the following command:

```bash
REQUEST_ID='replace-with-returned-uuid'
curl -fsS "http://localhost/search/$REQUEST_ID" | python -m json.tool
```

Repeat the GET request until the status changes from `pending` to `completed`
or `failed`. Completed jobs contain the ranked papers. Failed jobs contain an
error message. Previously completed REST API jobs can be retrieved again using
the same request ID without repeating the arXiv search.

| Method | Endpoint | Description |
|---|---|---|
| GET | `/health` | API and infrastructure health |
| POST | `/search` | Submit an asynchronous search |
| GET | `/search/{request_id}` | Retrieve job status and results |

### 2.6 Use the command-line client

Alternatively, from the repository root with the virtual environment active:

```bash
REDIS_HOST=127.0.0.1 REDIS_PORT=6379 \
  python -m services.query_service "distributed systems"
```

The CLI communicates directly with Redis. Unlike searches submitted through
FastAPI, CLI requests do not create persistent MongoDB search jobs.

### 2.7 Stop the application

Allow active searches to finish, then press `Ctrl+C` in each of the four
application terminals. To stop the dedicated development infrastructure:

```bash
sudo service nginx stop
sudo service redis-server stop
docker stop research-mongodb
```

Do not stop shared services used by other applications. Do not delete the MongoDB
container or its data volume as part of the normal shutdown procedure.

## 3. Configuration

| Environment variable | Default | Description |
|---|---|---|
| `REDIS_HOST` | `127.0.0.1` | Redis server address |
| `REDIS_PORT` | `6379` | Redis server port |
| `REDIS_PASSWORD` | Unset | Optional Redis authentication |
| `MONGO_URI` | `mongodb://127.0.0.1:27017` | MongoDB connection URI |

## 4. Distributed Deployment (Two Physical Computers)

An earlier milestone demonstrated deployment across two Windows computers
running Ubuntu WSL. The later real-paper pipeline was validated locally on the
demonstration computer.

| Node 1 | Node 2 |
|---|---|
| NGINX | Ranking Service |
| FastAPI Query API | Summarization Service |
| Redis Pub/Sub | HTTP client |
| MongoDB | |
| Search Service | |

An SSH tunnel provides encrypted communication without directly exposing Redis
or MongoDB ports to the local network. Configure an SSH server on Node 1 with an
authorized account, key-based authentication and appropriate forwarding
permissions before attempting this deployment.

Start the infrastructure, Search Service and Query API on Node 1 using Section 2.
Do not start the Ranking or Summarization Services there.

From Node 2, establish the tunnel (replace `NODE_1_IP` and use your authorized
SSH key and account):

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

In two separate Node 2 terminals, from the repository root with the virtual
environment active, start the remote workers:

```bash
REDIS_HOST=127.0.0.1 REDIS_PORT=6380 \
  python -m services.ranking_service
```

```bash
REDIS_HOST=127.0.0.1 REDIS_PORT=6380 \
  python -m services.summarization_service
```

Verify connectivity and submit a request from Node 2:

```bash
redis-cli -p 6380 ping
curl -fsS http://127.0.0.1:8080/health

curl -X POST http://127.0.0.1:8080/search \
  -H 'Content-Type: application/json' \
  -d '{"query":"audio enhancement"}'
```

Retrieve results through `http://127.0.0.1:8080/search/REQUEST_ID`, replacing
`REQUEST_ID` with the returned ID.

## 5. Academic Paper Retrieval and Ranking

The Search Service retrieves up to 20 real papers per query using the arXiv API.
Paper metadata includes identifiers, titles, abstracts, authors, submission and
update dates, categories, DOIs (when available), and links to the papers and PDFs.
Metadata is normalized and duplicates are removed using stable arXiv identifiers
and normalized DOIs.

The Ranking Service uses a field-weighted BM25-style algorithm that considers
term frequency, inverse document frequency, document length, and separate title
and abstract weights. Relevance scores are relative to the retrieved candidate
set, not probabilities of relevance.

The Summarization Service preserves full abstracts and ranking order before
publishing the completed results. The Query API stores REST API jobs and their
results in MongoDB.

## 6. Testing and Results

Run all automated tests:

```bash
python -m unittest discover -s tests -v
```

Real-paper integration results (December 5, 2026):

| Test | Result |
|---|---|
| Automated regression tests | 67/67 passed |
| First end-to-end search | 20 papers returned |
| Paper identifiers and non-null DOIs | No duplicates within the tested results |
| Ranking and abstract preservation | Passed |
| Concurrent searches | 3/3 completed; 60 paper records |
| Mean concurrent request latency | 3.799 seconds |
| Total concurrent test duration | 7.190 seconds |
| Invalid input handling | 4/4 passed |
| Controlled retrieval failure propagation | Passed |
| Persistence after FastAPI and MongoDB restarts | 5/5 identical job responses |
| New search after restart | Completed; 20 papers returned |

The earlier two-node deployment was also tested with ten concurrent dummy-paper
requests, request correlation, partial processing service failure and recovery
for new requests. The updated real-paper pipeline was tested on one computer.

## 7. Known Limitations

- Redis Pub/Sub provides at-most-once delivery; messages published while a
  subscriber is disconnected are not retained.
- Interrupted in-flight jobs are not automatically recovered. Restarted workers
  can process new requests, but lost messages may leave older jobs pending.
- Redis and MongoDB are centralized components and single points of failure.
- Retrieval depends on arXiv availability and the configured request interval.
  The single Search Service processes external requests sequentially.
- Ranking is lexical and limited to retrieved candidates. The measured ranking
  evaluation showed better score discrimination, not superior relevance metrics.
- The local development setup does not implement production authentication or
  high availability. Keep it on a trusted development machine or network.

## 8. Troubleshooting

| Problem | Suggested check |
|---|---|
| Docker socket unavailable | Start Docker Desktop / WSL integration or the native Docker daemon; run `docker info`. |
| MongoDB connection refused | Start `research-mongodb`, run its ping command, inspect `docker logs research-mongodb`. |
| NGINX 502 Bad Gateway | Confirm Uvicorn is running on port 8000 and check `curl http://127.0.0.1:8000/health`. |
| NGINX default page or missing frontend | Check the enabled project site, deployed HTML file and exact-match homepage location. |
| Search remains pending | Check all four Redis subscription counts and service logs; a disconnected subscriber may have missed a message. |
| Ranking module not found | Activate the virtual environment and run `python -m services.ranking_service` from the repository root. |
| Search fails | Inspect Search Service logs and verify arXiv connectivity; an invalid provider query may also cause a failure. |

## 9. Documentation

- [Academic API Selection](docs/api_selection.md)
- [Common Research Paper Schema](docs/paper_schema.md)
- [arXiv Integration](docs/arxiv_integration.md)
- [Metadata Normalization and Deduplication](docs/metadata_normalization.md)
- [Research Paper Ranking](docs/ranking.md)
- [Pipeline Integration Testing](docs/pipeline_integration.md)
