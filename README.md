# Chaîne CI/CD sécurisée (DevSecOps)

Projet de fin d'année : une application de démonstration et sa chaîne CI/CD sécurisée.

## Application

Gestionnaire de tâches : interface web, API REST (Flask) et base PostgreSQL.

| Méthode | Chemin | Rôle |
|---|---|---|
| GET | `/` | Interface web |
| GET | `/health` | État de l'application et de la base |
| GET | `/api/tasks` | Lister les tâches |
| POST | `/api/tasks` | Créer une tâche (`{"title": "..."}`) |
| DELETE | `/api/tasks/<id>` | Supprimer une tâche |

L'application n'a pas d'authentification : elle sert à la démonstration et n'écoute que sur `127.0.0.1`.

## Lancer en local

1. Copier `.env.example` en `.env` et y définir `POSTGRES_PASSWORD`.
2. Lancer `docker compose up --build --detach --wait web`.
3. Ouvrir http://localhost:8000.

Arrêter : `docker compose down` (ajouter `--volumes` pour effacer les données).

## Pipeline

Le fichier `.github/workflows/ci.yml` s'exécute à chaque pull request et à chaque push sur `main` :

1. **Lint et tests** : Ruff, puis pytest avec PostgreSQL (couverture minimale : 80 %).
2. **Construction de l'image** : build Docker, démarrage et vérification de `/health`.

## Avancement

- [x] Phase 1 : application et pipeline CI de base
- [ ] Phase 2 : secrets, SAST, SCA
- [ ] Phase 3 : conteneurs, SBOM, signature, IaC
- [ ] Phase 4 : déploiement continu et DAST
- [ ] Phase 5 : durcissement de la chaîne
- [ ] Phase 6 : centralisation et métriques
