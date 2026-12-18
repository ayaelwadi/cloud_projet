# Politique de sécurité du pipeline

Ce document fixe ce que le pipeline vérifie, ce qui bloque une livraison, et comment traiter une exception ou un faux positif.

## 1. Contrôles et seuils bloquants

| Contrôle | Outil | Où | Bloque si |
|---|---|---|---|
| Secrets | Gitleaks | pre-commit + CI (tout l'historique) | un secret, quelle que soit sa nature |
| SAST | Semgrep (règles `p/python`, `p/flask`, `p/javascript`) | CI | au moins un résultat |
| SAST | Bandit | CI | sévérité ≥ moyenne **et** confiance ≥ moyenne |
| SCA | Trivy | CI | vulnérabilité HIGH ou CRITICAL **avec un correctif disponible** |
| Dockerfile | Hadolint | CI | une règle non respectée (niveau warning ou plus) |
| IaC | Checkov (Dockerfile, workflows, Kubernetes, Helm, Terraform) | CI | un contrôle échoue |
| Image | Trivy | CI | vulnérabilité HIGH ou CRITICAL corrigeable dans l'image finale |
| DAST | OWASP ZAP (baseline passif + scan actif de l'API OpenAPI) sur un staging Kubernetes éphémère | CI | au moins une alerte de risque **High** |
| Déploiement | Pod Security Standards `restricted` | Kubernetes (staging et production) | un pod root, privilégié ou avec des capacités Linux |
| Admission | Kyverno `verifier-signature-image` | cluster de production | image de l'application non signée par la CI de `main` |
| Admission | Kyverno `restreindre-images` | namespace `cloud-projet` | image hors liste autorisée, ou sans digest |
| Dépendances | Dependabot | GitHub, chaque semaine | ne bloque pas : propose une pull request |
| Tests | pytest | CI | un test échoue ou la couverture < 80 % |

L'image Docker n'est construite que si tous ces contrôles passent. Elle n'est **publiée et signée** que sur `main`, après le scan de l'image et un test de démarrage.

### Signature et SBOM

Chaque image publiée sur `ghcr.io/ayaelwadi/cloud_projet` est :
- **identifiée par son digest** (`@sha256:...`), jamais par un tag modifiable ;
- **signée avec Cosign en mode sans clé** : la signature est liée à l'identité OIDC du workflow GitHub (`.github/workflows/ci.yml@refs/heads/main`). Il n'y a donc aucune clé privée à stocker ni à faire fuiter, et la signature est enregistrée dans le journal public Rekor ;
- **accompagnée de son SBOM** (CycloneDX), attaché à l'image sous forme d'attestation signée. Le SBOM est aussi conservé au format SPDX dans les artefacts du pipeline.

Vérifier une image à la main :

```
cosign verify ghcr.io/ayaelwadi/cloud_projet@sha256:<digest> \
  --certificate-identity https://github.com/ayaelwadi/cloud_projet/.github/workflows/ci.yml@refs/heads/main \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com
```

Seule une image signée par ce workflow, depuis `main`, est autorisée à démarrer en production : Kyverno le vérifie à chaque création de pod.

### Promotion en production

Une image n'arrive en production que si **toute** la chaîne est verte : contrôles du code, scan et signature de l'image, puis déploiement réussi en staging et DAST sans alerte High. Le job « Production (GitOps) » écrit alors son digest dans `values-prod.yaml` sur la branche `deploy`, et Argo CD le déploie. Aucun outil de CI n'a d'accès au cluster de production : c'est le cluster qui tire sa configuration depuis Git.

Limite connue : la signature atteste qu'une image a été construite par la CI de `main`, pas qu'elle a passé le DAST. Une amélioration possible est d'ajouter, après le DAST, une attestation signée « dast-ok » exigée par Kyverno.

Les vulnérabilités MEDIUM et LOW ne bloquent pas. Elles apparaissent dans l'onglet **Security → Code scanning** de GitHub et doivent être traitées dans les délais du point 3.

## 2. Pourquoi ces seuils

- **Démarrage directement en mode bloquant.** L'application est partie d'une base saine : zéro résultat au premier passage. Il n'y avait donc pas de dette à absorber en mode audit.
- **HIGH/CRITICAL seulement, et corrigeables.** Bloquer sur une faille sans correctif empêche toute livraison sans rien améliorer. Ces failles sont suivies dans l'onglet Security.
- **Bandit à confiance moyenne.** Le niveau « faible » produit surtout des faux positifs, ce qui pousse les développeurs à contourner l'outil.

## 3. Délais de correction

| Sévérité | Délai maximal |
|---|---|
| CRITICAL | 48 heures |
| HIGH | 7 jours |
| MEDIUM | 30 jours |
| LOW | prochaine mise à jour planifiée |

Un secret détecté est considéré comme compromis : il doit être **révoqué et remplacé** immédiatement. Le supprimer du code ne suffit pas, car il reste dans l'historique Git.

## 4. Faux positifs et exceptions

Toute exception doit être **ciblée, justifiée et visible en revue de code**. Une exception sans justification est refusée.

| Outil | Comment déclarer l'exception |
|---|---|
| Semgrep | commentaire sur la ligne : `# nosemgrep: <id-de-la-règle> -- <justification>` |
| Bandit | commentaire sur la ligne : `# nosec <code, ex. B608> -- <justification>` |
| Trivy | fichier `.trivyignore.yaml`, avec une date d'expiration obligatoire (voir ci-dessous) |
| Gitleaks | empreinte (fingerprint) du résultat dans `.gitleaksignore`, uniquement pour un faux secret (exemple de documentation, donnée de test) |
| Hadolint | commentaire au-dessus de l'instruction : `# hadolint ignore=<code, ex. DL3008>` suivi de la justification |
| Checkov | Dockerfile, Terraform : commentaire `# checkov:skip=<id>: <justification>` ; Kubernetes : annotation `checkov.io/skip1: <id>=<justification>` |
| ZAP | règle déclarée `IGNORE` dans un fichier de règles passé à ZAP (`-c`), avec la justification en commentaire |

Exemple d'exception Trivy, qui cesse d'être valable à la date indiquée :

```yaml
vulnerabilities:
  - id: CVE-2026-12345
    paths: ["requirements.txt"]
    statement: "Fonction vulnérable non utilisée par l'application. Revue : ayaelwadi."
    expired_at: 2027-03-01
```

Règles :
- Il est interdit de désactiver un outil entier ou de baisser un seuil pour faire passer une livraison.
- Une exception de sécurité doit être approuvée en revue par une autre personne que son auteur.
- Les exceptions sont relues à chaque fin de phase ; celles qui ont expiré sont supprimées ou renouvelées avec une nouvelle justification.

### Registre des exceptions en cours

| Date | Composant | Alerte | Décision | Justification | Expire |
|---|---|---|---|---|---|
| 2026-12-18 | `mcp` 1.29.0 (dépendance de Semgrep, `ci/requirements-security.txt`) | 1 HIGH, 4 MEDIUM, corrigées en 1.30.0 | risque accepté | Semgrep 1.189 et 1.190 imposent `mcp==1.29.0` : aucune mise à jour possible sans casser l'outil. Le code vulnérable (client OAuth, transports HTTP du mode serveur MCP) n'est pas exécuté par `semgrep scan`. L'outil tourne seulement dans un runner jetable, sans secret. | 2027-03-01 |
| 2026-12-18 | `wcmatch` 8.5.2 (dépendance de Semgrep) | 1 MEDIUM (ReDoS), corrigée en 11.2 | risque accepté | Semgrep impose `wcmatch~=8.3`. La faille demande des noms de fichiers contrôlés par un attaquant, alors que Semgrep n'analyse que les fichiers du dépôt, déjà revus en pull request. | 2027-03-01 |

| 2026-12-18 | `asteval` 1.0.6 (dépendance de Checkov, `ci/requirements-checkov.txt`) | 2 MEDIUM, corrigées en 1.0.9 | risque accepté | Checkov 3.4.15 (dernière version) impose `asteval==1.0.6`. Obtenir la version corrigée imposerait de revenir à Checkov 3.2, plus ancien et moins complet. Checkov n'évalue que les fichiers du dépôt, déjà revus en pull request. | 2027-03-01 |
| 2026-12-18 | `ecdsa` 0.19.x (dépendance de Checkov) | 1 HIGH, **aucun correctif publié** | risque accepté | Faille de canal auxiliaire temporel (attaque Minerva) lors d'une signature avec une clé privée. Checkov ne signe rien et ne manipule aucune clé : la partie vulnérable n'est jamais appelée. | 2027-03-01 |

Action de suivi : à chaque nouvelle version de Semgrep ou de Checkov, régénérer `ci/requirements-security.txt` et supprimer ces lignes dès que les versions corrigées sont acceptées.

## 5. Chaîne d'approvisionnement des outils

Les outils du pipeline sont eux-mêmes une cible (voir la compromission de `trivy-action` en mars 2026). Pour s'en protéger :
- les actions GitHub sont référencées par leur **SHA** de commit, pas par un tag modifiable ;
- Gitleaks, Trivy, Hadolint, Syft et Cosign sont téléchargés depuis leur page de release officielle, puis leur **empreinte SHA-256** est vérifiée avant exécution ;
- Semgrep, Bandit et Checkov sont installés avec `pip --require-hashes` depuis le dossier `ci/` ;
- les images Docker (Python, PostgreSQL) sont figées par **digest**.

Dependabot propose les mises à jour des actions, des images et des dépendances de l'application. Les outils du dossier `ci/` et les empreintes du workflow sont mis à jour à la main, au moins une fois par phase.
