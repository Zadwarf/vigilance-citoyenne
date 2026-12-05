import json
import os
from datetime import datetime
import requests

BUDGET_API_URL = "https://economie.gouv.fr"
OUTPUT_PATH = os.path.join("docs", "budget_data.json")

MISSIONS_PRIORITAIRES = {"Enseignement scolaire", "Santé", "Recherche et enseignement supérieur"}

def evaluate_mission(mission, cp_prev, cp_curr, inflation=1.8):
    if not cp_prev:
        return "orange", "Données N-1 manquantes", "Impossible de calculer l'évolution annuelle."
    var_nom = ((cp_curr - cp_prev) / cp_prev) * 100
    var_reelle = var_nom - inflation
    prio = mission in MISSIONS_PRIORITAIRES

    if var_reelle < 0:
        return (
            "rouge" if prio else "orange",
            "Baisse réelle après inflation" if prio else "Érosion en euros constants",
            f"Variation affichée : {var_nom:+.2f} % ({var_reelle:+.2f} % après inflation estimée de {inflation}%)."
        )
    if prio and var_reelle < 0.5:
        return "orange", "Stagnation réelle (Mission prioritaire)", f"Hausse nominale de {var_nom:+.2f} %, quasi-nulle après inflation ({var_reelle:+.2f} %)."
    return "vert", "Progression supérieure à l'inflation", f"Hausse nominale de {var_nom:+.2f} % (+{var_reelle:.2f} % en euros constants)."

def main():
    try:
        resp = requests.get(BUDGET_API_URL, params={"limit": 100}, timeout=30)
        records = resp.json().get("results", []) if resp.status_code == 200 else []
    except Exception:
        records = []

    missions = {}
    for row in records:
        m = row.get("mission") or row.get("libelle_mission")
        if not m:
            continue
        missions.setdefault(m, {"prev": 0.0, "curr": 0.0})
        missions[m]["prev"] += float(row.get("cp_lfi_n_1") or 0)
        missions[m]["curr"] += float(row.get("cp_plf_n") or 0)

    items = []
    for m, v in missions.items():
        prio = m in MISSIONS_PRIORITAIRES
        niveau, libelle, detail = evaluate_mission(m, v["prev"], v["curr"])
        items.append({
            "titre": f"{'★ ' if prio else ''}{m}",
            "sous_titre": f"Crédits de paiement : {v['prev']/1e9:.2f} Md€ → {v['curr']/1e9:.2f} Md€",
            "prioritaire": prio,
            "niveau": niveau,
            "libelle": libelle,
            "alertes": [{"type": libelle, "detail": detail, "source_url": "https://economie.gouv.fr"}],
            "liens": [{"label": "Données Budgétaires Bercy", "url": "https://economie.gouv.fr"}]
        })

    ordre = {"rouge": 0, "orange": 1, "vert": 2}
    items.sort(key=lambda x: (0 if x["prioritaire"] else 1, ordre[x["niveau"]], x["titre"]))

    os.makedirs("docs", exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump({"updated_at": datetime.utcnow().strftime("%d/%m/%Y à %H:%M UTC"), "items": items}, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
