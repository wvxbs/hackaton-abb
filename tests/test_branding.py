import json
import tempfile
import unittest
from pathlib import Path

from backend.branding import load_branding, reference_path


class BrandingTests(unittest.TestCase):
    def test_reads_only_declared_existing_images(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory) / "test-plant"
            folder.mkdir()
            image = folder / "layout.png"
            image.write_bytes(b"\x89PNG\r\n\x1a\n")
            (folder / "brand.json").write_text(json.dumps({
                "palette": {"brand": "#123456", "accent": "#abcdef"},
                "references": [{"file": "layout.png", "role": "layout", "notes": "Use two columns"}],
            }))
            brief = load_branding("Test Plant", Path(directory))
            self.assertTrue(brief["configured"])
            self.assertEqual(brief["references"][0]["file"], "layout.png")
            with self.assertRaises(ValueError):
                reference_path(folder, "../outside.png")
            image.unlink()
            with self.assertRaises(ValueError):
                load_branding("Test Plant", Path(directory))


if __name__ == "__main__":
    unittest.main()
