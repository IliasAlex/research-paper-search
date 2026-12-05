import unittest

from providers.paper_normalization import (
    normalize_text,
    normalize_doi,
    normalize_string_list,
    extract_version,
    deduplicate_papers
)


def make_paper(
    identifier,
    version=1,
    doi=None,
    title="Example Paper",
    updated="2024-01-01"
):
    """Create a synthetic paper for offline testing."""

    return {
        "id": f"arxiv:{identifier}",
        "source": "arxiv",
        "title": title,
        "abstract": "Example abstract.",
        "authors": ["Example Author"],
        "published": "2024-01-01",
        "updated": updated,
        "year": 2024,
        "url": (
            f"https://arxiv.org/abs/"
            f"{identifier}v{version}"
        ),
        "pdf_url": (
            f"https://arxiv.org/pdf/"
            f"{identifier}v{version}"
        ),
        "doi": doi,
        "categories": ["cs.DC"]
    }


class TestPaperNormalization(unittest.TestCase):

    def test_unicode_normalization(self):

        self.assertEqual(
            normalize_text("Cafe\u0301"),
            "Café"
        )

    def test_preserve_scientific_characters(self):

        self.assertEqual(
            normalize_text("α + β ≤ 10²"),
            "α + β ≤ 10²"
        )

    def test_whitespace_normalization(self):

        self.assertEqual(
            normalize_text("  Distributed \n Systems  "),
            "Distributed Systems"
        )

    def test_normalize_doi(self):

        self.assertEqual(
            normalize_doi("10.1109/COMPSAC.2006.98"),
            "10.1109/compsac.2006.98"
        )

    def test_doi_prefix(self):

        self.assertEqual(
            normalize_doi("DOI:10.1109/ABC"),
            "10.1109/abc"
        )

    def test_doi_url(self):

        self.assertEqual(
            normalize_doi(
                "https://doi.org/10.1109/ABC"
            ),
            "10.1109/abc"
        )

    def test_encoded_doi_url(self):

        self.assertEqual(
            normalize_doi(
                "https://doi.org/10.1109%2FABC"
            ),
            "10.1109/abc"
        )

    def test_invalid_doi(self):

        for value in [
            None,
            "",
            "invalid-doi",
            "https://example.com/10.1109/ABC"
        ]:

            with self.subTest(value=value):

                self.assertIsNone(
                    normalize_doi(value)
                )

    def test_normalize_string_list(self):

        values = [
            "  Author One  ",
            "Author Two",
            "Author One",
            "",
            "   ",
            None
        ]

        self.assertEqual(
            normalize_string_list(values),
            ["Author One", "Author Two"]
        )

    def test_extract_version(self):

        paper = make_paper(
            "2401.12345",
            version=12
        )

        self.assertEqual(
            extract_version(paper),
            12
        )

    def test_exact_duplicate(self):

        paper = make_paper("2401.12345")

        result = deduplicate_papers([
            paper,
            paper.copy()
        ])

        self.assertEqual(len(result), 1)

    def test_keep_latest_version(self):

        older = make_paper(
            "2401.12345",
            version=2
        )

        newer = make_paper(
            "2401.12345",
            version=10
        )

        result = deduplicate_papers([
            older,
            newer
        ])

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0], newer)

    def test_keep_latest_version_reverse_order(self):

        older = make_paper(
            "2401.12345",
            version=1
        )

        newer = make_paper(
            "2401.12345",
            version=3
        )

        result = deduplicate_papers([
            newer,
            older
        ])

        self.assertEqual(result, [newer])

    def test_duplicate_doi(self):

        first = make_paper(
            "2401.12345",
            doi="10.1109/ABC"
        )

        second = make_paper(
            "2402.12345",
            doi="https://doi.org/10.1109/abc"
        )

        result = deduplicate_papers([
            first,
            second
        ])

        self.assertEqual(result, [first])

    def test_missing_dois(self):

        first = make_paper("2401.12345")
        second = make_paper("2402.12345")

        result = deduplicate_papers([
            first,
            second
        ])

        self.assertEqual(len(result), 2)

    def test_same_title_different_papers(self):

        first = make_paper(
            "2401.12345",
            title="Distributed Systems"
        )

        second = make_paper(
            "2402.12345",
            title="Distributed Systems"
        )

        result = deduplicate_papers([
            first,
            second
        ])

        self.assertEqual(len(result), 2)

    def test_preserve_retrieval_order(self):

        first = make_paper(
            "2401.12345",
            version=1
        )

        second = make_paper("2402.12345")

        updated_first = make_paper(
            "2401.12345",
            version=3
        )

        third = make_paper("2403.12345")

        result = deduplicate_papers([
            first,
            second,
            updated_first,
            third
        ])

        self.assertEqual(
            result,
            [updated_first, second, third]
        )

    def test_missing_required_metadata(self):

        missing_id = make_paper("2401.12345")
        del missing_id["id"]

        missing_title = make_paper(
            "2402.12345",
            title=""
        )

        valid = make_paper("2403.12345")

        result = deduplicate_papers([
            missing_id,
            missing_title,
            valid
        ])

        self.assertEqual(result, [valid])

    def test_empty_input(self):

        self.assertEqual(
            deduplicate_papers([]),
            []
        )


if __name__ == "__main__":
    unittest.main()