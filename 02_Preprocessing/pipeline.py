"""Pipeline complet d'intégration, nettoyage, normalisation et transformation.

Enchaîne de façon reproductible (sans jamais écraser les données brutes) :
  1. Intégration de toutes les sources (JSearch RapidAPI, Rekrute, fichiers historiques)
  2. Nettoyage des textes et déduplication intelligente
  3. Normalisation unifiée des dates / villes / pays / secteurs / expériences
  4. Traitement prudent des valeurs manquantes (preuves explicites uniquement)
  5. Transformation : compétences, niveau, contrat, complétude, domaine par règles

Sortie principale : data_intermediaires/offres_preprocessees.xlsx
Sortie qualité    : data_intermediaires/rapport_qualite.xlsx

Usage :
    python pipeline.py
"""
import hashlib
import re
import sys
import unicodedata
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
from config import (  # noqa: E402
    COMPETENCES, DATA_BRUNES, DATA_INTERMEDIAIRES, DOMAINE_KEYWORDS,
    PAYS_MAP, SCHEMA_FINAL, SECTEUR_MAP, VILLE_MAP, VILLES_MAROC,
)

SORTIE = DATA_INTERMEDIAIRES / "offres_preprocessees.xlsx"
RAPPORT = DATA_INTERMEDIAIRES / "rapport_qualite.xlsx"
COLLECTE = pd.Timestamp.now().normalize()
SITES = ("rekrute", "linkedin", "indeed", "bayt", "talent.com", "glassdoor", "monster")


# ---------------------------------------------------------------------------
# Utilitaires texte
# ---------------------------------------------------------------------------
def est_manquant(v):
    if v is None or v is pd.NA:
        return True
    try:
        if pd.isna(v):
            return True
    except (TypeError, ValueError):
        pass
    return str(v).strip().lower() in ("", "nan", "none", "null", "n/a", "na", "-")


def texte_propre(v):
    if est_manquant(v):
        return None
    s = str(v)
    s = "".join(c if c.isprintable() or c in "\n\t" else " " for c in s)
    s = re.sub(r"\s+", " ", s).strip()
    return s or None


def sans_accents(s):
    return "".join(c for c in unicodedata.normalize("NFKD", str(s))
                   if not unicodedata.combining(c))


def cle_id(lien, titre, entreprise):
    base = texte_propre(lien) or f"{texte_propre(titre)}|{texte_propre(entreprise)}"
    return hashlib.sha256(base.strip().lower().encode("utf-8")).hexdigest()[:16]


# ---------------------------------------------------------------------------
# Parsing de la carte Rekrute
# ---------------------------------------------------------------------------
def champ_carte(carte, champ):
    m = re.search(rf"{re.escape(champ)}\s*:\s*\|\s*(.*?)(?=\s*\||$)",
                  str(carte), flags=re.IGNORECASE)
    return texte_propre(m.group(1)) if m else None


def date_carte(carte):
    m = re.search(r"Publication\s*:\s*du\s*\|\s*(\d{1,2}/\d{1,2}/\d{4}|\d{4}-\d{2}-\d{2})",
                  str(carte), flags=re.IGNORECASE)
    return m.group(1) if m else None


def description_carte(carte, titre):
    s = str(carte)
    s = re.sub(r"^Lancer\s*4K\s*\|\s*", "", s, flags=re.IGNORECASE)
    s = re.split(r"\|\s*Publication\s*:", s, maxsplit=1, flags=re.IGNORECASE)[0]
    if titre:
        s = re.sub(r"^\s*" + re.escape(str(titre)) + r"\s*\|?", "", s, flags=re.IGNORECASE)
    s = re.sub(r"^\s*\|\s*", "", s)
    return texte_propre(s) or None


def entreprise_carte(carte):
    m = re.search(r"\|\s*([^|]{2,80}?)\s+(?:recherche|recrute|recrutement)\b",
                  str(carte), flags=re.IGNORECASE)
    if not m:
        return None
    val = texte_propre(m.group(1))
    if val and val.casefold() not in SITES:
        return val
    return None


def localisation_titre(titre):
    """Extrait « | Ville (Pays) » du titre Rekrute et retire ce suffixe."""
    if est_manquant(titre):
        return None, None, None
    m = re.search(r"\s*\|\s*(.*?)\s*\(([^()]*)\)\s*$", str(titre))
    if not m:
        return None, None, texte_propre(titre)
    return texte_propre(m.group(1)), texte_propre(m.group(2)), texte_propre(str(titre)[:m.start()])


