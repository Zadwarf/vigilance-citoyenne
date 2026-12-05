import json
import os
from datetime import datetime
import requests

LOIS_API_URL = "https://senat.fr"
OUTPUT_PATH = os.path.join("docs", "lois_data.json")

def main():
    try:
        resp = requests.get(LOIS_API_URL, timeout=30)
        raw = resp.json() if resp.status_code == 200 else []
        lois = raw if isinstance(raw, list) else raw.get("results", [])
    except Exception:
        lois = []

    items = []
    for loi in lois[:80]:
        titre = loi.get("titre") or loi.get("intitule") or "Texte législatif"
        date_prom = (loi.get("date_promulgation") or "2025-01-01")[:10]
        taux = float(loi.get("taux_application") or 0)
        try:
            jours = (datetime.utcnow() - datetime.strptime(date_prom, "%Y-%m-%d")).days
        except Exception:
            jours = 0

        if taux < 50 and jours > 365:
            niveau, libelle = "rouge", "Loi bloquée (> 1 an)"
            detail = f"Seulement {taux:.0f} % des décrets publiés plus d'un an après la promulgation."
        elif taux < 100 and jours > 180:
            niveau, libelle = "orange", "Application partielle (> 6 mois)"
            detail = f"{taux:.0f} % des mesures réglementaires publiées."
        else:
            niveau, libelle = "vert", "Loi applicable"
            detail = f"{taux:.0f} % des décrets publiés."

        url_src = loi.get("url") or "https://senat.fr"
        items.append({
            "titre": titre,
            "sous_titre": f"Promulguée le {date_prom} • Taux d'application : {taux:.0f} %",
            "niveau": niveau,
            "libelle": libelle,
            "alertes": [{"type": "Suivi réglementaire", "detail": detail, "source_url": url_src}],
            "liens": [{"label": "Suivi officiel Sénat", "url": url_src}]
        })

    ordre = {"rouge": 0, "orange": 1, "vert": 2}
    items.sort(key=lambda x: (ordre[x["niveau"]], x["titre"]))

    os.makedirs("docs", exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump({"updated_at": datetime.utcnow().strftime("%d/%m/%Y à %H:%M UTC"), "items": items}, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
