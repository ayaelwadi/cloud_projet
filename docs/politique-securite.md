# Politique de sécurité du pipeline

Ce document fixe ce que le pipeline vérifie, ce qui bloque une livraison, et comment traiter une exception ou un faux positif.

## 1. Contrôles et seuils bloquants

| Contrôle | Outil | Où | Bloque si |
|---|---|---|---|
| Secrets | Gitleaks | pre-commit + CI (tout l'historique) | un secret, quelle que soit sa nature |
| SAST | Semgrep (règles `p/python`, `p/flask`, `p/javascript`) | CI | au moins un résultat |
| SAST | Bandit | CI | sévérité ≥ moyenne **et** confiance ≥ moyenne |
| SCA | Trivy | CI | vulnérabilité HIGH ou CRITICAL **avec un correctif disponible** |
| Dépendances | Dependabot | GitHub, chaque semaine | ne bloque pas : propose une pull request |
| Tests | pytest | CI | un test échoue ou la couverture < 80 % |

L'image Docker n'est construite que si tous ces contrôles passent.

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

## 5. Chaîne d'approvisionnement des outils

Les outils du pipeline sont eux-mêmes une cible (voir la compromission de `trivy-action` en mars 2026). Pour s'en protéger :
- les actions GitHub sont référencées par leur **SHA** de commit, pas par un tag modifiable ;
- Gitleaks et Trivy sont téléchargés depuis leur page de release officielle, puis leur **empreinte SHA-256** est vérifiée avant exécution ;
- Semgrep et Bandit sont installés avec `pip --require-hashes` depuis `requirements-security.txt` ;
- les images Docker de base sont figées par **digest**.

Dependabot propose les mises à jour de toutes ces versions.
