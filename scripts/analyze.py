import json
import os
import time
import unicodedata
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime
import requests

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
HATVP_XML_URL = "https://hatvp.fr"
API_ENTREPRISES_URL = "https://api.gouv.fr"
OUTPUT_PATH = os.path.join("docs", "data.json")

CANDIDATS_PRESIDENTIELLE = {
    "LE PEN Marine", "BARDELLA Jordan", "LISNARD David", "PHILIPPE Edouard",
    "MELENCHON Jean-Luc", "GLUCKSMANN Raphael", "ATTAL Gabriel",
    "RETAILLEAU Bruno", "ZEMMOUR Eric", "BERTRAND Xavier",
    "FAURE Olivier", "TONDELIER Marine", "ROUSSEL Fabien"
}

def normalize_str(s):
    return ''.join(
        c for c in unicodedata.normalize('NFD', s or '')
        if unicodedata.category(c) != 'Mn'
    ).upper().strip()

CANDIDATS_NORM = {normalize_str(c) for c in CANDIDATS_PRESIDENTIELLE}

def check_entreprise_api(nom, prenom):
    try:
        r = requests.get(API_ENTREPRISES_URL, params={"q": f"{prenom} {nom}", "per_page": 5}, headers=HEADERS, timeout=10)
        if r.status_code == 200:
            mandats = []
            for ent in r.json().get("results", []):
                for d in ent.get("dirigeants", []):
                    if normalize_str(nom) in normalize_str(d.get("nom")) and normalize_str(prenom) in normalize_str(d.get("prenoms")):
                        mandats.append({"siren": ent.get("siren"), "denomination": ent.get("nom_complet"), "qualite": d.get("qualite", "Dirigeant")})
            return mandats
    except Exception as e:
        print(f"Erreur API Entreprises: {e}")
    return []

