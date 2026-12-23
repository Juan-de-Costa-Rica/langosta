"""The demo on the website: every address in its pages leads to a saved file."""
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from website import build


class Demo(unittest.TestCase):
    def test_every_address_is_saved(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch("langosta.refresher.log"):
            build.save_demo(Path(folder) / "demo")
            pages = list(Path(folder).rglob("*.html"))
            self.assertGreater(len(pages), 18)
            for page in pages:
                text = page.read_text()
                for address in re.findall(r'"(/demo/[^"\s]*)"', text):
                    self.assertTrue((Path(folder) / address.split("?")[0].strip("/")).exists(), f"{address} in {page}")
                self.assertNotRegex(text, r'"/(posts|assets|settings|img|preview)/', "an address outside the demo")
                self.assertNotIn("127.0.0.1", text)
                self.assertNotIn(build.PICTURE_HOST, text)


if __name__ == "__main__":
    unittest.main()
