import json
import os
import time
import unicodedata
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime
import requests

HATVP_XML_URL = "https://hatvp.fr"
API_ENTREPRISES_URL = "https://api.gouv.fr"
OUTPUT_PATH = os.path.join("docs", "data.json")

CANDIDATS_PRESIDENTIELLE = {
    "LE PEN Marine", "BARDELLA Jordan", "LISNARD David", "PHILIPPE Edouard",
    "MELENCHON Jean-Luc", "GLUCKSMANN Raphael", "ATTAL Gabriel",
    "RETAILLEAU Bruno", "ZEMMOUR Eric", "BERTRAND Xavier",
    "FAURE Olivier", "TONDELIER Marine", "ROUSSEL Fabien"
}

SURVEILLANCE_RENFORCEE = {
    # "NOM Prénom": {"motif": "Signalement HATVP documenté", "source": "https://hatvp.fr..."}
}

def normalize_str(s):
    return ''.join(
        c for c in unicodedata.normalize('NFD', s or '')
        if unicodedata.category(c) != 'Mn'
    ).upper().strip()

CANDIDATS_NORM = {normalize_str(c) for c in CANDIDATS_PRESIDENTIELLE}

def fetch_hatvp_xml():
    resp = requests.get(HATVP_XML_URL, timeout=60)
    resp.raise_for_status()
    return ET.fromstring(resp.content)

def check_entreprise_api(nom, prenom):
    query = f"{prenom} {nom}"
    try:
        r = requests.get(API_ENTREPRISES_URL, params={"q": query, "per_page": 5}, timeout=10)
        if r.status_code == 200:
            mandats = []
            for ent in r.json().get("results", []):
                for dir_item in ent.get("dirigeants", []):
                    nom_dir = normalize_str(dir_item.get("nom"))
                    prenoms_dir = normalize_str(dir_item.get("prenoms"))
                    if normalize_str(nom) in nom_dir and normalize_str(prenom) in prenoms_dir:
                        mandats.append({
                            "siren": ent.get("siren"),
                            "denomination": ent.get("nom_complet"),
                            "qualite": dir_item.get("qualite", "Dirigeant")
                        })
            return mandats
    except Exception:
        pass
    return []

def evaluate_elu(elu, mandats_rne):
    alertes = []
    niveau = "vert"
    libelle = "Alignement vérifié"

    if elu["participations_financieres"] or elu["activites_consultant"]:
        niveau = "orange"
        libelle = "Point de vigilance"
        alertes.append({
            "type": "Intérêts sectoriels déclarés",
            "detail": f"{len(elu['participations_financieres'])} participation(s) et {len(elu['activites_consultant'])} activité(s) de conseil déclarée(s) à la HATVP.",
            "source_url": elu["url_hatvp"]
        })

    if elu["activite_conjoint"]:
        if niveau == "vert":
            niveau = "orange"
            libelle = "Point de vigilance"
        alertes.append({
            "type": "Activité du conjoint déclarée",
            "detail": f"Profession/employeur déclaré : {elu['activite_conjoint']}.",
            "source_url": elu["url_hatvp"]
        })

    texte_hatvp = normalize_str(" ".join(elu["mandats_declares"] + elu["participations_financieres"]))
    for m in mandats_rne:
        denom = normalize_str(m["denomination"])
        mots = [w for w in denom.split() if len(w) > 3 and w not in ("SOCIETE", "CIVILE", "IMMOBILIERE", "SARL", "SAS")]
        if mots and not any(w in texte_hatvp for w in mots):
            niveau = "rouge"
            libelle = "Alerte de concordance"
            alertes.append({
                "type": "Écart déclaratif potentiel (Registre des Entreprises)",
                "detail": f"Mandat actif relevé ({m['denomination']} - SIREN {m['siren']}, qualité : {m['qualite']}) non retrouvé directement dans la déclaration HATVP (vérifier homonymie).",
                "source_url": f"https://data.gouv.fr{m['siren']}"
            })

    full_key = f"{elu['nom'].upper()} {elu['prenom']}"
    if full_key in SURVEILLANCE_RENFORCEE:
        niveau = "rouge"
        libelle = "Surveillance renforcée"
        info = SURVEILLANCE_RENFORCEE[full_key]
        alertes.append({"type": "Signalement public référencé", "detail": info["motif"], "source_url": info["source"]})

    return niveau, libelle, alertes

def main():
    root = fetch_hatvp_xml()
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
            "nom": nom,
            "prenom": prenom,
            "est_pres2027": est_pres,
            "mandat": f"★ Candidat Présidentielle 2027 ({type_mandat})" if est_pres else type_mandat,
            "date_depot": date_depot,
            "url_hatvp": f"https://hatvp.fr{urllib.parse.quote(prenom.lower() + '-' + nom.lower())}",
            "participations_financieres": participations,
            "activites_consultant": consultants,
            "mandats_declares": mandats_decl,
            "activite_conjoint": conjoint
        }

    # Priorité absolue aux candidats présidentiels + échantillon parlementaire (retirer [:80] pour tout scanner)
    items_tries = sorted(elus_by_id.values(), key=lambda x: (0 if x["est_pres2027"] else 1, x["nom"]))[:80]
    results = []

    for elu in items_tries:
        mandats_rne = check_entreprise_api(elu["nom"], elu["prenom"])
        niveau, libelle, alertes = evaluate_elu(elu, mandats_rne)
        q_in = urllib.parse.quote(f'site:linkedin.com "{elu["prenom"]} {elu["nom"]}"')
        q_pr = urllib.parse.quote(f'"{elu["prenom"]} {elu["nom"]}" conflit d\'intérêts OR HATVP')

        results.append({
            "titre": f"{elu['prenom']} {elu['nom'].upper()}",
            "sous_titre": f"{elu['mandat']} • HATVP du {elu['date_depot']}",
            "est_pres2027": elu["est_pres2027"],
            "niveau": niveau,
            "libelle": libelle,
            "alertes": alertes,
            "liens": [
                {"label": "Fiche HATVP", "url": elu["url_hatvp"]},
                {"label": "Annuaire Entreprises", "url": f"https://data.gouv.fr{urllib.parse.quote(elu['prenom'] + ' ' + elu['nom'])}"},
                {"label": "OSINT LinkedIn", "url": f"https://google.com{q_in}"},
                {"label": "Archives Presse", "url": f"https://google.com{q_pr}"}
            ]
        })
        time.sleep(0.2)

    ordre = {"rouge": 0, "orange": 1, "vert": 2}
    results.sort(key=lambda x: (ordre[x["niveau"]], 0 if x["est_pres2027"] else 1, x["titre"]))

    os.makedirs("docs", exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump({"updated_at": datetime.utcnow().strftime("%d/%m/%Y à %H:%M UTC"), "items": results}, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
