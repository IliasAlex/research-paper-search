# Research Paper Ranking

## Objective

Improve the relevance scoring of retrieved research papers
while maintaining compatibility with the existing distributed
microservices architecture.

## Previous Implementation

The original Ranking Service used binary keyword overlap
between the search query and the paper title and abstract.

Title matches were weighted twice as heavily as abstract
matches.

This approach did not consider term frequency, inverse
document frequency, or document length.

Consequently, many retrieved papers received identical
relevance scores.

## Proposed Implementation

The improved ranking algorithm is implemented in
`ranking/bm25.py`.

The implementation uses a field-weighted BM25-style approach
with separate title and abstract relevance scores.

The algorithm incorporates:

- Case-insensitive tokenization.
- Unique query terms.
- Term frequency.
- Inverse document frequency.
- Term-frequency saturation.
- Document length normalization.
- Separate title and abstract weighting.
- Normalized relevance scores.
- Stable sorting for identical full-precision scores.

No additional Python dependencies are required.

## Ranking Parameters

| Parameter | Value |
|---|---:|
| Title weight | 0.65 |
| Abstract weight | 0.35 |
| Term-frequency saturation (k1) | 1.2 |
| Length normalization (b) | 0.75 |
| Minimum relevance score | 0 |
| Maximum relevance score | 1 |
| Stored score precision | 4 decimal places |

These parameters were selected as initial configuration
values and were not experimentally optimized.

Inverse document frequency and average field lengths are
calculated from the retrieved candidate papers.

The resulting relevance scores are relative to the current
candidate set and should not be interpreted as probabilities
of relevance.

## Architecture

The ranking algorithm is separated from the Redis
communication logic.

```mermaid
flowchart TD
    A[Search Service] --> B[Redis: papers:retrieved]
    B --> C[Ranking Service]
    C --> D[BM25-style Ranking Module]
    D --> C
    C --> E[Redis: papers:ranked]
    E --> F[Summarization Service]
```

The Ranking Service receives retrieved papers, calculates
their relevance scores, sorts them in descending order,
and publishes the ranked results.

The original paper metadata, query, and request identifier
are preserved.

The Redis communication channels and message schema remain
unchanged.

## Starting the Ranking Service

Execute from the repository root:

```bash
python -m services.ranking_service
```

The existing Redis environment variables remain supported:

- REDIS_HOST
- REDIS_PORT
- REDIS_PASSWORD

## Automated Testing

Execute:

```bash
python -m unittest discover -s tests -v
```

| Test Module | Tests |
|---|---:|
| test_arxiv_provider.py | 20 |
| test_search_service.py | 3 |
| test_paper_normalization.py | 19 |
| test_provider_integration.py | 2 |
| test_bm25.py | 15 |
| test_ranking_service.py | 3 |
| Total | 62 |

The ranking tests cover:

- Tokenization.
- Empty queries and paper lists.
- Missing abstracts.
- Irrelevant papers.
- Title weighting.
- Term frequency.
- Inverse document frequency.
- Document length normalization.
- Relevance score bounds.
- Metadata preservation.
- Input immutability.
- Stable sorting.
- Repeated query terms.
- Redis result publication.
- Empty result publication.
- Recovery from invalid JSON messages.

## Comparative Evaluation

Three queries were selected to evaluate the original and
proposed ranking algorithms:

- Distributed systems.
- Audio enhancement.
- Distributed consensus.

Each query retrieved 20 real research papers from arXiv.

Both ranking algorithms were evaluated using identical
candidate sets.

The original arXiv retrieval order was also included as a
baseline for relevance evaluation.

### Score Discrimination

| Query | Original Unique Scores | BM25 Unique Scores |
|---|---:|---:|
| Distributed systems | 1 | 20 |
| Audio enhancement | 5 | 20 |
| Distributed consensus | 1 | 20 |
| Mean | 2.33 | 20.00 |

### Percentage of Papers Involved in Score Ties

| Query | Original (%) | BM25 (%) |
|---|---:|---:|
| Distributed systems | 100 | 0 |
| Audio enhancement | 95 | 0 |
| Distributed consensus | 100 | 0 |
| Mean | 98.33 | 0.00 |

The improved algorithm eliminated relevance-score ties
across all three evaluated candidate sets.

### Ranking Runtime

Each ranking algorithm was executed 100 times per query.

The median execution time was recorded.

Network communication, Redis communication, database
operations, and input preparation were excluded.

| Query | Original (ms) | BM25 (ms) |
|---|---:|---:|
| Distributed systems | 1.0189 | 1.5150 |
| Audio enhancement | 3.3113 | 2.7315 |
| Distributed consensus | 1.0898 | 2.7075 |
| Mean | 1.8067 | 2.3180 |

The additional average ranking latency was approximately
0.511 milliseconds.

### Ranking Quality

All 60 query-paper pairs were manually assigned relevance
grades using their titles and abstracts.

The following relevance grades were used:

- 0: Irrelevant.
- 1: Partially relevant.
- 2: Directly relevant.

The assessment order was shuffled, and ranking scores
were excluded from the judgment interface.

Precision@5 considered papers with relevance grade 2
as relevant.

NDCG@10 incorporated all three relevance grades.

| Method | Mean Precision@5 | Mean NDCG@10 |
|---|---:|---:|
| arXiv retrieval order | 1.0000 | 1.0000 |
| Original ranking | 1.0000 | 1.0000 |
| BM25-style ranking | 1.0000 | 1.0000 |

All three methods achieved perfect scores across the
evaluated queries.

The proposed algorithm therefore improved score
discrimination while maintaining the measured ranking
quality.

The evaluation does not establish superior relevance
compared with the original ranking algorithm.

## Live Redis Integration

The updated Ranking Service was tested using an isolated
Redis instance on Vicky's computer.

A previously retrieved set of 20 real research papers
was published to `papers:retrieved`.

The ranked results were received through `papers:ranked`.

| Metric | Result |
|---|---|
| Input papers | 20 |
| Output papers | 20 |
| Unique relevance scores | 20 |
| Metadata preservation | Passed |
| Request correlation | Passed |
| Ranking order | Passed |
| Agreement with standalone ranking | Passed |

The test confirmed compatibility between the improved
ranking algorithm and the existing Redis communication
architecture.

## Known Limitations

- Ranking is limited to the candidates retrieved from arXiv.
- Semantic similarity and neural embeddings are not used.
- Citation counts and publication venues are not considered.
- Relevance scores are candidate-set dependent.
- Ranking parameters have not been optimized.
- Score ties may occur for other candidate sets.
- The relevance evaluation includes only three queries.
- Manual relevance judgments are subjective.
- Perfect baseline relevance scores prevent demonstrating
  further improvements in Precision@5 and NDCG@10.
- Complete distributed integration across both computers
  remains a separate development task.

## Conclusion

The BM25-style ranking implementation provides significantly
better relevance-score discrimination than the original
keyword-overlap algorithm on the evaluated candidate sets.

It maintains the measured ranking quality, introduces
minimal computational overhead, and preserves compatibility
with the existing distributed architecture.