# ---------------------------------------------------------------------------
# Normalisation des dates (formats hétérogènes -> date civile unique YYYY-MM-DD)
# ---------------------------------------------------------------------------
RELATIVE_UNITES = {
    "minute": 1 / 1440, "min": 1 / 1440, "minutes": 1 / 1440,
    "heure": 1 / 24, "heures": 1 / 24, "hour": 1 / 24, "hours": 1 / 24,
    "jour": 1, "jours": 1, "day": 1, "days": 1,
    "semaine": 7, "semaines": 7, "week": 7, "weeks": 7,
    "mois": 30, "month": 30, "months": 30,
    "an": 365, "ans": 365, "year": 365, "years": 365,
}


def normaliser_date(valeur, reference=None):
    """Retourne (Timestamp ou NaT, statut). Ne devine jamais une date absente."""
    reference =reference or COLLECTE
    if est_manquant(valeur):
        return pd.NaT, "Manquante"

    if isinstance(valeur, (datetime, pd.Timestamp, np.datetime64)):
        ts = pd.Timestamp(valeur)
        if ts.tzinfo is not None:
            ts = ts.tz_convert("UTC").tz_localize(None)
        return ts.normalize(), "OK"

    if isinstance(valeur, (int, float)) and 20000 < float(valeur) < 80000:
        try:
            ts = pd.to_datetime(float(valeur), unit="D", origin="1899-12-30")
            return ts.normalize(), "OK"
        except (ValueError, OverflowError):
            return pd.NaT, "Invalide"

    s = texte_propre(valeur)
    if not s:
        return pd.NaT, "Manquante"
    s_low = sans_accents(s).casefold()

    if s_low in ("aujourd'hui", "aujourdhui", "today", "ce jour"):
        return pd.Timestamp(reference).normalize(), "Relative (estimée)"
    if s_low in ("hier", "yesterday"):
        return pd.Timestamp(reference).normalize() - timedelta(days=1), "Relative (estimée)"

    m = re.search(r"(?:il y a|depuis|ya)\s*(\d+)\s*([a-z]+)", s_low)
    if not m:
        m = re.search(r"(\d+)\s*([a-z]+)\s+ago", s_low)
    if m and m.group(2) in RELATIVE_UNITES:
        jours = int(m.group(1)) * RELATIVE_UNITES[m.group(2)]
        return (pd.Timestamp(reference).normalize() - timedelta(days=jours)).normalize(), "Relative (estimée)"

    # Formats ISO (UTC ou naïf) puis dd/mm/yyyy et texte anglais/français
    if re.match(r"^\d{4}-\d{2}-\d{2}", s):
        ts = pd.to_datetime(s, errors="coerce", format="ISO8601", utc=True)
        if pd.notna(ts):
            return ts.tz_localize(None).normalize(), "OK"
    ts = pd.to_datetime(s, errors="coerce", dayfirst=True, utc=False)
    if pd.isna(ts):
        return pd.NaT, "Invalide"
    if getattr(ts, "tzinfo", None) is not None:
        ts = ts.tz_convert("UTC").tz_localize(None)
    return ts.normalize(), "OK"


# ---------------------------------------------------------------------------
# Normalisations métier
# ---------------------------------------------------------------------------
def normaliser_pays(v):
    v = texte_propre(v)
    return PAYS_MAP.get(sans_accents(v).casefold(), v) if v else None


def normaliser_ville(v):
    v = texte_propre(v)
    if not v:
        return None
    return VILLE_MAP.get(sans_accents(v).casefold(), v)


def normaliser_secteur(v):
    v = texte_propre(v)
    if not v:
        return None
    return SECTEUR_MAP.get(sans_accents(v).casefold(), v)


def normaliser_experience(v):
    v = texte_propre(v)
    if not v:
        return None
    v = v.replace("–", "-").replace("—", "-")
    v = re.sub(r"\b(\d+)\s*\+\s*(?:ans?|years?)?\b", r"\1 ans et plus", v, flags=re.I)
    v = re.sub(r"\b(\d+)\s*(?:à|a|-|to)\s*(\d+)\s*(?:ans?|years?)?\b", r"\1 à \2 ans", v, flags=re.I)
    if re.fullmatch(r"\d+", v):
        v = f"{v} ans"
    return texte_propre(v)


