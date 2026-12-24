import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import shelf


class ShelfTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root / "_site"

    def write(self, name, text):
        file = self.root / name
        file.write_text(text)
        return file

    def test_web_page_is_published_unchanged(self):
        text = "<title>My &amp; Page</title><p>hi"
        file = self.write("x.html", text)
        self.assertEqual(shelf.guess_title(file), "My & Page")
        shelf.save(self.root, file, "My & Page")
        shelf.build(self.root, self.out)
        self.assertEqual((self.out / "my-page/index.html").read_text(), text)
        self.assertIn('href="my-page/">My &amp; Page<', (self.out / "index.html").read_text())

    def test_text_is_escaped(self):
        shelf.save(self.root, self.write("n.md", "<script>bad()</script>"), "Notes")
        shelf.build(self.root, self.out)
        self.assertNotIn("<script>", (self.out / "notes/index.html").read_text())

    def test_image_links_to_the_file(self):
        shelf.save(self.root, self.write("a.PNG", "fake"), "Pic")
        shelf.build(self.root, self.out)
        self.assertTrue((self.out / "pic/content.png").exists())
        self.assertIn('href="pic/content.png"', (self.out / "index.html").read_text())

    def test_same_title_replaces_and_keeps_date(self):
        folder = shelf.save(self.root, self.write("a.txt", "old"), "Same")
        meta = folder / "meta.json"
        meta.write_text(meta.read_text().replace(shelf.load(self.root)[0]["added"], "2020-01-01"))
        shelf.save(self.root, self.write("b.html", "new"), "Same")
        self.assertEqual([(i["added"], i["file"]) for i in shelf.load(self.root)],
                         [("2020-01-01", "content.html")])

    def test_empty_shelf_builds(self):
        self.assertEqual(shelf.build(self.root, self.out), 0)

    def test_private_content_is_found(self):
        file = self.write("s.txt", "ghp_" + "a" * 36 + " Me@Example.com")
        self.assertEqual(shelf.find_private(file, "me@example.com"),
                         ["a GitHub token", "your email address"])
        self.assertEqual(shelf.find_private(self.write("ok.txt", "hello"), "me@example.com"), [])


if __name__ == "__main__":
    unittest.main()
