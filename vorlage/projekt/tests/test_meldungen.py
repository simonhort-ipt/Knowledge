"""Fehler von Claude Code sollen sagen, was zu tun ist."""
import json, sys, unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "netz"))
import antworten


class Meldungen(unittest.TestCase):
    def test_gruende(self):
        g = lambda aus, fehler="": antworten.grund(SimpleNamespace(stdout=aus, stderr=fehler))
        self.assertIn("nicht angemeldet", g(json.dumps({"is_error": True, "result": "Not logged in · Please run /login", "usage": {"x": "y" * 900}})))
        self.assertIn("Kontingent", g("", "You've hit your usage limit"))
        self.assertEqual(g(json.dumps({"result": "Anderer Fehler"})), "Anderer Fehler")
        self.assertIn("Proxy", g(json.dumps({"is_error": True, "result": "API Error: Unable to connect (ECONNREFUSED)"})))
        self.assertEqual(g("", "kaputt"), "kaputt")


if __name__ == "__main__":
    unittest.main()
