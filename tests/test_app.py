import tempfile
import unittest
from pathlib import Path

from app import create_app, normalize_mobile_phone, run_scraper
from models import Lead, SearchHistory, db


class FakeScraper:
    closed = False

    def __init__(self, headless=False):
        self.headless = headless

    def search_business(self, query):
        return True

    def scroll_results(self, max_results):
        return True

    def extract_data(self, max_results=None):
        return [
            {
                "nome": "Clínica Exemplo",
                "rating": "4.8",
                "phone": "(21) 99999-1234",
                "address": "Av. Atlântica, 100",
                "maps_link": "https://www.google.com/maps/place/exemplo",
                "site_url": "https://example.com",
                "raw_text": "instagram.com/clinica.exemplo",
            }
        ]

    def close(self):
        type(self).closed = True


class AppTestCase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        database = Path(self.temp_dir.name) / "test.db"
        self.app = create_app(
            {
                "TESTING": True,
                "WTF_CSRF_ENABLED": False,
                "SQLALCHEMY_DATABASE_URI": f"sqlite:///{database.as_posix()}",
            }
        )
        self.client = self.app.test_client()

    def tearDown(self):
        with self.app.app_context():
            db.session.remove()
            db.drop_all()
            db.session.remove()
            db.engine.dispose()
        self.temp_dir.cleanup()

    def create_search_with_lead(self):
        with self.app.app_context():
            search = SearchHistory(city="Rio de Janeiro", niche="Clínicas", status="Concluído")
            db.session.add(search)
            db.session.flush()
            db.session.add(
                Lead(
                    search_id=search.id,
                    name="Empresa Teste",
                    phone="(21) 99999-1234",
                    address="Rua Teste, 10",
                )
            )
            search.leads_count = 1
            db.session.commit()
            return search.id

    def test_dashboard_and_search_page(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/search").status_code, 200)

    def test_search_validation(self):
        response = self.client.post(
            "/search", data={"city": "Rio", "niche": "Dentistas", "limit": "invalido"}
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("limite numérico", response.get_data(as_text=True))

    def test_exports(self):
        search_id = self.create_search_with_lead()
        for extension in ("csv", "xlsx", "pdf"):
            response = self.client.get(f"/export/{extension}/{search_id}")
            self.assertEqual(response.status_code, 200, extension)
            self.assertGreater(len(response.data), 20, extension)

    def test_delete_cascades_to_leads(self):
        search_id = self.create_search_with_lead()
        response = self.client.post(
            "/delete_searches", data={"search_ids": str(search_id)}, follow_redirects=False
        )
        self.assertEqual(response.status_code, 302)
        with self.app.app_context():
            self.assertEqual(Lead.query.count(), 0)
            self.assertEqual(SearchHistory.query.count(), 0)

    def test_background_scraper_persists_lead_and_closes(self):
        with self.app.app_context():
            search = SearchHistory(city="Rio", niche="Clínicas")
            db.session.add(search)
            db.session.commit()
            search_id = search.id

        FakeScraper.closed = False
        run_scraper(self.app, search_id, "Rio", "Clínicas", 10, scraper_factory=FakeScraper)

        with self.app.app_context():
            search = db.session.get(SearchHistory, search_id)
            self.assertEqual(search.status, "Concluído")
            self.assertEqual(search.leads_count, 1)
            self.assertEqual(Lead.query.one().phone, "(21) 99999-1234")
        self.assertTrue(FakeScraper.closed)

    def test_mobile_phone_normalization(self):
        self.assertEqual(normalize_mobile_phone("+55 21 99999-1234"), "(21) 99999-1234")
        self.assertEqual(normalize_mobile_phone("(21) 3333-1234"), "")


if __name__ == "__main__":
    unittest.main()
