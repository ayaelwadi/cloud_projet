import uuid

import psycopg
import pytest

from app import create_app, db


@pytest.fixture
def client():
    db.initialiser()
    with db.connexion() as conn:
        conn.execute("TRUNCATE tasks")
    return create_app().test_client()


def test_accueil_et_entetes(client):
    reponse = client.get("/")
    assert reponse.status_code == 200
    assert "default-src 'self'" in reponse.headers["Content-Security-Policy"]
    assert reponse.headers["X-Content-Type-Options"] == "nosniff"


def test_health(client):
    assert client.get("/health").get_json() == {"status": "ok"}


def test_health_base_inaccessible(client, monkeypatch):
    def echec():
        raise psycopg.OperationalError("panne simulée")

    monkeypatch.setattr(db, "verifier", echec)
    assert client.get("/health").status_code == 503


def test_creer_lister_supprimer(client):
    creation = client.post("/api/tasks", json={"title": "  Écrire le rapport  "})
    assert creation.status_code == 201
    tache = creation.get_json()
    assert tache["title"] == "Écrire le rapport"
    assert client.get("/api/tasks").get_json() == [tache]
    assert client.delete(f"/api/tasks/{tache['id']}").status_code == 204
    assert client.get("/api/tasks").get_json() == []


@pytest.mark.parametrize(
    "corps", [{}, [], {"title": ""}, {"title": "   "}, {"title": 5}, {"title": "x" * 201}]
)
def test_titre_invalide(client, corps):
    assert client.post("/api/tasks", json=corps).status_code == 400


def test_supprimer_inconnue(client):
    assert client.delete(f"/api/tasks/{uuid.uuid4()}").status_code == 404


def test_mot_de_passe_depuis_fichier(tmp_path, monkeypatch):
    fichier = tmp_path / "password"
    fichier.write_text("s3cret\n", encoding="utf-8")
    monkeypatch.setenv("PGPASSWORD_FILE", str(fichier))
    assert db.options_connexion()["password"] == "s3cret"
    monkeypatch.delenv("PGPASSWORD_FILE")
    assert "password" not in db.options_connexion()


def test_injection_sql_sans_effet(client):
    attaque = "x'); DROP TABLE tasks; --"
    assert client.post("/api/tasks", json={"title": attaque}).status_code == 201
    assert client.get("/api/tasks").get_json()[0]["title"] == attaque
