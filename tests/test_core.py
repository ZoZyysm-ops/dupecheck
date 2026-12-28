import os
import tempfile
import unittest
from pathlib import Path

from dupecheck.core import scan_duplicates


class ScanDuplicatesTests(unittest.TestCase):
    def test_finds_content_duplicates_and_ignores_same_size_differences(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            first = root / "first.bin"
            nested = root / "nested"
            nested.mkdir()
            second = nested / "second.bin"
            different = root / "different.bin"
            first.write_bytes(b"identical bytes")
            second.write_bytes(b"identical bytes")
            different.write_bytes(b"different bytes")

            result = scan_duplicates(root)

            self.assertEqual(len(result.groups), 1)
            self.assertEqual(result.groups[0].size_bytes, len(b"identical bytes"))
            self.assertEqual(result.groups[0].paths, tuple(sorted((str(first), str(second)))))
            self.assertEqual(result.groups[0].reclaimable_bytes, len(b"identical bytes"))
            self.assertEqual(result.errors, ())

    def test_empty_files_are_duplicates(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "one").touch()
            (root / "two").touch()

            result = scan_duplicates(root)

            self.assertEqual(len(result.groups), 1)
            self.assertEqual(result.groups[0].size_bytes, 0)
            self.assertEqual(len(result.groups[0].paths), 2)

    def test_skips_symlinks_by_default(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            original = root / "original"
            link = root / "link"
            original.write_text("same", encoding="utf-8")
            try:
                link.symlink_to(original)
            except (NotImplementedError, OSError) as error:
                self.skipTest(f"symlinks are unavailable: {error}")

            result = scan_duplicates(root)

            self.assertEqual(result.groups, ())

    def test_follow_symlinks_terminates_on_directory_cycles(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            nested = root / "nested"
            nested.mkdir()
            (nested / "one").write_text("same", encoding="utf-8")
            (nested / "two").write_text("same", encoding="utf-8")
            try:
                (nested / "cycle").symlink_to(root, target_is_directory=True)
            except (NotImplementedError, OSError) as error:
                self.skipTest(f"directory symlinks are unavailable: {error}")

            result = scan_duplicates(root, follow_symlinks=True)

            self.assertEqual(len(result.groups), 1)
            self.assertEqual(result.errors, ())

    def test_deduplicates_hard_links(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            original = root / "original"
            linked = root / "hard-link"
            original.write_text("same", encoding="utf-8")
            try:
                os.link(original, linked)
            except OSError as error:
                self.skipTest(f"hard links are unavailable: {error}")

            result = scan_duplicates(root)

            self.assertEqual(result.groups, ())

    def test_rejects_non_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, "not a directory"):
                scan_duplicates(Path(directory) / "missing")


if __name__ == "__main__":
    unittest.main()
