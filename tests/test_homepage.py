from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit
import unittest


ROOT = Path(__file__).resolve().parents[1]
SITE = "https://slian22.github.io"
PAPERS = {f"https://arxiv.org/abs/{paper}" for paper in ("2612.02951", "2611.38361")}


class Page(HTMLParser):
    def __init__(self, filename):
        super().__init__()
        self.elements = []
        self.text = []
        self.illustrated_links = set()
        self.current_link = None
        self.feed((ROOT / filename).read_text(encoding="utf-8"))
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.elements.append((tag, attrs))
        if tag == "a":
            self.current_link = attrs.get("href")
        elif tag in {"img", "svg"} and self.current_link:
            self.illustrated_links.add(self.current_link)

    def handle_endtag(self, tag):
        if tag == "a":
            self.current_link = None

    def handle_data(self, data):
        self.text.append(data)

    def values(self, tag, attribute):
        return [attrs[attribute] for name, attrs in self.elements
                if name == tag and attrs.get(attribute)]


def local_file(link, page="/"):
    url = urlsplit(urljoin(SITE + page, link))
    if url.scheme not in {"http", "https"} or url.netloc.lower() != "slian22.github.io":
        return None
    path = ROOT / unquote(url.path).lstrip("/")
    return path / "index.html" if url.path.endswith("/") else path


class HomepageTests(unittest.TestCase):
    def test_github_icon_links_to_profile(self):
        page = Page("index.html")
        self.assertIn("https://github.com/slian22",
                      {url.rstrip("/").lower() for url in page.illustrated_links})

    def test_worldedge_summary(self):
        page = Page("index.html")
        summary = ("WorldEdge expands persistent 3D worlds through task generation and scene "
                   "construction, adding connected rooms and interactive objects while preserving "
                   "existing geometry, object identities, and interaction states.")
        self.assertIn(summary, " ".join("".join(page.text).split()))

    def test_resolves_page_relative_and_root_relative_assets(self):
        for link in ("../assets/photo.jpg", "/assets/photo.jpg?v=1"):
            self.assertEqual(local_file(link, "/about/"), ROOT / "assets/photo.jpg")
        self.assertIsNone(local_file("https://arxiv.org/abs/2612.02951"))

    def test_homepage_publications_and_images(self):
        page = Page("index.html")
        self.assertTrue(PAPERS.issubset(page.values("a", "href")))
        images = {attrs["src"] for tag, attrs in page.elements
                  if tag == "img" and attrs.get("src") and attrs.get("alt", "").strip()
                  and local_file(attrs["src"]) is not None}
        self.assertGreaterEqual(len(images), 3, "Expected a portrait and two pipeline figures")
        self.assertFalse(any("00717e4da35ee8cc9a5296d5da80b3e" in src for src in images))
        for tag, attribute in (("a", "href"), ("img", "src"), ("link", "href"), ("script", "src")):
            for link in page.values(tag, attribute):
                path = local_file(link)
                if path is not None:
                    with self.subTest(link=link):
                        self.assertTrue(path.is_file(), f"Missing local target {link}")

    def test_existing_about_url_leads_to_homepage(self):
        page = Page("about/index.html")
        links = page.values("a", "href")
        targets = {local_file(link, "/about/") for link in links}
        self.assertTrue(ROOT / "index.html" in targets or PAPERS.issubset(links))


if __name__ == "__main__":
    unittest.main()
