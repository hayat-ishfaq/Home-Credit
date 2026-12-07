import unittest

from fastapi.testclient import TestClient

from backend.app.main import app


class HealthEndpointTests(unittest.TestCase):
    def test_health_endpoint_returns_available_status(self):
        with TestClient(app) as client:
            response = client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {"status": "ok", "service": "creditlens-api"},
        )


if __name__ == "__main__":
    unittest.main()
