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

Le fichier `.github/workflows/ci.yml` s'exécute à chaque pull request et à chaque push sur `main`.
Les cinq premiers contrôles tournent en parallèle ; l'image n'est construite que s'ils passent tous.

```mermaid
flowchart LR
  T[Lint et tests] --> I
  S[Secrets<br>Gitleaks] --> I
  A[SAST<br>Semgrep, Bandit] --> I
  D[SCA<br>Trivy] --> I
  C[IaC<br>Hadolint, Checkov] --> I
  I[Image<br>build, scan Trivy, SBOM Syft] --> P[main : publication ghcr.io<br>signature Cosign + SBOM]
  I --> Z[Staging k3s éphémère<br>Helm + DAST ZAP]
  Z --> G{main et tout vert ?}
  G -- oui --> R[Branche deploy<br>digest promu]
  R --> A[Argo CD<br>cluster de production]
  A --> K[Kyverno<br>signature vérifiée]
```

1. **Lint et tests** : Ruff, puis pytest avec PostgreSQL (couverture minimale : 80 %).
2. **Secrets** : Gitleaks sur tout l'historique Git.
3. **SAST** : Semgrep et Bandit.
4. **SCA** : Trivy sur les dépendances.
5. **IaC** : Hadolint sur le Dockerfile, Checkov sur le Dockerfile, les workflows et l'infrastructure.
6. **Image** : build, scan Trivy de l'image, SBOM (CycloneDX + SPDX), test de démarrage.
   Sur `main` uniquement : publication sur `ghcr.io/ayaelwadi/cloud_projet`, signature Cosign sans clé et SBOM attaché.
7. **Staging + DAST** : cluster Kubernetes éphémère (k3s), déploiement Helm sous Pod Security Standards `restricted`,
   puis attaque par OWASP ZAP (scan passif du site et scan actif de l'API décrite dans [docs/openapi.yaml](docs/openapi.yaml)).
8. **Production (GitOps)**, sur `main` si tout est vert : le digest validé est écrit sur la branche `deploy`, et Argo CD le déploie.

## Cluster de production local (GitOps)

Prérequis : Docker Desktop démarré, environ 3 Go de RAM libre.

```
powershell -ExecutionPolicy Bypass -File deploy\bootstrap\bootstrap.ps1
```

Le script crée un cluster k3d, installe Kyverno et Argo CD, puis leur confie l'application et les politiques.

| Élément | Emplacement |
|---|---|
| Chart Helm (application + PostgreSQL + NetworkPolicies) | [deploy/chart/](deploy/chart/) |
| Politiques Kyverno (signature, registres autorisés) | [deploy/policies/](deploy/policies/) |
| Applications Argo CD | [deploy/argocd/](deploy/argocd/) |
| Version en production | fichier `values-prod.yaml` de la branche `deploy` |

Supprimer le cluster : `k3d cluster delete cloud-projet`.

Les résultats de sécurité sont visibles dans l'onglet **Security → Code scanning** du dépôt.
Les seuils bloquants et la gestion des exceptions sont décrits dans [docs/politique-securite.md](docs/politique-securite.md).

## Contrôles sur le poste du développeur

```
pre-commit install
```

Gitleaks, Ruff et quelques vérifications de base s'exécutent alors avant chaque commit.

## Avancement

- [x] Phase 1 : application et pipeline CI de base
- [x] Phase 2 : secrets, SAST, SCA
- [x] Phase 3 : conteneurs, SBOM, signature, IaC
- [x] Phase 4 : déploiement continu et DAST
- [ ] Phase 5 : durcissement de la chaîne
- [ ] Phase 6 : centralisation et métriques
