import math
import re

from collections import Counter


TITLE_WEIGHT = 0.65
ABSTRACT_WEIGHT = 0.35

K1 = 1.2
B = 0.75


def tokenize(text):
    """Convert text into case-insensitive tokens."""

    return re.findall(
        r"\w+",
        (text or "").casefold()
    )


def calculate_idf(query_terms, documents):
    """Calculate IDF for each unique query term."""

    number_of_documents = len(documents)
    idf = {}

    for term in query_terms:

        document_frequency = sum(
            term in document
            for document in documents
        )

        idf[term] = math.log1p(
            (
                number_of_documents
                - document_frequency
                + 0.5
            )
            / (
                document_frequency + 0.5
            )
        )

    return idf


def calculate_field_score(
    query_terms,
    term_frequencies,
    document_length,
    average_length,
    idf
):
    """Calculate a normalized BM25-style field score."""

    if not query_terms or document_length == 0:
        return 0.0

    average_length = max(average_length, 1e-12)

    length_normalization = K1 * (
        1 - B
        + B * document_length / average_length
    )

    score = 0.0

    for term in query_terms:

        frequency = term_frequencies.get(term, 0)

        if frequency == 0:
            continue

        contribution = frequency / (
            frequency + length_normalization
        )

        score += idf[term] * contribution

    maximum_score = sum(idf.values())

    if maximum_score == 0:
        return 0.0

    return score / maximum_score


def rank_papers(query, papers):
    """Rank papers using title and abstract relevance."""

    if not papers:
        return []

    query_terms = list(dict.fromkeys(tokenize(query)))

    title_tokens = [
        tokenize(paper.get("title", ""))
        for paper in papers
    ]

    abstract_tokens = [
        tokenize(paper.get("abstract", ""))
        for paper in papers
    ]

    documents = [
        set(title) | set(abstract)
        for title, abstract in zip(
            title_tokens,
            abstract_tokens
        )
    ]

    idf = calculate_idf(query_terms, documents)

    average_title_length = (
        sum(len(tokens) for tokens in title_tokens)
        / len(papers)
    )

    average_abstract_length = (
        sum(len(tokens) for tokens in abstract_tokens)
        / len(papers)
    )

    scored_papers = []

    for index, paper in enumerate(papers):

        title_score = calculate_field_score(
            query_terms,
            Counter(title_tokens[index]),
            len(title_tokens[index]),
            average_title_length,
            idf
        )

        abstract_score = calculate_field_score(
            query_terms,
            Counter(abstract_tokens[index]),
            len(abstract_tokens[index]),
            average_abstract_length,
            idf
        )

        score = (
            TITLE_WEIGHT * title_score
            + ABSTRACT_WEIGHT * abstract_score
        )

        score = max(0.0, min(1.0, score))

        ranked_paper = paper.copy()

        ranked_paper["relevance_score"] = round(
            score,
            4
        )

        scored_papers.append(
            (score, ranked_paper)
        )

    scored_papers.sort(
        key=lambda item: item[0],
        reverse=True
    )

    return [
        paper
        for _, paper in scored_papers
    ]
