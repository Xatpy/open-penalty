"""Whose photo it is and whether it may be published, on small made-up cases (no network, no cache)."""
import tempfile
import unittest
from pathlib import Path

from pipeline import photos
from pipeline.sources import digest

SEASONS = {"p": {("Girona", 2018), ("Girona", 2019)}}
LABELS = {"Girona": "Girona FC", "Milan": "AC Milan"}


def cand(qid="Q1", names=("Juan Pérez",), stints=(("Girona", "2017", "2020"),), birth="unknown", categories=()):
    return {"id": qid, "names": list(names), "stints": [list(s) for s in stints], "birth": birth,
            "categories": list(categories), "image": "x.jpg"}


def chosen(*cands, name="Juan Pérez", seasons=SEASONS):
    got = photos.decide({"p": name}, seasons, {"p": list(cands)}, LABELS).get("p")
    return got and (got[0]["id"], got[1])


class WhoIsIt(unittest.TestCase):
    def test_name_alone_is_never_enough(self):
        self.assertIsNone(chosen(cand(stints=())))
        self.assertIsNone(chosen(cand(stints=[("Girona", "2005", "2009")])))   # same club, another time
        self.assertIsNone(chosen(cand(names=["Pedro Gómez"])))                 # same club and time, another name

    def test_basis_by_evidence(self):
        for basis, args, name in (
            ("name_club_season", {}, "Juan Pérez"),
            ("name_club_season", {"names": ["Perez Juan"]}, "Juan Pérez"),     # order and accents do not matter
            ("squad_name", {}, "J. Pérez"),
            ("squad_name", {}, "Pérez"),
            ("name_club", {"stints": [("Girona", "", "")]}, "Juan Pérez"),
            ("name_club_category", {"stints": (), "categories": ["Girona FC players"]}, "Juan Pérez"),
            ("birth_date", {"stints": (), "birth": "same"}, "J. Pérez"),
        ):
            with self.subTest(basis=basis, name=name):
                self.assertEqual(chosen(cand(**args), name=name), ("Q1", basis))

    def test_weak_evidence_needs_the_full_name(self):
        self.assertIsNone(chosen(cand(stints=[("Girona", "", "")]), name="Pérez"))
        self.assertIsNone(chosen(cand(stints=(), categories=["Girona FC players"]), name="Pérez"))

    def test_another_birth_date_is_another_person(self):
        self.assertIsNone(chosen(cand(birth="differs")))
        self.assertIsNone(chosen(cand(birth="same", names=["Pedro Gómez"])))
        self.assertEqual(chosen(cand(birth="same_year")), ("Q1", "name_club_season"))  # typo in the day or month

    def test_ties_leave_no_photo(self):
        self.assertIsNone(chosen(cand("Q1"), cand("Q2")))
        self.assertEqual(chosen(cand("Q1", stints=[("Girona", "2019", "2020")]), cand("Q2", stints=[("Girona", "2020", "")])),
                         ("Q1", "name_club_season"))                           # Q1 covers both seasons, Q2 one
        self.assertEqual(chosen(cand("Q1"), cand("Q2", birth="same")), ("Q2", "birth_date"))

    def test_a_shared_last_word_loses_to_the_whole_name(self):
        # Luiz Júnior and Bayéré Junior Loué were born on the same day
        self.assertEqual(chosen(cand("Q1", birth="same", names=["Luiz Júnior"], stints=()),
                                cand("Q2", birth="same", names=["Bayéré Junior Loué"], stints=()), name="Luiz Júnior"),
                         ("Q1", "birth_date"))

    def test_one_wikidata_person_is_not_at_two_clubs_at_once(self):
        # Júlio César of Inter and Júlio César of Granada, 2011/12: a source gave both the same birth date
        inter = [("Milan", "2005", "2012")]
        people = {"a": "Júlio César", "b": "Júlio César"}
        seasons = {"a": {("Milan", 2011)}, "b": {("Girona", 2011)}}
        cands = {"a": [cand(names=["Júlio César"], stints=inter)], "b": [cand(names=["Júlio César"], stints=inter, birth="same")]}
        self.assertEqual(set(photos.decide(people, seasons, cands, LABELS)), {"a"})

    def test_similar_clubs_are_not_the_same_club(self):
        for category in ("Inter Milan players", "AC Milan (women) players", "Expatriate footballers in Milan"):
            with self.subTest(category=category):
                self.assertIsNone(chosen(cand(stints=(), categories=[category]), seasons={"p": {("Milan", 2018)}}))
        self.assertNotEqual(photos.category_club("Bilbao Athletic footballers"), photos.club_core("Athletic Bilbao"))


class MayItBePublished(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.thumbs = Path(tmp.name)
        (self.thumbs / "Q1.jpg").write_bytes(b"jpg")
        self.row = {"person_id": "p", "name": "Juan Pérez", "wikidata_id": "Q1", "basis": "birth_date", "commons_file": "x.jpg",
                    "author": "Ana", "license": "CC BY-SA 4.0", "license_url": "", "year": "",
                    "source_url": "https://commons.wikimedia.org/wiki/File:x.jpg", "thumb": "Q1.jpg", "width": "250",
                    "height": "300", "sha256": digest(self.thumbs / "Q1.jpg")}

    def problems(self, review=(), **changes):
        return photos.photo_problems([{**self.row, **changes}], self.thumbs, list(review))

    def test_good_photo(self):
        self.assertEqual(self.problems(), [])

    def test_each_defect_is_reported(self):
        for changes in ({"author": " "}, {"license": "CC BY-NC 4.0"}, {"license": "CC BY-ND 2.0"}, {"license": "GFDL"}, {"license": ""},
                        {"source_url": "https://example.com/x.jpg"}, {"sha256": "0" * 64}, {"thumb": "../Q1.jpg"}, {"basis": "de memoria"}):
            with self.subTest(changes=changes):
                self.assertTrue(self.problems(**changes))

    def test_withdrawn_or_orphan_photos_are_reported(self):
        self.assertTrue(self.problems(review=[{"person_id": "p"}]))
        (self.thumbs / "Q2.jpg").write_bytes(b"otra")
        self.assertEqual(self.problems(), ["miniatura sin ficha: Q2.jpg"])


if __name__ == "__main__":
    unittest.main()
