# Vigilance Citoyenne — Observatoire Open Data des Élus et de l'Action Publique

**Vigilance Citoyenne** est un outil open source d'analyse automatisée de données publiques officielles (France & Union européenne). Son objectif est de rendre lisibles, vérifiables et accessibles au grand public les informations dispersées dans les registres de l'État afin de repérer d'éventuelles discordances documentaires, conflits d'intérêts sectoriels, dérives budgétaires ou risques environnementaux liés à l'argent public.

🔗 **Dépôt officiel :** `https://github.com`  
🌐 **Interface web (GitHub Pages) :** `https://github.io`

> **Avertissement juridique et méthodologique :** Cet outil repose exclusivement sur le croisement algorithmique de données publiques officielles. Un indicateur **Orange** ou **Rouge** signale un *croisement sectoriel*, un *écart statistique* ou une *divergence documentaire* nécessitant une vérification contextuelle (homonymie possible, déport oral non encore publié, seuil d'effectif légal, délai administratif). Il ne constitue en aucun cas une accusation ni une qualification pénale.

---

## 1. Architecture Technique (100 % Serverless & Open Source)

Le projet fonctionne sans serveur dédié et sans base de données privée, afin de garantir une transparence totale du code et un hébergement gratuit sur GitHub :

1. **Collecte & Audit chaîné (`scripts/*.py`)** : Six scripts Python interrogent périodiquement les API et fichiers Open Data officiels de l'État et des institutions parlementaires, en croisant les identifiants uniques (**SIREN**) entre les modules.
2. **Automatisation (`.github/workflows/update_data.yml`)** : Une tâche planifiée (*GitHub Actions*) exécute les 6 scripts chaque semaine (le lundi à 6h00 UTC) et met à jour les fichiers structurés dans `docs/*.json`.
3. **Restitution (`docs/index.html`)** : Une interface web statique à 6 onglets hébergée sur **GitHub Pages** affiche les résultats avec un système de feux tricolores, des filtres instantanés et des liens directs vers les documents sources.

---

## 2. Nomenclature des Feux Tricolores (Cadre Légal Sûr)

Afin de respecter strictement la présomption d'innocence et le droit de la presse (loi du 29 juillet 1881), la notation qualifie **l'état de concordance des données publiques**, jamais la probité personnelle des individus ni la réputation commerciale :

| Code | Libellé | Signification méthodologique |
| :--- | :--- | :--- |
| 🟢 **VERT** | **Alignement vérifié** | Les registres officiels concordent. Aucun lien sectoriel direct, écart budgétaire/réglementaire ou alerte environnementale majeure n'a été relevé par l'algorithme. |
| 🟠 **ORANGE** | **Point de vigilance** | Présence d'un lien déclaré dans le cadre légal (activité de conseil, profession du conjoint), d'une stagnation budgétaire après inflation, d'un retard réglementaire ou d'un recours aux crédits carbone nécessitant une lecture contextuelle. |
| 🔴 **ROUGE** | **Alerte de concordance** | Divergence manifeste entre deux sources officielles (mandat actif au Registre des Entreprises absent de la déclaration HATVP), vote non déporté dans un secteur déclaré, marché public élevé sans mise en concurrence, recul budgétaire réel sur une mission prioritaire ou cumul argent public / sites industriels sensibles. |

---

## 3. Les 6 Modules d'Audit et Leurs Règles de Calcul

### Module 1 : Élus, Parlementaires & Candidats Présidentielle 2027 (`scripts/analyze.py`)
* **Sources** : Déclarations d'intérêts et d'activités de la **HATVP** (`hatvp.fr/open-data`), **Annuaire des Entreprises de l'État** (`recherche-entreprises.api.gouv.fr`), Parlement européen (`data.europarl.europa.eu`).
* **Règles d'alerte** :
  * **★ Filtre Présidentielle 2027** : Suivi prioritaire des candidats déclarés ou pressentis (via leurs mandats actuels : maires de grandes villes, présidents d'intercommunalités, anciens ministres, parlementaires) et intégration automatique de leurs déclarations présidentielles dès publication par la HATVP.
  * 🟠 *Point de vigilance* : Déclaration d'activités de consultant, de participations financières ou d'une activité professionnelle du conjoint dans un secteur régulé.
  * 🔴 *Alerte de concordance* : Détection d'un mandat de dirigeant actif dans le Registre National des Entreprises (RNE) ne figurant pas par correspondance directe dans la dernière déclaration HATVP déposée.
* **OSINT assisté (sans scraping)** : L'outil ne procède à aucune aspiration automatisée des réseaux sociaux (conformément au RGPD et aux recommandations de la CNIL). Il génère uniquement des liens de recherche ciblée permettant à l'utilisateur de vérifier manuellement les informations publiques sur l'INPI, LinkedIn ou les archives de presse.

### Module 2 : Audit du Budget de l'État — Priorité Santé & Éducation (`scripts/audit_budget.py`)
* **Sources** : Projets et Lois de Finances (`data.economie.gouv.fr`), Indice des prix à la consommation (**Insee**).
* **Règles d'alerte** :
  * L'algorithme corrige systématiquement les variations budgétaires affichées en euros courants par **l'inflation annuelle réelle** (calcul en euros constants).
  * Les missions **Enseignement scolaire**, **Santé** et **Recherche et enseignement supérieur** bénéficient d'une pondération prioritaire :
    * 🟢 *Vert* : Progression des crédits de paiement supérieure à l'inflation (+0,5 point minimum sur les missions prioritaires).
    * 🟠 *Orange* : Stagnation réelle ou hausse nominale absorbée par l'inflation.
    * 🔴 *Rouge* : Recul du pouvoir d'achat budgétaire (variation inférieure à l'inflation) sur la Santé ou l'Éducation nationale.

### Module 3 : Marchés Publics & Cabinets de Conseil (`scripts/audit_decp.py`)
* **Sources** : Données Essentielles de la Commande Publique (**DECP** — `data.economie.gouv.fr`).
* **Règles d'alerte** :
  * 🟠 *Orange* : Prestations intellectuelles, d'audit, de stratégie ou de communication d'un montant supérieur à **100 000 €**.
  * 🔴 *Rouge* : Contrats supérieurs à **40 000 €** attribués selon une procédure **sans publicité ni mise en concurrence préalables**.
  * *Chaînage* : Exporte automatiquement les numéros **SIREN** des titulaires vers les modules 4 et 6.

### Module 4 : Écologie & Entreprises Bénéficiaires de Commande Publique (`scripts/audit_ecologie.py`)
* **Sources** : Base ouverte des **Bilans d'Émissions de Gaz à Effet de Serre (BEGES)** de l'**ADEME** (`data.ademe.fr`), base des **Installations Classées (ICPE / Seveso)** de **Géorisques** (`georisques.gouv.fr`), chaînée avec les titulaires de marchés publics (`decp_data.json`).
* **Règles d'alerte** :
  * 🟠 *Orange* : Recours déclaré à la compensation carbone (**achat de crédits CO₂**) dans le bilan ADEME, absence de bilan GES publié dans la base ouverte ADEME (sous réserve du seuil légal d'effectif > 500 salariés), ou présence de sites classés surveillés.
  * 🔴 *Rouge* : Entreprise bénéficiaire de marchés publics importants exploitant de multiples sites classés soumis à autorisation préfectorale ou seuil Seveso (renvoi direct vers les arrêtés et inspections sur Géorisques).

### Module 5 : Suivi de l'Application des Lois (`scripts/audit_lois.py`)
* **Sources** : Données ouvertes parlementaires sur le suivi des textes promulgués (`data.senat.fr` / `data.assemblee-nationale.fr`).
* **Règles d'alerte** :
  * 🟢 *Vert* : 100 % des décrets d'application publiés.
  * 🟠 *Orange* : Application partielle plus de 6 mois après la promulgation de la loi.
  * 🔴 *Rouge* : Moins de 50 % des décrets publiés plus d'un an après le vote définitif (loi bloquée au niveau réglementaire).

### Module 6 : Subventions & Statut Juridique des Bénéficiaires (`scripts/audit_aides.py`)
* **Sources** : Fichiers nationaux de la commande publique et des subventions sur `data.gouv.fr` croisés avec l'**API Recherche d'Entreprises** (`recherche-entreprises.api.gouv.fr`).
* **Règles d'alerte** :
  * Vérification automatique du statut administratif actif (`etat_administratif`) et de l'existence légale (SIREN) des structures percevant des fonds publics (alerte 🔴 si la structure apparaît cessée ou radiée).

---

## 4. Limites Connues et Transparence des Angles Morts

Par souci de rigueur, ce projet documente explicitement ce que les données ouvertes **ne permettent pas** de vérifier automatiquement :
1. **Conflits d'intérêts intrafamiliaux élargis** : La loi française impose la déclaration de l'activité professionnelle du conjoint (dont le nom est légalement occulté avant publication par la HATVP), mais n'inclut pas les intérêts des enfants majeurs, parents ou collatéraux. L'état civil n'étant pas en open data, l'outil ne reconstitue aucun arbre généalogique.
2. **Risque d'homonymie** : Le croisement automatique entre la HATVP et le Registre des Entreprises s'effectue sur les nom et prénoms. Des homonymes parfaits peuvent déclencher un faux positif : chaque alerte renvoie systématiquement vers la fiche SIREN officielle pour vérification humaine.
3. **Déports oraux en séance** : Un parlementaire peut s'être déporté oralement lors d'un vote en commission ou en hémicycle sans que cette information soit immédiatement structurée dans le fichier XML public.
4. **Seuils légaux BEGES (ADEME)** : L'obligation de publication d'un bilan GES s'applique aux personnes morales de droit privé employant plus de 500 personnes. L'absence d'une PME de taille inférieure dans la base ADEME ne constitue pas une infraction.

---

## 5. Déploiement et Droit de Rectification

* **Activation sur GitHub** :
  1. Passer le dépôt en visibilité **Public** (*Settings → Danger Zone → Change repository visibility*).
  2. Lancer la première génération des données dans **Actions → Mise à jour des 6 observatoires Open Data → Run workflow**.
  3. Activer l'hébergement dans **Settings → Pages → Deploy from a branch (`main` / `/docs`)**.
