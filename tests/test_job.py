import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from agent.tools import search_offers
from collectors.base import JobOffer
from demo import examples
from matching.scorer import mentions, rank
from processing.filters import _extract_min_experience_years, passes_hard_filters
from processing.recency import is_recent_france_travail, is_recent_indeed_text
from storage import db


class Filters(unittest.TestCase):
    def test_minimum(self):
        for s, n in [
            ("trois ans d’expérience", 3),
            ("0 à 2 ans", 0),
            ("4+ years of experience", 4),
            ("Société de 20 ans. Expérience souhaitée", None),
            ("expérience requise : 5 ans", 5),
        ]:
            self.assertEqual(_extract_min_experience_years(s), n)

    def test_stage(self):
        self.assertTrue(
            passes_hard_filters(
                dict(
                    typeContrat="CDI",
                    intitule="Junior",
                    description="Stage apprécié, accompagné par un manager.",
                )
            )
        )
        self.assertFalse(
            passes_hard_filters(dict(typeContrat="CDI", intitule="Stage data"))
        )

    def test_experience(self):
        self.assertFalse(
            passes_hard_filters(
                dict(
                    typeContrat="CDD",
                    intitule="Junior",
                    description="5 ans d'expérience",
                )
            )
        )

    def test_dates(self):
        self.assertFalse(is_recent_france_travail("2099-01-01T00:00:00Z"))
        self.assertFalse(is_recent_france_travail("2020-01-01"))
        self.assertTrue(is_recent_indeed_text("il y a 5 minutes"))

    def test_skills(self):
        self.assertFalse(mentions("Power", "R"))
        self.assertTrue(mentions("Python, R.", "R"))


class Ranking(unittest.TestCase):
    def test_top(self):
        for k, i in zip(["science", "engineering", "analytics"], ["1", "2", "3"]):
            rows = rank(examples(), k)
            self.assertEqual(rows[0]["id"], i)
            self.assertTrue(all(0 <= r["score"] <= 1 for r in rows))

    def test_stable(self):
        self.assertEqual(rank(examples()), rank(examples()[::-1]))
        self.assertEqual(rank([]), [])

    def test_search(self):
        self.assertEqual(
            len(search_offers(rank(examples()), location="pâris", limit=1)), 1
        )
        self.assertEqual(search_offers(rank(examples()), keyword="%"), [])


class Database(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p = patch.object(db, "DB_PATH", Path(tmp.name) / "test.db")
        p.start()
        self.addCleanup(p.stop)
        db.init_db()
        self.o = JobOffer("1", "Dev", "A", "SQL", "", "Paris", "test")

    def test_update(self):
        self.assertEqual(db.save_offers([self.o, self.o]), 1)
        db.set_status("1", "Favori")
        self.o.description = "Python"
        self.assertEqual(db.save_offers([self.o]), 0)
        r = db.get_all_offers()[0]
        self.assertEqual((r["feedback"], r["description"]), ("Favori", "Python"))

    def test_cleanup(self):
        db.save_offers([self.o])
        self.assertEqual(db.delete_old_offers("other", -1), 0)
        db.set_status("1", "Favori")
        self.assertEqual(db.delete_old_offers("test", -1), 0)

    def test_source_failure(self):
        import main

        with patch.object(main, "collect", side_effect=[TimeoutError(), [[self.o]]]):
            main.run(["a", "test"])
        self.assertEqual(len(db.get_all_offers()), 1)


class Interface(unittest.TestCase):
    def test_demo(self):
        from streamlit.testing.v1 import AppTest

        app = AppTest.from_file(
            str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=20
        ).run()
        self.assertFalse(app.exception)
        self.assertEqual(app.metric[0].value, "12 / 12")
        app.sidebar.text_input[0].input("Orbite").run()
        self.assertEqual(app.metric[0].value, "1 / 12")
        app.selectbox[0].select("Favori").run()
        self.assertEqual(app.metric[2].value, "1")
