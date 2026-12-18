"""Quality gate DAST : lit les rapports JSON d'OWASP ZAP et bloque sur les alertes de risque élevé.

Usage : python ci/zap_gate.py rapport1.json [rapport2.json ...]
Code de sortie 1 si au moins une alerte High est présente, 0 sinon.
"""

import json
import sys
from pathlib import Path

NIVEAUX = {"3": "HIGH", "2": "MEDIUM", "1": "LOW", "0": "INFO"}
SEUIL_BLOQUANT = 3  # High


def lire_alertes(chemin):
    rapport = json.loads(Path(chemin).read_text(encoding="utf-8-sig"))
    for site in rapport.get("site", []):
        yield from site.get("alerts", [])


def main(chemins):
    bloquantes = 0
    resume = {}
    for chemin in chemins:
        for alerte in lire_alertes(chemin):
            risque = int(alerte.get("riskcode", 0))
            niveau = NIVEAUX.get(str(risque), risque)
            nom = f"[{niveau}] {alerte.get('alert')} (règle {alerte.get('pluginid')})"
            resume[nom] = resume.get(nom, 0) + int(alerte.get("count", 1))
            if risque >= SEUIL_BLOQUANT:
                bloquantes += 1

    for nom in sorted(resume, reverse=True):
        print(f"{nom} : {resume[nom]} occurrence(s)")
    if bloquantes:
        print(f"::error::DAST : {bloquantes} alerte(s) de risque élevé. Livraison bloquée.")
        return 1
    print("DAST : aucune alerte de risque élevé.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
