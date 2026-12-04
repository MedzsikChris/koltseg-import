from fastapi.testclient import TestClient
import sqlite3
from contextlib import closing
from main import app, create_app


def test_health():
    response = TestClient(app).get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

def test_invalid_csv_leaves_database_empty(tmp_path):
    db_path = tmp_path / "test.db"
    csv_text = (
        "date,category,amount_huf\n"
        "2026-11-30,élelmiszer,1200\n"
        "2026-11-30,közlekedés,abc\n"
    )
    with TestClient(create_app(db_path)) as client:
        response = client.post(
            "/imports",
            content=csv_text.encode("utf-8"),
            headers={"Content-Type": "text/csv"},
        )
    assert response.status_code == 422
    assert "3. sor" in response.json()["detail"]
    with closing(sqlite3.connect(db_path)) as conn:
        assert conn.execute("SELECT COUNT(*) FROM imports").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM expenses").fetchone()[0] == 0

def test_import_summary_survives_app_restart(tmp_path):
    db_path = tmp_path / "test.db"
    csv_text = (
        "date,category,amount_huf\n"
        "2026-11-30,élelmiszer,1200\n"
        "2026-11-30,élelmiszer,800\n"
        "2026-11-30,közlekedés,450\n"
    )

    with TestClient(create_app(db_path)) as client:
        response = client.post(
            "/imports",
            content=csv_text.encode("utf-8"),
            headers={"Content-Type": "text/csv"},
        )
        assert response.status_code == 201
        assert response.json()["row_count"] == 3
        import_id = response.json()["id"]

    with TestClient(create_app(db_path)) as client:
        response = client.get(f"/imports/{import_id}/summary")

    assert response.status_code == 200
    assert response.json() == {
        "id": import_id,
        "totals_huf": {"élelmiszer": 2000, "közlekedés": 450},
    }

def test_summary_rejects_out_of_range_id(tmp_path):
    with TestClient(create_app(tmp_path / "test.db")) as client:
        response = client.get(f"/imports/{2**63}/summary")

    assert response.status_code == 422

def test_successful_import_updates_metrics(tmp_path):
    with TestClient(create_app(tmp_path / "test.db")) as client:
        response = client.post(
            "/imports",
            content=b"date,category,amount_huf\n2026-12-03,food,1200\n",
            headers={"Content-Type": "text/csv"},
        )
        assert response.status_code == 201

        metrics = client.get("/metrics")

    assert metrics.status_code == 200
    assert 'koltseg_import_requests_total{status="201"} 1.0' in metrics.text
    assert 'koltseg_import_duration_seconds_count{status="201"} 1.0' in metrics.text
