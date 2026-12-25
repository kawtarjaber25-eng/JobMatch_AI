import pandas as pd
import re
from pathlib import Path

# ==========================================
# 1. CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parent

INPUT_DIR = BASE_DIR / "data_intermediaires"

fichier_entree = INPUT_DIR / "offres_normalisees.xlsx"
fichier_sortie = INPUT_DIR / "offres_completees.xlsx"
fichier_rapport = INPUT_DIR / "rapport_completions.xlsx"


# ==========================================
# 2. CHARGEMENT
# ==========================================

print("Chargement des données...")

df = pd.read_excel(fichier_entree)

print("Nombre initial d'offres :", len(df))

# Garder une copie pour comparer les résultats
df_original = df.copy()

# Journal des modifications
modifications = []


# ==========================================
# 3. PREPARATION DES TEXTES
# ==========================================

def obtenir_texte(row):

    titre = str(row["titre"]) if pd.notna(row["titre"]) else ""
    description = (
        str(row["description"])
        if pd.notna(row["description"]) else ""
    )

    return titre + " " + description


# ==========================================
# 4. EXTRACTION DE L'EXPERIENCE
# ==========================================

def extraire_experience(texte):

    texte = str(texte)

    motifs = [
        r"\b(?:minimum|min\.?)\s*(\d+\s*(?:à|-|a)\s*\d+|\d+\s*\+?)\s*ans?\b",
        r"\b(\d+\s*(?:à|-|a)\s*\d+|\d+\s*\+?)\s*ans?\s*(?:d'expérience|d.experience|d'expériences|d.experiences)\b",
        r"\b(\d+\s*(?:to|-)\s*\d+|\d+\s*\+?)\s*years?\s*(?:of experience)?\b",
        r"\b(\d+)\s*ans?\s*(?:minimum|required)\b"
    ]

    for motif in motifs:

        match = re.search(
            motif,
            texte,
            re.IGNORECASE
        )

        if match:
            return match.group(1).strip()

    return None


# ==========================================
# 5. EXTRACTION DES VILLES
# ==========================================

villes_connues = [
    "Casablanca",
    "Rabat",
    "Oujda",
    "Tanger",
    "Marrakech",
    "Agadir",
    "Fes",
    "Fès",
    "Meknes",
    "Meknès",
    "Kenitra",
    "Kénitra",
    "Tetouan",
    "Tétouan",
    "Mohammedia",
    "El Jadida",
    "Laayoune",
    "Dakhla"
]


def extraire_ville(texte):

    texte = str(texte)

    for ville in villes_connues:

        motif = rf"\b{re.escape(ville)}\b"

        if re.search(motif, texte, re.IGNORECASE):
            return ville

    return None


# ==========================================
# 6. TRAITEMENT DES VALEURS MANQUANTES
# ==========================================

print("\nTraitement des valeurs manquantes...")

for index, row in df.iterrows():

    texte = obtenir_texte(row)

    # EXPERIENCE
    if pd.isna(row["experience"]):

        experience = extraire_experience(texte)

        if experience:

            df.at[index, "experience"] = experience

            modifications.append({
                "id_offre": row["id_offre"],
                "colonne": "experience",
                "ancienne_valeur": None,
                "nouvelle_valeur": experience,
                "methode": "Extraction par expression régulière"
            })

    # VILLE
    if pd.isna(row["ville"]):

        ville = extraire_ville(texte)

        if ville:

            df.at[index, "ville"] = ville

            modifications.append({
                "id_offre": row["id_offre"],
                "colonne": "ville",
                "ancienne_valeur": None,
                "nouvelle_valeur": ville,
                "methode": "Extraction depuis titre/description"
            })


# ==========================================
# 7. CONTROLE DES ENTREPRISES
# ==========================================

# Aucune entreprise n'est inventée.
# Les valeurs non identifiées restent manquantes.

print("\nEntreprises encore manquantes :",
      df["entreprise"].isna().sum())


# ==========================================
# 8. BILAN DES VALEURS MANQUANTES
# ==========================================

print("\n========== BILAN FINAL ==========")

bilan = pd.DataFrame({
    "Colonne": df.columns,
    "Manquants_avant": df_original.isna().sum().values,
    "Manquants_apres": df.isna().sum().values
})

print(bilan.to_string(index=False))


# ==========================================
# 9. RAPPORT DES MODIFICATIONS
# ==========================================

df_modifications = pd.DataFrame(
    modifications,
    columns=[
        "id_offre",
        "colonne",
        "ancienne_valeur",
        "nouvelle_valeur",
        "methode"
    ]
)

print("\nNombre de valeurs complétées :",
      len(df_modifications))


# ==========================================
# 10. EXPORTATION
# ==========================================

df.to_excel(
    fichier_sortie,
    index=False
)

with pd.ExcelWriter(fichier_rapport) as writer:

    bilan.to_excel(
        writer,
        sheet_name="Bilan",
        index=False
    )

    df_modifications.to_excel(
        writer,
        sheet_name="Modifications",
        index=False
    )

    df[df["entreprise"].isna()].to_excel(
        writer,
        sheet_name="Entreprises_manquantes",
        index=False
    )

    df[df["ville"].isna()].to_excel(
        writer,
        sheet_name="Villes_manquantes",
        index=False
    )

    df[df["experience"].isna()].to_excel(
        writer,
        sheet_name="Experiences_manquantes",
        index=False
    )


# ==========================================
# 11. RESULTAT FINAL
# ==========================================

print("\n========== TRAITEMENT TERMINE ==========")

print("Offres initiales :", len(df_original))
print("Offres finales :", len(df))

print("Valeurs complétées :", len(df_modifications))

print("\nFichier créé :", fichier_sortie)
print("Rapport créé :", fichier_rapport)