def extraire_experience_explicite(texte):
    patterns = [
        r"\b(?:minimum|min\.?|au moins|at least)\s*(\d+\s*(?:à|a|-|to)\s*\d+|\d+\s*\+?)\s*(?:ans?|years?)\b",
        r"\b(\d+\s*(?:à|a|-|to)\s*\d+|\d+\s*\+?)\s*(?:ans?|years?)\s*(?:d'exp[ée]rience|of experience)\b",
        r"\b(?:exp[ée]rience|experience)\s*(?:de|of)?\s*(\d+\s*(?:à|a|-|to)\s*\d+|\d+\s*\+?)\s*(?:ans?|years?)\b",
    ]
    for pat in patterns:
        m = re.search(pat, texte, flags=re.I)
        if m:
            val = m.group(1).strip().replace("to", "à").replace("-", " à ")
            val = re.sub(r"\s+", " ", val)
            return normaliser_experience(val + (" ans et plus" if "+" in val else " ans"))
    return None


def niveau_experience(titre, experience):
    t = sans_accents(str(titre or "")).casefold()
    e = sans_accents(str(experience or "")).casefold()
    if re.search(r"\b(stage|stagiaire|pfE|intern)\b", t):
        return "Stage"
    if re.search(r"\b(alternance|alternant|apprentissage)\b", t):
        return "Alternance"
    if re.search(r"\b(junior|debutant|graduate|jeune diplome)\b", t):
        return "Junior"
    if re.search(r"\b(senior|sénior|expert|lead|principal|manager|directeur)\b", t):
        return "Senior"
    m = re.search(r"(\d+)\s*ans", e)
    if m:
        return "Senior" if int(m.group(1)) >= 5 else "Junior"
    return "Non précisé"


def type_contrat(texte):
    t = sans_accents(str(texte or "")).casefold()
    for label, pat in [
        ("Stage", r"\bstage\b|\bstagiaire\b|\binternship\b"),
        ("Alternance", r"\balternance\b|\balternant\b"),
        ("CDI", r"\bcdi\b|\bcontrat a duree indeterminee\b|\bpermanent\b"),
        ("CDD", r"\bcdd\b|\bcontrat a duree determinee\b"),
        ("Freelance", r"\bfreelance\b|\bindependent\b|\bconsultant externe\b"),
    ]:
        if re.search(pat, t):
            return label
    return "Non précisé"


def detecting_ville_pays(texte):
    """Ne renvoie une ville/pays que si le nom apparaît explicitement."""
    t = sans_accents(texte).casefold()
    ville = None
    for v in sorted(VILLES_MAROC, key=len, reverse=True):
        if re.search(r"(?<![a-z])" + re.escape(sans_accents(v).casefold()) + r"(?![a-z])", t):
            ville = v
            break
    pays = None
    for cle, label in PAYS_MAP.items():
        if cle in ("ma", "fr", "tn", "be", "us", "uk", "gb", "ca", "es", "de", "mar", "uae"):
            continue
        if re.search(r"(?<![a-z])" + re.escape(cle) + r"(?![a-z])", t):
            pays = label
            break
    return ville, pays


def detecter_competences(texte):
    if not texte:
        return [], 0
    t = sans_accents(texte).casefold()
    trouvees = []
    for comp in COMPETENCES:
        motif = r"(?<![a-z0-9])" + re.escape(sans_accents(comp).casefold()) + r"(?![a-z0-9])"
        if re.search(motif, t):
            trouvees.append(comp)
    # Déduplication insensible à la casse (ex. Paie présent 2 fois)
    vues, uniques = set(), []
    for c in trouvees:
        if c.casefold() not in vues:
            vues.add(c.casefold())
            uniques.append(c)
    return uniques, len(uniques)


def domaine_par_regles(texte):
    """Règles de référence : ne retourne un domaine que si un seul domaine matche."""
    t = sans_accents(texte).casefold()
    scores = {}
    for domaine, mots in DOMAINE_KEYWORDS.items():
        if domaine == "Autre / Non classé":
            continue
        score = sum(1 for mot in mots if re.search(
            r"(?<![a-z])" + re.escape(sans_accents(mot).casefold()) + r"(?![a-z])", t))
        if score:
            scores[domaine] = score
    if not scores:
        return None, 0.0
    ordonnes = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    if len(ordonnes) > 1 and ordonnes[0][1] == ordonnes[1][1]:
        return None, 0.0  # ambigu -> laissé au ML / LLM
    confiance = min(0.95, 0.55 + 0.12 * ordonnes[0][1])
    return ordonnes[0][0], round(confiance, 2)


# ---------------------------------------------------------------------------
# Intégration des sources
# ---------------------------------------------------------------------------
def charger_bruts():
    fichiers = sorted(f for f in DATA_BRUNES.glob("*.xlsx")
                      if not f.name.startswith("rapport_"))
    if not fichiers:
        raise FileNotFoundError(f"Aucun fichier Excel dans {DATA_BRUNES}")
    frames = []
    for f in fichiers:
        df = pd.read_excel(f)
        df["_fichier_origine"] = f.name
        frames.append(df)
        print(f"  - {f.name}: {len(df)} lignes")
    return pd.concat(frames, ignore_index=True)


