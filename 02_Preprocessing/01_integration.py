import pandas as pd
import re
import hashlib
from pathlib import Path

# ==========================================
# 1. CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent

EXTRACTION_DIR = BASE_DIR / "01_Extraction"

OUTPUT_DIR = Path(__file__).resolve().parent / "data_intermediaires"

OUTPUT_DIR.mkdir(exist_ok=True)

fichier_api = EXTRACTION_DIR / "data_brutes" / "offres.xlsx"
fichier_rekrute = EXTRACTION_DIR / "data_brutes" / "offres_rekrute.xlsx"


# ==========================================
# 2. CHARGEMENT DES DONNEES
# ==========================================

print("Chargement des fichiers...")

df_api = pd.read_excel(fichier_api)
df_rekrute = pd.read_excel(fichier_rekrute)

print("Offres API :", len(df_api))
print("Offres Rekrute :", len(df_rekrute))


# ==========================================
# 3. FONCTIONS D'EXTRACTION
# ==========================================

def generer_id(lien):

    if pd.isna(lien):
        return None

    return hashlib.sha256(
        str(lien).encode("utf-8")
    ).hexdigest()[:16]


def extraire_localisation(titre):

    match = re.search(
        r"\|\s*(.*?)\s*\((.*?)\)\s*$",
        str(titre)
    )

    if match:
        return match.group(1).strip(), match.group(2).strip()

    return None, None


def extraire_date(texte):

    match = re.search(
        r"Publication\s*:\s*du\s*\|\s*(\d{2}/\d{2}/\d{4})",
        str(texte),
        re.IGNORECASE
    )

    if match:
        return match.group(1)

    return None


def extraire_champ(texte, champ):

    pattern = (
        rf"{champ}\s*:\s*\|\s*(.*?)"
        rf"(?=\s*\||$)"
    )

    match = re.search(
        pattern,
        str(texte),
        re.IGNORECASE
    )

    return match.group(1).strip() if match else None


def extraire_description(texte):

    texte = str(texte)

    texte = re.sub(
        r"Lancer 4K\s*\|\s*",
        "",
        texte,
        flags=re.IGNORECASE
    )

    texte = re.split(
        r"\|\s*Publication\s*:",
        texte,
        maxsplit=1,
        flags=re.IGNORECASE
    )[0]

    return texte.strip()


def extraire_entreprise(texte):

    texte = str(texte)

    match = re.search(
        r"\|\s*([^|]+?)\s+"
        r"(?:recherche|recrute|recrutement)\b",
        texte,
        re.IGNORECASE
    )

    if match:
        entreprise = match.group(1).strip()

        # Sites web qui ne doivent pas être considérés
        # comme des entreprises
        sites_web = [
            "rekrute",
            "linkedin",
            "indeed",
            "bayt",
            "talent.com"
        ]

        if entreprise.lower() in sites_web:
            return None

        return entreprise

    return None
def verifier_entreprise(valeur):

    if pd.isna(valeur):
        return None

    valeur = str(valeur).strip()

    sites_web = [
        "rekrute",
        "linkedin",
        "indeed",
        "bayt",
        "talent.com"
    ]

    if valeur.lower() in sites_web:
        return None

    return valeur if valeur else None


# ==========================================
# 4. PREPARATION JSEARCH API
# ==========================================

df_api = df_api.copy()

df_api = df_api.rename(columns={
    "date": "date_publication",
    "source": "site_origine"
})

df_api["source_collecte"] = "JSearch API"

# Identifiant unique
df_api["id_offre"] = df_api["lien"].apply(generer_id)

# Les colonnes absentes sont créées
colonnes = [
    "id_offre",
    "titre",
    "entreprise",
    "ville",
    "pays",
    "source_collecte",
    "site_origine",
    "date_publication",
    "lien",
    "description",
    "secteur",
    "fonction",
    "experience"
]

for col in colonnes:

    if col not in df_api.columns:
        df_api[col] = None


# ==========================================
# 5. PREPARATION REKRUTE
# ==========================================

df_rekrute = df_rekrute.copy()

# Source de collecte
df_rekrute["source_collecte"] = "Rekrute Web Scraping"

