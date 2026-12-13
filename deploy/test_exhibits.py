"""Local checks only. No Docker or Kubernetes access."""

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from check import HOST, SLUG, check
from orbstack import guard_api, guard_hosts


class Publication(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.index = self.root / "catalogue/index.html"
        self.page = self.root / "rooms/a/index.html"
        self.index.parent.mkdir()
        self.page.parent.mkdir(parents=True)
        self.link = f'<a href="https://a.{HOST}/">Visit</a>'
        self.index.write_text(self.link)
        self.page.write_text('<h2 data-label="question">Why?</h2>'
                             '<time data-label="moment">Today</time>'
                             '<p data-label="omissions">No <b>clocks</b>.</p>')

    def test_publication(self):
        with redirect_stdout(StringIO()):
            self.assertEqual(set(check(self.root)), {HOST, "a." + HOST})
        self.page.unlink()
        with self.assertRaisesRegex(ValueError, "Missing"):
            check(self.root)

    def test_dns_label(self):
        for name in ["a", "hello", "r-2", "a" * 63]:
            self.assertIsNotNone(SLUG.fullmatch(name))
        for name in ["", "A", "-a", "a-", "a_b", "a.b", "a" * 64]:
            self.assertIsNone(SLUG.fullmatch(name))

    def test_missing_duplicate_and_phantom_invitations(self):
        for html in ["", self.link * 2, self.link + self.link.replace("a.", "b.")]:
            self.index.write_text(html)
            with self.assertRaisesRegex(ValueError, "Catalogue links"):
                check(self.root)

    def test_empty_label(self):
        self.page.write_text(self.page.read_text().replace("Today", " "))
        with self.assertRaisesRegex(ValueError, "moment"):
            check(self.root)

    def test_image_label_uses_alt_text(self):
        self.page.write_text(self.page.read_text().replace(
            '<time data-label="moment">Today</time>', '<img data-label="moment" alt="Today">'))
        with redirect_stdout(StringIO()):
            check(self.root)
        self.page.write_text(self.page.read_text().replace('alt="Today"', 'alt=""'))
        with self.assertRaisesRegex(ValueError, "moment"):
            check(self.root)

    def test_debris_and_symlinks(self):
        for name in [".DS_Store", "test_sim.js", "server.log", "README.md", "serve.sh"]:
            path = self.page.with_name(name)
            path.touch()
            with self.assertRaisesRegex(ValueError, "visitor file"):
                check(self.root)
            path.unlink()
        self.page.with_name("alias").symlink_to(self.index)
        with self.assertRaisesRegex(ValueError, "visitor file"):
            check(self.root)


class Guard(unittest.TestCase):
    def test_literal_loopback_https_only(self):
        guard_api("https://127.0.0.1:26443")
        guard_api("https://[::1]:6443")
        for url in ["http://127.0.0.1", "https://localhost", "https://192.0.2.1", ""]:
            with self.assertRaises(RuntimeError):
                guard_api(url)

    def test_no_foreign_claims(self):
        def ingress(host, namespace="other"):
            return {"metadata": {"namespace": namespace, "name": "exhibits"},
                    "spec": {"rules": [{"host": host}]}}

        guard_hosts([ingress("clipbook.k8s.orb.local"), ingress(HOST, "exhibits")])
        for host in [HOST, "*." + HOST, "hello." + HOST, "*.k8s.orb.local"]:
            with self.assertRaisesRegex(RuntimeError, "already claimed"):
                guard_hosts([ingress(host)])


if __name__ == "__main__":
    unittest.main()