def integrer(df):
    lignes = []
    for _, r in df.iterrows():
        carte = texte_propre(r.get("carte"))
        titre_brut = texte_propre(r.get("titre"))

        # Détermination de la source
        fichier = str(r.get("_fichier_origine", ""))
        est_rekrute = "carte" in r.index and not est_manquant(r.get("carte"))
        source_collecte = "Rekrute Web Scraping" if est_rekrute else "JSearch RapidAPI"
        site_origine = texte_propre(r.get("source")) or ("Rekrute" if est_rekrute else "JSearch")

        ville = normaliser_ville(r.get("ville"))
        pays = normaliser_pays(r.get("pays"))
        titre = titre_brut
        description = texte_propre(r.get("description"))
        entreprise = texte_propre(r.get("entreprise"))
        secteur = texte_propre(r.get("secteur"))
        fonction = texte_propre(r.get("fonction"))
        experience = texte_propre(r.get("experience"))
        date_brute = texte_propre(r.get("date"))

        if est_rekrute:
            ville_t, pays_t, titre = localisation_titre(titre_brut)
            ville, pays = normaliser_ville(ville_t), normaliser_pays(pays_t)
            date_brute = date_carte(carte) or date_brute
            description = description_carte(carte, titre_brut) or description
            entreprise = entreprise or entreprise_carte(carte)
            secteur = secteur or champ_carte(carte, "Secteur d'activité")
            fonction = fonction or champ_carte(carte, "Fonction")
            experience = experience or champ_carte(carte, "Expérience requise")

        if entreprise and entreprise.casefold() in SITES:
            entreprise = None

        lignes.append({
            "id_offre": cle_id(r.get("lien"), titre, entreprise),
            "titre": titre,
            "entreprise": entreprise,
            "ville": normaliser_ville(ville),
            "pays": normaliser_pays(pays),
            "source_collecte": source_collecte,
            "site_origine": site_origine,
            "mot_cle_source": texte_propre(r.get("mot_cle_source"))
                              or texte_propre(r.get("categorie_source")),
            "date_originale": date_brute,
            "lien": texte_propre(r.get("lien")),
            "description": description,
            "secteur": normaliser_secteur(secteur),
            "fonction": texte_propre(fonction),
            "experience": normaliser_experience(experience),
            "date_collecte": COLLECTE,
        })
    return pd.DataFrame(lignes)


def dedupliquer(df):
    avant = len(df)
    df = df.copy()

    # Suppression des doublons uniquement par lien valide
    if "lien" in df.columns:
        liens = df["lien"].fillna("").astype(str).str.strip()
        avec_lien = liens.ne("")

        # Offres avec lien
        df_avec = df.loc[avec_lien].copy()
        df_avec["_lien_temp"] = liens.loc[avec_lien]

        df_avec = df_avec.drop_duplicates(
            subset=["_lien_temp"],
            keep="first"
        ).drop(columns=["_lien_temp"])

        # Offres sans lien : on les conserve
        df_sans = df.loc[~avec_lien].copy()

        df = pd.concat(
            [df_avec, df_sans],
            ignore_index=True
        )

    print(f"  Doublons supprimés : {avant - len(df)}")

    return df.reset_index(drop=True)
