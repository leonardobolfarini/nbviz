import unittest

import polars as pl

from nbviz_scientometric_tools.analysis import merge_and_process
from nbviz_scientometric_tools.openalex import format_openalex_response


class DeduplicationTest(unittest.TestCase):
    def test_doi_and_title_year_type_and_missing_fields(self):
        rows = [
            ("Study", "2020", "article", "10/a", "scopus"),
            ("Other", "2021", "review", "https://doi.org/10/a", "wos"),
            ("STUDY", "2020", "Article", None, "wos"),
            ("Study", "2020", "review", None, "openalex"),
            ("Study", "2020", None, None, "wos"),
            ("Study", "2020", None, None, "scopus"),
            ("Conference", "2020", "proceedings paper", None, "wos"),
            ("Conference", "2020", "conference paper", None, "scopus"),
        ]
        frame = pl.DataFrame(rows, schema=["Title", "Year", "Document Type", "DOI", "_database"], orient="row")
        kept, removed, venn = merge_and_process([frame], ["Title", "Year", "Document Type"])
        self.assertEqual(kept.height, 5)
        self.assertEqual(removed.height, 3)
        self.assertEqual(venn["count"].sum(), 5)
        self.assertEqual(kept.filter(pl.col("Title") == "Study").height, 4)
        self.assertNotIn("_normalized_type", kept.columns)

    def test_openalex_type_is_preserved(self):
        self.assertEqual(format_openalex_response({"type": "article"})["Type"], "article")


if __name__ == "__main__":
    unittest.main()
