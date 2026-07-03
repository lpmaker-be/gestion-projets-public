#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tests automatises pour server.py (Gestionnaire de Projets).

Lancer avec :
    venv\\Scripts\\python.exe -m unittest test_server -v

Ces tests n'utilisent jamais data/ ni les fichiers reels du projet :
DATA_DIR / ARCHIVE_DIR / HIST_FILE / SETTINGS_FILE sont rediriges vers
un dossier temporaire pour chaque test qui en a besoin.
"""
import json
import shutil
import sys
import tempfile
import threading
import unittest
import http.client
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import server


# ============================================================
# safe_filename() - protection anti path-traversal
# ============================================================
class TestSafeFilename(unittest.TestCase):

    def test_nom_normal_inchange(self):
        self.assertEqual(server.safe_filename("photo.jpg"), "photo.jpg")

    def test_nom_avec_espaces_et_accents(self):
        self.assertEqual(server.safe_filename("plan d'assemblage été.stl"),
                          "plan d'assemblage été.stl")

    def test_traversal_unix(self):
        self.assertEqual(server.safe_filename("../../../etc/passwd"), "passwd")

    def test_traversal_windows(self):
        self.assertEqual(
            server.safe_filename("..\\..\\windows\\system32\\config"), "config")

    def test_traversal_mixte(self):
        self.assertEqual(server.safe_filename("a/b\\c/../d.txt"), "d.txt")

    def test_point_seul_rejete(self):
        self.assertIsNone(server.safe_filename("."))

    def test_point_point_seul_rejete(self):
        self.assertIsNone(server.safe_filename(".."))

    def test_vide_rejete(self):
        self.assertIsNone(server.safe_filename(""))

    def test_none_rejete(self):
        self.assertIsNone(server.safe_filename(None))

    def test_chemin_absolu_reduit_au_nom(self):
        self.assertEqual(server.safe_filename("/etc/shadow"), "shadow")
        self.assertEqual(server.safe_filename("C:\\Windows\\win.ini"), "win.ini")


# ============================================================
# proj_dirname() - sanitisation du nom de dossier projet
# ============================================================
class TestProjDirname(unittest.TestCase):

    def test_nom_normal(self):
        p = {"id": "abc123", "name": "Mon Projet"}
        self.assertEqual(server.proj_dirname(p), "Mon Projet")

    def test_caracteres_interdits_windows_supprimes(self):
        p = {"id": "abc123", "name": 'Test<>:"/\\|?*Name'}
        result = server.proj_dirname(p)
        for ch in '<>:"/\\|?*':
            self.assertNotIn(ch, result)

    def test_troncature_60_caracteres(self):
        p = {"id": "abc123", "name": "x" * 100}
        self.assertLessEqual(len(server.proj_dirname(p)), 60)

    def test_repli_sur_id_si_nom_vide_apres_nettoyage(self):
        p = {"id": "abc123", "name": "..."}
        self.assertEqual(server.proj_dirname(p), "abc123")

    def test_repli_sur_id_si_pas_de_nom(self):
        p = {"id": "abc123"}
        self.assertEqual(server.proj_dirname(p), "abc123")


# ============================================================
# read_json / write_json - lecture/ecriture avec gestion du BOM
# ============================================================
class TestJsonIO(unittest.TestCase):

    def setUp(self):
        self.tmpdir = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_lecture_avec_bom_utf8(self):
        f = self.tmpdir / "avec_bom.json"
        f.write_bytes(b'\xef\xbb\xbf{"a": 1}')
        self.assertEqual(server.read_json(f)["a"], 1)

    def test_lecture_sans_bom(self):
        f = self.tmpdir / "sans_bom.json"
        f.write_text('{"a": 2}', encoding='utf-8')
        self.assertEqual(server.read_json(f)["a"], 2)

    def test_ecriture_sans_bom(self):
        f = self.tmpdir / "sortie.json"
        server.write_json(f, {"cle": "valeur accentuée"})
        content = f.read_bytes()
        self.assertFalse(content.startswith(b'\xef\xbb\xbf'))
        self.assertEqual(json.loads(content.decode('utf-8'))["cle"], "valeur accentuée")


# ============================================================
# save_data / load_data - cycle complet, isole dans un dossier temporaire
# ============================================================
class TestDataRoundTrip(unittest.TestCase):

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self._orig_data_dir = server.DATA_DIR
        self._orig_archive_dir = server.ARCHIVE_DIR
        server.DATA_DIR = Path(self.tmpdir) / "data"
        server.ARCHIVE_DIR = Path(self.tmpdir) / "archives"

    def tearDown(self):
        server.DATA_DIR = self._orig_data_dir
        server.ARCHIVE_DIR = self._orig_archive_dir
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_sauvegarde_puis_lecture_projet(self):
        data = {
            "projects": [{"id": "p1", "name": "Projet Test", "status": "todo"}],
            "tasks": {"p1": [{"id": "t1", "name": "Tache 1", "done": False}]}
        }
        server.save_data(data)
        loaded = server.load_data()
        self.assertEqual(len(loaded["projects"]), 1)
        self.assertEqual(loaded["projects"][0]["name"], "Projet Test")
        self.assertEqual(len(loaded["tasks"]["p1"]), 1)
        self.assertEqual(loaded["tasks"]["p1"][0]["name"], "Tache 1")

    def test_dossier_orphelin_supprime_apres_suppression_projet(self):
        server.save_data({"projects": [{"id": "p1", "name": "A"}], "tasks": {"p1": []}})
        server.save_data({"projects": [], "tasks": {}})
        self.assertEqual(len(list(server.DATA_DIR.iterdir())), 0)

    def test_sous_dossiers_crees_pour_chaque_projet(self):
        server.save_data({"projects": [{"id": "p1", "name": "Projet"}], "tasks": {"p1": []}})
        pdir = server.DATA_DIR / "Projet"
        for sub in ["images", "stl", "cura", "docs"]:
            self.assertTrue((pdir / sub).is_dir())

    def test_renommage_dossier_si_nom_projet_change(self):
        server.save_data({"projects": [{"id": "p1", "name": "Ancien Nom"}], "tasks": {"p1": []}})
        server.save_data({"projects": [{"id": "p1", "name": "Nouveau Nom"}], "tasks": {"p1": []}})
        self.assertFalse((server.DATA_DIR / "Ancien Nom").exists())
        self.assertTrue((server.DATA_DIR / "Nouveau Nom").exists())


# ============================================================
# Tests d'integration HTTP - vrai serveur sur un port de test dedie
# ============================================================
class TestHttpServer(unittest.TestCase):
    """Verifie le CORS/Origin, la traversee de repertoire et les routes de base
    sur un vrai serveur HTTP, isole du port et des donnees reelles."""

    PORT = 18742  # different du port reel (8742) pour ne jamais interferer

    @classmethod
    def setUpClass(cls):
        cls.tmpdir = tempfile.mkdtemp()
        cls._orig_data_dir = server.DATA_DIR
        cls._orig_archive_dir = server.ARCHIVE_DIR
        cls._orig_allowed_origins = server.ALLOWED_ORIGINS
        server.DATA_DIR = Path(cls.tmpdir) / "data"
        server.ARCHIVE_DIR = Path(cls.tmpdir) / "archives"
        server.ALLOWED_ORIGINS = {f"http://127.0.0.1:{cls.PORT}", f"http://localhost:{cls.PORT}"}

        cls.httpd = server.http.server.HTTPServer(("127.0.0.1", cls.PORT), server.Handler)
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        server.DATA_DIR = cls._orig_data_dir
        server.ARCHIVE_DIR = cls._orig_archive_dir
        server.ALLOWED_ORIGINS = cls._orig_allowed_origins
        shutil.rmtree(cls.tmpdir, ignore_errors=True)

    def _conn(self):
        return http.client.HTTPConnection("127.0.0.1", self.PORT, timeout=5)

    def test_route_version_ok(self):
        conn = self._conn()
        conn.request("GET", "/api/version")
        r = conn.getresponse()
        self.assertEqual(r.status, 200)
        self.assertIn("version", json.loads(r.read()))
        conn.close()

    def test_cors_bloque_origine_non_autorisee(self):
        conn = self._conn()
        conn.request("GET", "/api/data", headers={"Origin": "http://site-malveillant.com"})
        r = conn.getresponse()
        self.assertEqual(r.status, 403)
        conn.close()

    def test_cors_autorise_origine_legitime(self):
        conn = self._conn()
        conn.request("GET", "/api/data",
                     headers={"Origin": f"http://127.0.0.1:{self.PORT}"})
        r = conn.getresponse()
        self.assertEqual(r.status, 200)
        conn.close()

    def test_cors_autorise_absence_origin(self):
        # Requete sans en-tete Origin (ex: outil en ligne de commande) -> autorisee
        conn = self._conn()
        conn.request("GET", "/api/data")
        r = conn.getresponse()
        self.assertEqual(r.status, 200)
        conn.close()

    def test_post_bloque_origine_non_autorisee(self):
        conn = self._conn()
        body = json.dumps({"id": "x", "name": "y"})
        conn.request("POST", "/api/projects", body=body,
                     headers={"Origin": "http://site-malveillant.com",
                              "Content-Type": "application/json"})
        r = conn.getresponse()
        self.assertEqual(r.status, 403)
        conn.close()

    def test_files_get_rejette_dossier_hors_liste_blanche(self):
        conn = self._conn()
        conn.request("GET", "/api/files/get?projId=x&dir=../../etc&file=passwd")
        r = conn.getresponse()
        self.assertEqual(r.status, 404)
        conn.close()

    def test_creation_et_suppression_projet_via_api(self):
        conn = self._conn()
        body = json.dumps({"id": "test-proj-1", "name": "Projet API Test"})
        conn.request("POST", "/api/projects", body=body,
                     headers={"Content-Type": "application/json"})
        r = conn.getresponse()
        self.assertEqual(r.status, 200)
        r.read()
        conn.close()

        conn = self._conn()
        conn.request("GET", "/api/data")
        r = conn.getresponse()
        data = json.loads(r.read())
        conn.close()
        self.assertTrue(any(p["id"] == "test-proj-1" for p in data["projects"]))

        conn = self._conn()
        conn.request("DELETE", "/api/projects?id=test-proj-1")
        r = conn.getresponse()
        self.assertEqual(r.status, 200)
        r.read()
        conn.close()

        conn = self._conn()
        conn.request("GET", "/api/data")
        r = conn.getresponse()
        data = json.loads(r.read())
        conn.close()
        self.assertFalse(any(p["id"] == "test-proj-1" for p in data["projects"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
