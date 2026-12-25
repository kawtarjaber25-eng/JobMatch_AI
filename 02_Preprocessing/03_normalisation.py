import pandas as pd
import re
from pathlib import Path

# ==========================================
# 1. CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parent

INPUT_DIR = BASE_DIR / "data_intermediaires"

fichier_entree = INPUT_DIR / "offres_nettoyees.xlsx"
fichier_sortie = INPUT_DIR / "offres_normalisees.xlsx"


# ==========================================
# 2. CHARGEMENT DES DONNEES
# ==========================================

print("Chargement des données...")

df = pd.read_excel(fichier_entree)

print("Nombre d'offres :", len(df))


# ==========================================
# 3. NORMALISATION DES TEXTES
# ==========================================

print("\nNormalisation des textes...")

colonnes_texte = [
    "titre",
    "entreprise",
    "ville",
    "pays",
    "source_collecte",
    "site_origine",
    "description",
    "secteur",
    "fonction",
    "experience"
]

for col in colonnes_texte:

    df[col] = df[col].apply(
        lambda x: re.sub(r"\s+", " ", str(x)).strip()
        if pd.notna(x) else None
    )

    df[col] = df[col].replace("", None)


# ==========================================
# 4. EXTRACTION DES LOCALISATIONS
# ==========================================

print("\nVérification des localisations...")

def extraire_localisation(titre):

    if pd.isna(titre):
        return None, None

    match = re.search(
        r"\|\s*(.*?)\s*\((.*?)\)\s*$",
        str(titre)
    )

    if match:
        ville = match.group(1).strip()
        pays = match.group(2).strip()

        return ville, pays

    return None, None


for index, row in df.iterrows():

    ville_extraite, pays_extrait = extraire_localisation(
        row["titre"]
    )

    # Compléter uniquement les informations manquantes
    if pd.isna(row["ville"]) and ville_extraite:
        df.at[index, "ville"] = ville_extraite

    if pd.isna(row["pays"]) and pays_extrait:
        df.at[index, "pays"] = pays_extrait

    # Supprimer la localisation du titre uniquement
    # si elle a été reconnue dans le format attendu
    if ville_extraite and pays_extrait:
        df.at[index, "titre"] = re.sub(
            r"\s*\|\s*.*?\s*\(.*?\)\s*$",
            "",
            str(row["titre"])
        ).strip()


# ==========================================
# 5. NORMALISATION DES PAYS
# ==========================================

print("\nNormalisation des pays...")

pays_mapping = {
    "morocco": "Maroc",
    "ma": "Maroc",
    "maroc": "Maroc",
    "fr": "France",
    "france": "France",
    "united states": "États-Unis",
    "usa": "États-Unis",
    "uk": "Royaume-Uni",
    "united kingdom": "Royaume-Uni"
}

df["pays"] = df["pays"].apply(
    lambda x: pays_mapping.get(str(x).strip().lower(), x)
    if pd.notna(x) else None
)


# ==========================================
# 6. NORMALISATION DES VILLES
# ==========================================

print("\nNormalisation des villes...")

def normaliser_ville(ville):

    if pd.isna(ville):
        return None

    ville = str(ville).strip()

    return ville.title()


df["ville"] = df["ville"].apply(normaliser_ville)
# Correction des villes contenant plusieurs informations

df["ville"] = df["ville"].replace({
    "Rabat, Rabat-Salé-Kénitra, Maroc": "Rabat"
})

# ==========================================
# 7. NORMALISATION DES ENTREPRISES
# ==========================================

print("\nNormalisation des entreprises...")

df["entreprise"] = df["entreprise"].apply(
    lambda x: str(x).strip() if pd.notna(x) else None
)


# ==========================================
# 8. CONTROLE FINAL
# ==========================================

print("\n========== RESULTAT NORMALISATION ==========")

print("Nombre total d'offres :", len(df))

print("\nValeurs manquantes :")

print(df.isnull().sum())

print("\nAperçu des localisations :")

print(
    df[["titre", "ville", "pays"]].head(15).to_string(index=False)
)


# ==========================================
# 9. EXPORTATION
# ==========================================

df.to_excel(
    fichier_sortie,
    index=False
)

print("\nFichier normalisé créé avec succès !")
print(fichier_sortie)