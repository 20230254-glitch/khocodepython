import unittest

from scripts.download_open_images_subset import (
    CC_BY_2_LICENSE,
    load_metadata,
    manifest_record,
    select_candidates,
)


class OpenImagesDatasetTests(unittest.TestCase):
    def test_metadata_keeps_only_attributed_validation_rows(self) -> None:
        metadata = (
            "ImageID,Subset,OriginalLandingURL,License,Author,Title,OriginalURL\n"
            "b,validation,https://example.test/b,"
            f"{CC_BY_2_LICENSE},Author B,Title B,https://images.test/b.jpg\n"
            "a,validation,https://example.test/a,CC0,Author A,Title A,"
            "https://images.test/a.jpg\n"
            "c,train,https://example.test/c,"
            f"{CC_BY_2_LICENSE},Author C,Title C,https://images.test/c.jpg\n"
        )

        import io

        entries = load_metadata(io.StringIO(metadata))

        self.assertEqual([entry["ImageID"] for entry in entries], ["b"])

    def test_candidate_order_is_deterministic_for_seed(self) -> None:
        entries = [
            {"ImageID": str(index)}
            for index in range(20)
        ]

        first = select_candidates(entries, seed=17)
        second = select_candidates(entries, seed=17)
        other_seed = select_candidates(entries, seed=18)

        self.assertEqual(first, second)
        self.assertNotEqual(first, other_seed)

    def test_manifest_retains_original_attribution_and_license(self) -> None:
        entry = {
            "ImageID": "abc123",
            "OriginalLandingURL": "https://www.flickr.com/photos/user/1",
            "License": CC_BY_2_LICENSE,
            "Author": "Photo Author",
            "Title": "Sample",
            "OriginalURL": "https://farm.example/image.jpg",
        }

        record = manifest_record(entry)

        self.assertEqual(record["filename"], "abc123.jpg")
        self.assertEqual(record["source_url"], entry["OriginalLandingURL"])
        self.assertEqual(record["license"], CC_BY_2_LICENSE)
        self.assertIn("Author=Photo Author", record["notes"])
        self.assertIn("OriginalURL=https://farm.example/image.jpg", record["notes"])


if __name__ == "__main__":
    unittest.main()
