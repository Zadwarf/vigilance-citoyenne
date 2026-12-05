import json
import os
from datetime import datetime
import requests

DECP_API_URL = "https://economie.gouv.fr"
OUTPUT_PATH = os.path.join("docs", "decp_data.json")
MOTS_CONSEIL = ["conseil", "stratégie", "accompagnement", "audit", "transformation", "communication"]

def main():
    try:
        resp = requests.get(DECP_API_URL, params={"limit": 100, "order_by": "montant DESC"}, timeout=30)
        records = resp.json().get("results", []) if resp.status_code == 200 else []
    except Exception:
        records = []

    items = []
    for r in records:
        montant = float(r.get("montant") or 0)
        proc = (r.get("procedure") or "").lower()
        objet = r.get("objet") or "Objet non renseigné"
        titulaire = r.get("titulaire_denomination_sociale") or "Titulaire non précisé"
        acheteur = r.get("acheteur_nom") or "Acheteur public"
        raw_id = str(r.get("titulaire_id") or r.get("titulaire_siret") or "").strip()
        siren = raw_id[:9] if len(raw_id) >= 9 and raw_id[:9].isdigit() else ""

        sans_pub = "sans publicité" in proc or "sans mise en concurrence" in proc
        est_conseil = any(m in objet.lower() for m in MOTS_CONSEIL)

        if sans_pub and montant >= 40000:
            niveau, libelle = "rouge", "Marché sans mise en concurrence"
            detail = f"Contrat de {montant:,.0f} € attribué par {acheteur} selon une procédure sans publicité ni mise en concurrence."
        elif est_conseil and montant >= 100000:
            niveau, libelle = "orange", "Prestation de conseil élevée"
            detail = f"Contrat de conseil/audit de {montant:,.0f} € attribué par {acheteur} ({proc})."
        else:
            niveau, libelle = "vert", "Procédure standard"
            detail = f"Contrat de {montant:,.0f} € attribué via {proc}."

        liens = [{"label": "Base DECP Bercy", "url": "https://economie.gouv.fr"}]
        if siren:
            liens.append({"label": "Fiche Entreprise (SIREN)", "url": f"https://data.gouv.fr{siren}"})

        items.append({
            "titre": f"{titulaire} ({montant:,.0f} €)",
            "sous_titre": f"Acheteur : {acheteur} • SIREN : {siren or 'N/A'}",
            "siren": siren,
            "titulaire": titulaire,
            "montant": montant,
            "niveau": niveau,
            "libelle": libelle,
            "alertes": [{"type": objet, "detail": detail, "source_url": liens[0]["url"]}],
            "liens": liens
        })

    ordre = {"rouge": 0, "orange": 1, "vert": 2}
    items.sort(key=lambda x: (ordre[x["niveau"]], -x["montant"]))

    os.makedirs("docs", exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump({"updated_at": datetime.utcnow().strftime("%d/%m/%Y à %H:%M UTC"), "items": items}, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