def enrichir(df):
    manquants_avant = df.isna().sum()
    dates_statuts, remplissages = [], []

    for col in ("date_publication", "competences_detectees", "nombre_competences",
                "longueur_description", "niveau_experience", "type_contrat",
                "domaine_regles", "confiance_regles"):
        if col not in df.columns:
            df[col] = None

    for i, row in df.iterrows():
        texte = " ".join(str(row.get(c) or "") for c in ("titre", "description", "secteur", "fonction"))
        # Dates
        dt, statut = normaliser_date(row.get("date_originale"))
        df.at[i, "date_publication"] = dt
        dates_statuts.append(statut)

        # Valeurs manquantes : preuves explicites uniquement
        if est_manquant(row.get("ville")) or est_manquant(row.get("pays")):
            v, p = detecting_ville_pays(texte)
            if est_manquant(row.get("ville")) and v:
                df.at[i, "ville"] = v
                remplissages.append((row["id_offre"], "ville", v, "Nom de ville explicite"))
            if est_manquant(row.get("pays")) and p:
                df.at[i, "pays"] = p
                remplissages.append((row["id_offre"], "pays", p, "Nom de pays explicite"))
        if est_manquant(row.get("pays")) and not est_manquant(row.get("ville")):
            df.at[i, "pays"] = "Maroc" if row["ville"] in VILLES_MAROC else None

        if est_manquant(row.get("experience")):
            exp = extraire_experience_explicite(texte)
            if exp:
                df.at[i, "experience"] = exp
                remplissages.append((row["id_offre"], "experience", exp, "Durée explicite dans le texte"))

        # Transformation
        comp, nb = detecter_competences(texte)
        df.at[i, "competences_detectees"] = ", ".join(comp) if comp else None
        df.at[i, "nombre_competences"] = nb
        df.at[i, "longueur_description"] = len(str(row.get("description") or ""))
        df.at[i, "niveau_experience"] = niveau_experience(row.get("titre"), row.get("experience"))
        df.at[i, "type_contrat"] = type_contrat(texte)
        dom, conf = domaine_par_regles(texte)
        df.at[i, "domaine_regles"] = dom
        df.at[i, "confiance_regles"] = conf

    df["date_statut"] = dates_statuts

    # Score de complétude sur les champs clés
    champs = ["titre", "entreprise", "ville", "pays", "date_publication",
              "lien", "description", "secteur", "experience", "domaine_regles"]
    df["completude"] = (df[champs].notna().sum(axis=1) / len(champs) * 100).round(1)
    df["a_verifier"] = (
        df["date_statut"].isin(["Invalide", "Manquante", "Relative (estimée)"])
        | df["entreprise"].isna()
        | df["domaine_regles"].isna()
    )
    return df, manquants_avant, pd.DataFrame(
        remplissages, columns=["id_offre", "colonne", "valeur", "preuve"]
    )


def main():
    DATA_INTERMEDIAIRES.mkdir(parents=True, exist_ok=True)
    print("1) Chargement des données brutes...")
    brut = charger_bruts()
    print(f"  Total brut : {len(brut)} lignes")

    print("2) Intégration et harmonisation...")
    df = integrer(brut)
    print("3) Déduplication...")
    df = dedupliquer(df)

    print("4) Normalisation, traitement des manquants et transformation...")
    df, manquants_avant, remplissages = enrichir(df)

    colonnes = [c for c in SCHEMA_FINAL if c in df.columns] + [
        c for c in ("domaine_regles", "confiance_regles") if c in df.columns
    ]
    df = df[colonnes].sort_values(
        "date_publication", ascending=False, na_position="last"
    ).reset_index(drop=True)

    df.to_excel(SORTIE, index=False)

    # Rapport qualité multi-feuilles
    bilan = pd.DataFrame({
        "Indicateur": [
            "Lignes brutes", "Offres après déduplication", "Colonnes",
            "Dates valides", "Dates relatives (estimées)", "Dates manquantes", "Dates invalides",
            "Valeurs complétées avec preuve", "Offres à vérifier",
            "Complétude moyenne (%)", "Domaine déterminé par règles",
        ],
        "Valeur": [
            len(brut), len(df), len(df.columns),
            int((df["date_statut"] == "OK").sum()),
            int((df["date_statut"] == "Relative (estimée)").sum()),
            int((df["date_statut"] == "Manquante").sum()),
            int((df["date_statut"] == "Invalide").sum()),
            len(remplissages), int(df["a_verifier"].sum()),
            round(df["completude"].mean(), 1) if len(df) else 0,
            int(df["domaine_regles"].notna().sum()),
        ],
    })
    manquants = pd.DataFrame({
        "Colonne": manquants_avant.index,
        "Manquants_apres": [int(df[c].isna().sum()) if c in df.columns else 0
                            for c in manquants_avant.index],
    })
    with pd.ExcelWriter(RAPPORT, engine="openpyxl") as writer:
        bilan.to_excel(writer, sheet_name="Bilan", index=False)
        manquants.to_excel(writer, sheet_name="Valeurs_manquantes", index=False)
        remplissages.to_excel(writer, sheet_name="Completions_prouvees", index=False)
        df[df["date_statut"] != "OK"][
            ["id_offre", "titre", "date_originale", "date_statut"]
        ].to_excel(writer, sheet_name="Dates_anormales", index=False)
        df[df["a_verifier"]][
            ["id_offre", "titre", "entreprise", "date_publication", "date_statut", "domaine_regles"]
        ].to_excel(writer, sheet_name="A_verifier", index=False)

    print("\n========== BILAN ==========")
    print(bilan.to_string(index=False))
    print(f"\nDataset prêt pour le ML : {SORTIE}")
    print(f"Rapport qualité         : {RAPPORT}")


if __name__ == "__main__":
    main()