def main():
    print("Téléchargement HATVP...")
    resp = requests.get(HATVP_XML_URL, headers=HEADERS, timeout=90)
    print(f"Statut HTTP HATVP : {resp.status_code}, taille : {len(resp.content)} octets")
    resp.raise_for_status()
    root = ET.fromstring(resp.content)

    elus_by_id = {}
    for decl in root.findall(".//declaration"):
        gen = decl.find("general")
        if gen is None:
            continue
        declarant = gen.find("declarant")
        mandat = gen.find("mandat")
        if declarant is None or mandat is None:
            continue

        nom = (declarant.findtext("nom") or "").strip()
        prenom = (declarant.findtext("prenom") or "").strip()
        type_mandat = (mandat.findtext("label") or "").strip()
        date_depot = (gen.findtext("dateDepot") or "").strip()

        full_norm = normalize_str(f"{nom} {prenom}")
        est_pres = full_norm in CANDIDATS_NORM
        est_parl = any(k in type_mandat.lower() for k in ["député", "sénateur", "parlement européen"])
        if not (est_pres or est_parl):
            continue

        key = f"{normalize_str(nom)}_{normalize_str(prenom)}"
        if key in elus_by_id and elus_by_id[key]["date_depot"] >= date_depot:
            continue

        participations = [p.findtext("nomSociete") for p in decl.findall(".//participationFinanciereDto/items") if p.findtext("nomSociete")]
        consultants = [c.findtext("nomSociete") for c in decl.findall(".//activiteConsultantDto/items") if c.findtext("nomSociete")]
        mandats_decl = [m.findtext("nomSociete") for m in decl.findall(".//mandatElectifDto/items") + decl.findall(".//participationDirigeantDto/items") if m.findtext("nomSociete")]

        conjoint = ""
        conj_node = decl.find(".//activiteConjointDto/items")
        if conj_node is not None:
            emp = conj_node.findtext("employeurConjoint") or ""
            act = conj_node.findtext("activiteProfConjoint") or ""
            conjoint = f"{act} ({emp})".strip(" ()")

        elus_by_id[key] = {
            "nom": nom, "prenom": prenom, "est_pres2027": est_pres,
            "mandat": f"★ Candidat Présidentielle 2027 ({type_mandat})" if est_pres else type_mandat,
            "date_depot": date_depot,
            "url_hatvp": f"https://hatvp.fr{urllib.parse.quote(prenom.lower() + '-' + nom.lower())}",
            "participations_financieres": participations,
            "activites_consultant": consultants,
            "mandats_declares": mandats_decl,
            "activite_conjoint": conjoint
        }

    print(f"Total parlementaires/candidats extraits : {len(elus_by_id)}")
    items_tries = sorted(elus_by_id.values(), key=lambda x: (0 if x["est_pres2027"] else 1, x["nom"]))[:80]
    results = []

    for elu in items_tries:
        mandats_rne = check_entreprise_api(elu["nom"], elu["prenom"])
        alertes = []
        niveau, libelle = "vert", "Alignement vérifié"

        if elu["participations_financieres"] or elu["activites_consultant"]:
            niveau, libelle = "orange", "Point de vigilance"
            alertes.append({
                "type": "Intérêts sectoriels déclarés",
                "detail": f"{len(elu['participations_financieres'])} participation(s) et {len(elu['activites_consultant'])} activité(s) de conseil déclarée(s).",
                "source_url": elu["url_hatvp"]
            })

        if elu["activite_conjoint"]:
            if niveau == "vert":
                niveau, libelle = "orange", "Point de vigilance"
            alertes.append({
                "type": "Activité du conjoint déclarée",
                "detail": f"Profession/employeur : {elu['activite_conjoint']}.",
                "source_url": elu["url_hatvp"]
            })

        texte_hatvp = normalize_str(" ".join(elu["mandats_declares"] + elu["participations_financieres"]))
        for m in mandats_rne:
            denom = normalize_str(m["denomination"])
            mots = [w for w in denom.split() if len(w) > 3 and w not in ("SOCIETE", "CIVILE", "IMMOBILIERE", "SARL", "SAS")]
            if mots and not any(w in texte_hatvp for w in mots):
                niveau, libelle = "rouge", "Alerte de concordance"
                alertes.append({
                    "type": "Écart déclaratif potentiel (Registre des Entreprises)",
                    "detail": f"Mandat actif relevé ({m['denomination']} - SIREN {m['siren']}) non retrouvé directement dans la fiche HATVP.",
                    "source_url": f"https://data.gouv.fr{m['siren']}"
                })

        q_in = urllib.parse.quote(f'site:linkedin.com "{elu["prenom"]} {elu["nom"]}"')
        q_pr = urllib.parse.quote(f'"{elu["prenom"]} {elu["nom"]}" conflit d\'intérêts OR HATVP')

        results.append({
            "titre": f"{elu['prenom']} {elu['nom'].upper()}",
            "sous_titre": f"{elu['mandat']} • HATVP du {elu['date_depot']}",
            "est_pres2027": elu["est_pres2027"],
            "niveau": niveau, "libelle": libelle, "alertes": alertes,
            "liens": [
                {"label": "Fiche HATVP", "url": elu["url_hatvp"]},
                {"label": "Annuaire Entreprises", "url": f"https://data.gouv.fr{urllib.parse.quote(elu['prenom'] + ' ' + elu['nom'])}"},
                {"label": "OSINT LinkedIn", "url": f"https://google.com{q_in}"},
                {"label": "Archives Presse", "url": f"https://google.com{q_pr}"}
            ]
        })
        time.sleep(0.15)

    ordre = {"rouge": 0, "orange": 1, "vert": 2}
    results.sort(key=lambda x: (ordre[x["niveau"]], 0 if x["est_pres2027"] else 1, x["titre"]))

    os.makedirs("docs", exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump({"updated_at": datetime.utcnow().strftime("%d/%m/%Y à %H:%M UTC"), "items": results}, f, ensure_ascii=False, indent=2)
    print(f"Sauvegardé : {len(results)} fiches dans {OUTPUT_PATH}")

if __name__ == "__main__":
    main()
