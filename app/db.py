"""Accès à PostgreSQL.

La connexion est configurée par les variables d'environnement standard de
PostgreSQL : PGHOST, PGPORT, PGDATABASE, PGUSER et PGPASSWORD.
Les requêtes sont toutes paramétrées (%s) pour éviter les injections SQL.
"""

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


def connexion():
    return psycopg.connect(connect_timeout=5, row_factory=dict_row)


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
