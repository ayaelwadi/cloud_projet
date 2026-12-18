"""Accès à PostgreSQL.

La connexion est configurée par les variables d'environnement standard de
PostgreSQL : PGHOST, PGPORT, PGDATABASE, PGUSER et PGPASSWORD.
PGPASSWORD_FILE, si elle est définie, désigne un fichier contenant le mot de
passe (secret Kubernetes monté en fichier plutôt qu'exposé dans l'environnement).
Les requêtes sont toutes paramétrées (%s) pour éviter les injections SQL.
"""

import os
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

ErreurBase = psycopg.Error

SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title VARCHAR(200) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
)
"""


def options_connexion():
    options = {"connect_timeout": 5, "row_factory": dict_row}
    fichier = os.environ.get("PGPASSWORD_FILE")
    if fichier:
        options["password"] = Path(fichier).read_text(encoding="utf-8").strip()
    return options


def connexion():
    return psycopg.connect(**options_connexion())


def initialiser():
    with connexion() as conn:
        conn.execute(SCHEMA)


def verifier():
    with connexion() as conn:
        conn.execute("SELECT 1")


def lister_taches():
    with connexion() as conn:
        return conn.execute("SELECT id, title FROM tasks ORDER BY created_at, id").fetchall()


def creer_tache(titre):
    with connexion() as conn:
        return conn.execute(
            "INSERT INTO tasks (title) VALUES (%s) RETURNING id, title", (titre,)
        ).fetchone()


def supprimer_tache(tache_id):
    with connexion() as conn:
        return conn.execute("DELETE FROM tasks WHERE id = %s", (tache_id,)).rowcount == 1


if __name__ == "__main__":
    initialiser()
