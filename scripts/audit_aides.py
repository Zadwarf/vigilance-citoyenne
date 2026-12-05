import json
import os
import time
from datetime import datetime
import requests

API_ENTREPRISES = "https://api.gouv.fr"
DECP_INPUT_PATH = os.path.join("docs", "decp_data.json")
OUTPUT_PATH = os.path.join("docs", "aides_data.json")

def main():
    # Audite le statut administratif des structures bénéficiaires de fonds publics
    cibles = []
    if os.path.exists(DECP_INPUT_PATH):
        with open(DECP_INPUT_PATH, "r", encoding="utf-8") as f:
            seen = set()
            for m in json.load(f).get("items", []):
                s = m.get("siren")
                if s and s not in seen:
                    seen.add(s)
                    cibles.append({"nom": m.get("titulaire"), "siren": s, "montant": m.get("montant", 0)})

    items = []
    for c in cibles[:30]:
        niveau, libelle, detail = "orange", "Entité à vérifier", "Correspondance exacte non confirmée dans le registre national."
        try:
            r = requests.get(API_ENTREPRISES, params={"q": c["siren"], "per_page": 1}, timeout=10)
            if r.status_code == 200 and r.json().get("results"):
                ent = r.json()["results"][0]
                if ent.get("etat_administratif") == "C":
                    niveau, libelle = "rouge", "Structure cessée/radiée"
                    detail = f"L'entité (SIREN {c['siren']}) apparaît comme cessée dans le Registre National des Entreprises."
                else:
                    niveau, libelle = "vert", "Structure active vérifiée"
                    detail = f"Entité active au registre national (SIREN {c['siren']}, effectif : {ent.get('tranche_effectif_salarie', 'N/A')})."
        except Exception:
            pass

        url_ent = f"https://data.gouv.fr{c['siren']}"
        items.append({
            "titre": c["nom"],
            "sous_titre": f"SIREN {c['siren']} • Fonds publics identifiés : {c['montant']:,.0f} €",
            "niveau": niveau,
            "libelle": libelle,
            "alertes": [{"type": "Vérification RNE / INPI", "detail": detail, "source_url": url_ent}],
            "liens": [{"label": "Annuaire Entreprises", "url": url_ent}]
        })
        time.sleep(0.2)

    ordre = {"rouge": 0, "orange": 1, "vert": 2}
    items.sort(key=lambda x: (ordre[x["niveau"]], x["titre"]))

    os.makedirs("docs", exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump({"updated_at": datetime.utcnow().strftime("%d/%m/%Y à %H:%M UTC"), "items": items}, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
