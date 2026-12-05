import copy
import unittest

from ranking.bm25 import (
    tokenize,
    calculate_idf,
    rank_papers
)


def make_paper(identifier, title, abstract=""):

    return {
        "id": identifier,
        "source": "arxiv",
        "title": title,
        "abstract": abstract,
        "authors": ["Example Author"],
        "year": 2024,
        "doi": None,
        "categories": ["cs.DC"]
    }


class TestBM25Ranking(unittest.TestCase):

    def test_tokenization(self):

        self.assertEqual(
            tokenize("Distributed SYSTEMS!"),
            ["distributed", "systems"]
        )

    def test_empty_paper_list(self):

        self.assertEqual(
            rank_papers("distributed systems", []),
            []
        )

    def test_empty_query(self):

        papers = [
            make_paper(
                "paper-001",
                "Distributed Systems"
            )
        ]

        result = rank_papers("", papers)

        self.assertEqual(
            result[0]["relevance_score"],
            0.0
        )

    def test_no_keyword_match(self):

        papers = [
            make_paper(
                "paper-001",
                "Image Processing",
                "Image enhancement methods."
            )
        ]

        result = rank_papers(
            "distributed systems",
            papers
        )

        self.assertEqual(
            result[0]["relevance_score"],
            0.0
        )

    def test_relevant_paper_ranked_first(self):

        papers = [
            make_paper(
                "unrelated",
                "Image Processing",
                "Image enhancement methods."
            ),
            make_paper(
                "relevant",
                "Distributed Systems",
                "Distributed systems communication."
            )
        ]

        result = rank_papers(
            "distributed systems",
            papers
        )

        self.assertEqual(
            result[0]["id"],
            "relevant"
        )

    def test_title_weighting(self):

        papers = [
            make_paper(
                "abstract-match",
                "Computer Networks",
                "Distributed Systems"
            ),
            make_paper(
                "title-match",
                "Distributed Systems",
                "Computer Networks"
            )
        ]

        result = rank_papers(
            "distributed systems",
            papers
        )

        self.assertEqual(
            result[0]["id"],
            "title-match"
        )

    def test_term_frequency(self):

        papers = [
            make_paper(
                "low-frequency",
                "Distributed Systems",
                "Distributed systems use network protocols."
            ),
            make_paper(
                "high-frequency",
                "Distributed Systems",
                "Distributed systems use distributed systems."
            )
        ]

        result = rank_papers(
            "distributed systems",
            papers
        )

        self.assertEqual(
            result[0]["id"],
            "high-frequency"
        )

        self.assertGreater(
            result[0]["relevance_score"],
            result[1]["relevance_score"]
        )

    def test_length_normalization(self):

        papers = [
            make_paper(
                "long",
                "Research Paper",
                "Distributed systems " + "example " * 50
            ),
            make_paper(
                "short",
                "Research Paper",
                "Distributed systems"
            )
        ]

        result = rank_papers(
            "distributed systems",
            papers
        )

        self.assertEqual(
            result[0]["id"],
            "short"
        )

    def test_inverse_document_frequency(self):

        documents = [
            {"distributed", "consensus"},
            {"distributed", "networks"},
            {"distributed", "storage"}
        ]

        idf = calculate_idf(
            ["distributed", "consensus"],
            documents
        )

        self.assertGreater(
            idf["consensus"],
            idf["distributed"]
        )

    def test_missing_abstract(self):

        papers = [
            {
                "id": "paper-001",
                "title": "Distributed Systems"
            }
        ]

        result = rank_papers(
            "distributed systems",
            papers
        )

        self.assertGreater(
            result[0]["relevance_score"],
            0.0
        )

    def test_score_bounds(self):

        papers = [
            make_paper(
                "paper-001",
                "Distributed Systems",
                "distributed systems " * 100
            ),
            make_paper(
                "paper-002",
                "Computer Networks"
            )
        ]

        result = rank_papers(
            "distributed systems",
            papers
        )

        for paper in result:

            self.assertGreaterEqual(
                paper["relevance_score"],
                0.0
            )

            self.assertLessEqual(
                paper["relevance_score"],
                1.0
            )

    def test_preserve_metadata(self):

        paper = make_paper(
            "paper-001",
            "Distributed Systems"
        )

        result = rank_papers(
            "distributed systems",
            [paper]
        )

        for key, value in paper.items():

            self.assertEqual(
                result[0][key],
                value
            )

    def test_input_not_modified(self):

        papers = [
            make_paper(
                "paper-001",
                "Distributed Systems"
            )
        ]

        original = copy.deepcopy(papers)

        rank_papers(
            "distributed systems",
            papers
        )

        self.assertEqual(papers, original)

    def test_stable_order_for_ties(self):

        papers = [
            make_paper(
                "paper-002",
                "Distributed Systems"
            ),
            make_paper(
                "paper-001",
                "Distributed Systems"
            )
        ]

        result = rank_papers(
            "distributed systems",
            papers
        )

        self.assertEqual(
            [paper["id"] for paper in result],
            ["paper-002", "paper-001"]
        )

    def test_repeated_query_terms(self):

        papers = [
            make_paper(
                "paper-001",
                "Distributed Systems"
            )
        ]

        first = rank_papers(
            "distributed systems",
            papers
        )

        second = rank_papers(
            "distributed distributed systems",
            papers
        )

        self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()
