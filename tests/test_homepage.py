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
        self.nav_links = []
        self.bio_links = []
        self.bio_text = []
        self.publications = []
        self.publication_text = []
        self.in_publications = False
        self.in_article = False
        self.in_bio = False
        self.in_nav = False
        self.current_link = None
        self.feed((ROOT / filename).read_text(encoding="utf-8"))
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.elements.append((tag, attrs))
        if tag == "nav":
            self.in_nav = True
        elif tag == "section":
            self.in_bio = attrs.get("id") == "about"
            self.in_publications = attrs.get("id") == "publications"
        elif tag == "article" and self.in_publications:
            self.in_article = True
            self.publications.append([])
            self.publication_text.append([])
        elif tag == "a":
            self.current_link = {
                "href": attrs.get("href", ""),
                "name": [attrs.get("aria-label", "")],
                "images": [],
            }
            if self.in_nav:
                self.nav_links.append(self.current_link)
            if self.in_bio:
                self.bio_links.append(self.current_link)
            if self.in_article:
                self.publications[-1].append(self.current_link["href"])
        elif tag in {"img", "svg"} and self.current_link:
            self.illustrated_links.add(self.current_link["href"])
            self.current_link["images"].append(attrs.get("src", ""))
            self.current_link["name"].append(attrs.get("alt", ""))

    def handle_endtag(self, tag):
        if tag == "a":
            self.current_link = None
        elif tag == "nav":
            self.in_nav = False
        elif tag == "section":
            self.in_bio = False
            self.in_publications = False
        elif tag == "article":
            self.in_article = False

    def handle_data(self, data):
        self.text.append(data)
        if self.in_article:
            self.publication_text[-1].append(data)
        if self.in_bio:
            self.bio_text.append(data)
        if self.current_link:
            self.current_link["name"].append(data)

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
    def test_homepage_ends_with_motto(self):
        text = "".join(Page("index.html").text).rstrip()
        self.assertTrue(text.endswith("Tech geeks will save the world."))

    def test_footer_map_and_contact_icons(self):
        page = Page("index.html")
        tags = [tag for tag, _ in page.elements]
        self.assertIn("footer", tags)
        footer_index = tags.index("footer")
        self.assertGreater(footer_index, max(i for i, tag in enumerate(tags) if tag == "article"))
        footer = page.elements[footer_index:]
        widget = [attrs.get("src") for tag, attrs in footer
                  if tag == "script" and attrs.get("id") == "mmvst_globe"]
        self.assertEqual(widget, ["https://mapmyvisitors.com/globe.js?d=zPcOSvZN-XP6KmAdpp5RfBqS2rrIULJnbqLile06Has"])
        links = {attrs.get("href", "").lower().rstrip("/"): attrs for tag, attrs in footer if tag == "a"}
        for href in ("mailto:liantian.shan@bristol.ac.uk", "https://github.com/slian22"):
            with self.subTest(href=href):
                self.assertIn(href, links)
                self.assertTrue(links[href].get("aria-label", "").strip(), "Icon link needs a name")
        self.assertFalse({"scholar.google.com", "x.com", "twitter.com"} &
                         {urlsplit(href).hostname for href in links})

    def test_news_preprints(self):
        page = Page("index.html")
        sections = page.values("section", "id")
        self.assertEqual([s for s in sections if s in {"about", "news", "publications"}],
                         ["about", "news", "publications"])
        entries = []
        in_news = False
        date = None
        for tag, attrs in page.elements:
            if tag == "section":
                in_news = attrs.get("id") == "news"
            elif in_news and tag == "time":
                date = attrs.get("datetime")
            elif in_news and tag == "a" and attrs.get("href") in PAPERS:
                entries.append((date, attrs["href"]))
        december = ("2026-12-02", "https://arxiv.org/abs/2612.02951")
        november = ("2026-11-27", "https://arxiv.org/abs/2611.38361")
        self.assertIn(december, entries)
        self.assertIn(november, entries)
        self.assertLess(entries.index(december), entries.index(november))

    def test_publication_order(self):
        papers = Page("index.html").publications
        self.assertGreaterEqual(len(papers), 2)
        self.assertIn("https://arxiv.org/abs/2611.38361", papers[0], "WorldEdge belongs first")
        self.assertIn("https://arxiv.org/abs/2612.02951", papers[-1], "v-Means belongs last")

    def test_v_means_code_link(self):
        papers = Page("index.html").publications
        code = "https://github.com/thevisgroup/v-Means"
        self.assertEqual([links for links in papers if code in links], [papers[-1]])

    def test_worldedge_equal_contribution(self):
        texts = [" ".join("".join(parts).split()) for parts in Page("index.html").publication_text]
        worldedge = next(text for text in texts if "WorldEdge:" in text)
        v_means = next(text for text in texts if "v-Means:" in text)
        self.assertRegex(worldedge, r"Liantian Shan\s*\*\s*,\s*Runyi Yang\s*\*")
        self.assertRegex(worldedge, r"\*\s*Equal contribution\.")
        self.assertNotIn("Equal contribution", v_means)
        self.assertNotRegex(v_means, r"Liantian Shan\s*\*")

    def test_current_bio_and_supervisors(self):
        page = Page("index.html")
        links = {link["href"]: "".join(link["name"]) for link in page.bio_links}
        self.assertIn("Mengyue Yang", links.get("https://ymy4323460.github.io/", ""))
        self.assertIn("Professor Dima Damen", links.get("https://dimadamen.github.io/", ""))
        bio = " ".join(" ".join(page.bio_text).lower().split())
        self.assertRegex(bio, r"first[- ]year")
        for term in ("phd", "jd", "intern", "programming", "medal"):
            self.assertIn(term, bio)
        self.assertIn("liantian shan", bio)
        description = [attrs["content"] for tag, attrs in page.elements
                       if tag == "meta" and attrs.get("name") == "description"]
        self.assertNotRegex(" ".join(page.bio_text + description).lower(), r"nottingham|clustering")

    def test_named_home_link_contains_world_mark(self):
        page = Page("index.html")
        home_images = {local_file(src) for link in page.nav_links
                       if link["href"] in {"/", "#about", "#top"} and "".join(link["name"]).strip()
                       for src in link["images"]}
        self.assertIn(ROOT / "assets/infinite-world.svg", home_images,
                      "Expected the world mark inside an accessible home link in the navigation")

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
        for tag, attribute in (("a", "href"), ("img", "src"), ("source", "srcset"),
                               ("link", "href"), ("script", "src")):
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
