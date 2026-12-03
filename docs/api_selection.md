# Academic Paper API Selection

## Objective

The objective is to replace the dummy research papers currently returned by the Search Service with real research papers retrieved from an external academic API.

The selected API should provide paper titles, abstracts, authors, publication dates, identifiers, and links without requiring access to full-text documents.

## API Comparison

| API | Access | Format | Coverage | Abstracts | Citation Counts |
|---|---|---|---|---|---|
| arXiv | Free, no API key | Atom XML | Scientific preprints | Yes | No |
| Semantic Scholar | Free, limited access; API key recommended | JSON | Academic publications | When available | Yes |
| OpenAlex | Free, limited access | JSON | Scholarly publications | When available | Yes |
| Crossref | Free public access | JSON | Registered scholarly works | When available | When available |

## Selected API

arXiv was selected as the initial academic paper provider because it provides:

- Free access without API authentication.
- Research papers relevant to computer science and engineering.
- Paper titles, abstracts, authors, and submission dates.
- Unique paper identifiers.
- Links to abstract pages and PDF documents.
- Search capabilities using keywords and phrases.

Semantic Scholar, OpenAlex, and Crossref may be integrated in future extensions.

## API Configuration

Endpoint: `https://export.arxiv.org/api/query`

| Parameter | Initial Value |
|---|---|
| search_query | User search query |
| start | 0 |
| max_results | 20 |
| sortBy | relevance |
| sortOrder | descending |
| HTTP timeout | 30 seconds |
| Minimum request interval | 3 seconds |
| Simultaneous connections | 1 |

## Integration Architecture

The Search Service will retrieve research papers through a separate arXiv provider module.

The provider will retrieve and parse XML responses and convert the results into the common paper document structure.

The Search Service will publish the resulting paper list to the `papers:retrieved` Redis channel.

The Ranking and Summarization services will continue to process the papers independently.

## Connectivity Testing

A live API connectivity test was performed on December 2, 2026.

- Search query: `distributed systems`
- Requested results: 5
- Returned results: 5
- Total matching results reported by the API: 4,532

The following papers were successfully retrieved:

1. Representations of task assignments in distributed systems using Young tableaux and symmetric groups
2. What Distributed Systems Say: A Study of Seven Spark Application Logs
3. A Simulation Model for Evaluating Distributed Systems Dependability
4. Modular RADAR: An Immune System Inspired Search and Response Strategy for Distributed Systems
5. Distributed Systems in Fintech

The API connectivity and XML parsing tests passed successfully.

## Limitations

- arXiv primarily provides preprints, which are not necessarily peer-reviewed.
- Citation counts are not provided by the API.
- External API availability affects the Search Service.
- API requests must comply with arXiv rate limits across all project machines.
- Only paper metadata and abstracts will be retrieved. Full PDF documents will not be downloaded or redistributed.
- Additional academic APIs have been evaluated through their documentation but have not been tested or integrated.

## References

- [arXiv API Documentation](https://info.arxiv.org/help/api/user-manual.html)
- [arXiv API Terms of Use](https://info.arxiv.org/help/api/tou.html)
- [Semantic Scholar API](https://api.semanticscholar.org/api-docs/)
- [OpenAlex API](https://help.openalex.org/api/)
- [Crossref REST API](https://www.crossref.org/documentation/retrieve-metadata/rest-api/)