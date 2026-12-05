import json
import os
import time
import urllib.parse
from datetime import datetime
import requests

ADEME_BEGES_API = "https://ademe.fr"
GEORISQUES_ICPE_API = "https://georisques.gouv.fr"
DECP_INPUT_PATH = os.path.join("docs", "decp_data.json")
OUTPUT_PATH = os.path.join("docs", "ecologie_data.json")

def load_cibles_from_decp():
    cibles = {}
    if os.path.exists(DECP_INPUT_PATH):
        with open(DECP_INPUT_PATH, "r", encoding="utf-8") as f:
            for m in json.load(f).get("items", []):
                siren = m.get("siren")
                if not siren:
                    continue
                cibles.setdefault(siren, {"nom": m.get("titulaire", "Entreprise"), "siren": siren, "montant": 0.0, "nb": 0})
                cibles[siren]["montant"] += float(m.get("montant") or 0)
                cibles[siren]["nb"] += 1
    return sorted(cibles.values(), key=lambda x: -x["montant"])[:35]

def check_beges(siren):
    try:
        r = requests.get(ADEME_BEGES_API, params={"q": siren, "size": 1}, timeout=10)
        if r.status_code == 200 and r.json().get("results"):
            b = r.json()["results"][0]
            return {"trouve": True, "annee": b.get("annee_reporting", "N/A"), "emissions": float(b.get("total_emissions") or 0), "comp": float(b.get("total_compensation") or 0)}
    except Exception:
        pass
    return {"trouve": False}

def check_icpe(siren):
    try:
        r = requests.get(GEORISQUES_ICPE_API, params={"siren": siren, "page_size": 20}, timeout=10)
        if r.status_code == 200:
            sites = r.json().get("data", [])
            sensibles = [s for s in sites if s.get("regime") in ("Autorisation", "Seveso seuil haut") or s.get("statutSeveso")]
            return {"total": len(sites), "sensibles": len(sensibles)}
    except Exception:
        pass
    return {"total": 0, "sensibles": 0}

def main():
    items = []
    for ent in load_cibles_from_decp():
        siren = ent["siren"]
        beges = check_beges(siren)
        icpe = check_icpe(siren)
        alertes = []
        niveau, libelle = "vert", "Conformité environnementale vérifiée"

        if not beges["trouve"]:
            niveau, libelle = "orange", "Bilan GES absent (ADEME)"
            alertes.append({
                "type": "Absence de Bilan GES dans la base ouverte ADEME",
                "detail": f"Titulaire de {ent['montant']:,.0f} € de marchés publics, aucun bilan carbone récent retrouvé pour le SIREN {siren} (vérifier seuil légal > 500 salariés).",
                "source_url": "https://ademe.fr"
            })
        elif beges["comp"] > 0:
            niveau, libelle = "orange", "Recours aux crédits carbone"
            alertes.append({
                "type": "Compensation carbone déclarée (Crédits CO₂)",
                "detail": f"Bilan ADEME ({beges['annee']}) : {beges['emissions']:,.0f} tCO₂e émises, dont {beges['comp']:,.0f} tCO₂e compensées.",
                "source_url": "https://ademe.fr"
            })

        if icpe["sensibles"] > 0:
            if icpe["sensibles"] >= 3:
                niveau, libelle = "rouge", "Alerte croisée : Argent public & sites surveillés"
            elif niveau == "vert":
                niveau, libelle = "orange", "Sites industriels surveillés (ICPE)"
            alertes.append({
                "type": "Installations Classées (ICPE / Seveso)",
                "detail": f"{icpe['total']} site(s) recensé(s) sur Géorisques dont {icpe['sensibles']} soumis à autorisation préfectorale ou seuil Seveso.",
                "source_url": f"https://georisques.gouv.fr{siren}"
            })

        items.append({
            "titre": ent["nom"],
            "sous_titre": f"SIREN {siren} • Marchés publics cumulés : {ent['montant']:,.0f} € ({ent['nb']} contrat(s))",
            "niveau": niveau,
            "libelle": libelle,
            "alertes": alertes,
            "liens": [
                {"label": "Géorisques ICPE", "url": f"https://georisques.gouv.fr{siren}"},
                {"label": "Bilans GES ADEME", "url": "https://ademe.fr"},
                {"label": "OSINT Devoir de vigilance", "url": f"https://google.com{urllib.parse.quote(ent['nom'] + ' plan de vigilance déforestation OR sanction')}"}
            ]
        })
        time.sleep(0.25)

    ordre = {"rouge": 0, "orange": 1, "vert": 2}
    items.sort(key=lambda x: (ordre[x["niveau"]], x["titre"]))

    os.makedirs("docs", exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump({"updated_at": datetime.utcnow().strftime("%d/%m/%Y à %H:%M UTC"), "items": items}, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