df_rekrute["site_origine"] = "Rekrute"

# Extraction des informations
df_rekrute["date_publication"] = (
    df_rekrute["carte"].apply(extraire_date)
)

df_rekrute["description"] = (
    df_rekrute["carte"].apply(extraire_description)
)

df_rekrute["entreprise"] = (
    df_rekrute["carte"].apply(extraire_entreprise)
)

df_rekrute["secteur"] = (
    df_rekrute["carte"].apply(
        lambda x: extraire_champ(x, "Secteur d'activité")
    )
)

df_rekrute["fonction"] = (
    df_rekrute["carte"].apply(
        lambda x: extraire_champ(x, "Fonction")
    )
)

df_rekrute["experience"] = (
    df_rekrute["carte"].apply(
        lambda x: extraire_champ(x, "Expérience requise")
    )
)

# Extraction ville et pays
localisations = df_rekrute["titre"].apply(
    extraire_localisation
)

df_rekrute["ville"] = localisations.apply(
    lambda x: x[0]
)

df_rekrute["pays"] = localisations.apply(
    lambda x: x[1]
)

# Suppression de la localisation dans le titre
df_rekrute["titre"] = df_rekrute["titre"].str.replace(
    r"\s*\|\s*.*$",
    "",
    regex=True
)

# Identifiant unique
df_rekrute["id_offre"] = (
    df_rekrute["lien"].apply(generer_id)
)


# ==========================================
# 6. NORMALISATION DES PAYS
# ==========================================

pays_mapping = {
    "Morocco": "Maroc",
    "MA": "Maroc",
    "FR": "France",
    "France": "France"
}

for df in [df_api, df_rekrute]:

    df["pays"] = df["pays"].replace(pays_mapping)


# ==========================================
# 7. HARMONISATION DES COLONNES
# ==========================================

for col in colonnes:

    if col not in df_rekrute.columns:
        df_rekrute[col] = None

    if col not in df_api.columns:
        df_api[col] = None

df_api = df_api[colonnes]
df_rekrute = df_rekrute[colonnes]

# Vérification des noms des entreprises
df_api["entreprise"] = (
    df_api["entreprise"].apply(verifier_entreprise)
)

df_rekrute["entreprise"] = (
    df_rekrute["entreprise"].apply(verifier_entreprise)
)
# ==========================================
# 8. INTEGRATION DES DEUX SOURCES
# ==========================================

df_final = pd.concat(
    [df_api, df_rekrute],
    ignore_index=True
)


# ==========================================
# 9. CONVERSION DES DATES
# ==========================================

# Conversion des dates en format datetime
df_final["date_publication"] = pd.to_datetime(
    df_final["date_publication"],
    errors="coerce",
    utc=True
)

# Suppression du fuseau horaire pour compatibilité Excel
df_final["date_publication"] = (
    df_final["date_publication"].dt.tz_localize(None)
)


# ==========================================
# 10. CONTROLE DES DONNEES
# ==========================================

print("\n========== RESULTAT DE L'INTEGRATION ==========")

print("Total des offres :", len(df_final))

print("\nRépartition par source de collecte :")

print(
    df_final["source_collecte"].value_counts()
)

print("\nRépartition par site d'origine :")

print(
    df_final["site_origine"].value_counts()
)

print("\nValeurs manquantes :")

print(
    df_final.isnull().sum()
)

print("\nAperçu :")

print(
    df_final[
        ["titre", "entreprise", "ville",
         "pays", "source_collecte", "site_origine"]
    ].head(10)
)
print("\n========== VERIFICATION DES ENTREPRISES ==========")

print("Entreprises manquantes :",
      df_final["entreprise"].isna().sum())

print("\nEntreprises extraites :")

print(
    df_final[
        ["titre", "entreprise", "site_origine"]
    ].head(15).to_string(index=False)
)

# ==========================================
# 11. EXPORTATION
# ==========================================

fichier_sortie = OUTPUT_DIR / "offres_integrees.xlsx"

df_final.to_excel(
    fichier_sortie,
    index=False
)

print("\nFichier créé avec succès !")
print(fichier_sortie)