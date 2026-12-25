import pandas as pd
import re
from pathlib import Path

# ==========================================
# 1. CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parent

INPUT_DIR = BASE_DIR / "data_intermediaires"
OUTPUT_DIR = INPUT_DIR

fichier_entree = INPUT_DIR / "offres_integrees.xlsx"

fichier_sortie = OUTPUT_DIR / "offres_nettoyees.xlsx"

fichier_rapport = OUTPUT_DIR / "rapport_nettoyage.xlsx"


# ==========================================
# 2. CHARGEMENT DES DONNEES
# ==========================================

print("Chargement des données...")

df = pd.read_excel(fichier_entree)

print("Nombre initial d'offres :", len(df))


# ==========================================
# 3. NETTOYAGE DES TEXTES
# ==========================================

print("\nNettoyage des textes...")

colonnes_texte = [
    "titre",
    "entreprise",
    "ville",
    "pays",
    "source_collecte",
    "site_origine",
    "lien",
    "description",
    "secteur",
    "fonction",
    "experience"
]

for col in colonnes_texte:

    if col in df.columns:

        df[col] = df[col].apply(
            lambda x: re.sub(r"\s+", " ", str(x)).strip()
            if pd.notna(x) else None
        )

        # Transformer les chaînes vides en valeurs manquantes
        df[col] = df[col].replace("", None)


# ==========================================
# 4. DETECTION DES DOUBLONS EXACTS
# ==========================================

print("\nRecherche des doublons exacts...")

# Doublons basés sur le lien de l'offre
doublons_lien = df[
    df["lien"].notna() &
    df["lien"].duplicated(keep="first")
].copy()

# Doublons basés sur toutes les colonnes
doublons_exacts = df[
    df.duplicated(keep="first")
].copy()

print("Doublons par lien :", len(doublons_lien))
print("Doublons parfaitement identiques :", len(doublons_exacts))

# Suppression des doublons ayant le même lien
df_sans_doublons = df.drop_duplicates(
    subset=["lien"],
    keep="first"
).copy()

print(
    "Offres après suppression des doublons :",
    len(df_sans_doublons)
)


# ==========================================
# 5. DETECTION DES DOUBLONS POTENTIELS
# ==========================================

print("\nRecherche des doublons potentiels...")

# On compare les titres, entreprises et villes
# sans supprimer automatiquement les résultats.

df_sans_doublons["cle_comparaison"] = (
    df_sans_doublons["titre"].fillna("").str.lower().str.strip()
    + "|"
    + df_sans_doublons["entreprise"].fillna("").str.lower().str.strip()
    + "|"
    + df_sans_doublons["ville"].fillna("").str.lower().str.strip()
)

doublons_potentiels = df_sans_doublons[
    df_sans_doublons.duplicated(
        subset=["cle_comparaison"],
        keep=False
    )
].copy()

print(
    "Groupes d'offres potentiellement dupliquées :",
    len(doublons_potentiels)
)

df_sans_doublons.drop(
    columns=["cle_comparaison"],
    inplace=True
)


# ==========================================
# 6. DETECTION DES ANOMALIES
# ==========================================

print("\nDétection des anomalies...")

anomalies = []

for index, row in df_sans_doublons.iterrows():

    # Titre manquant
    if pd.isna(row["titre"]) or str(row["titre"]).strip() == "":
        anomalies.append({
            "id_offre": row["id_offre"],
            "anomalie": "Titre manquant",
            "gravite": "Élevée"
        })

    # Lien manquant
    if pd.isna(row["lien"]) or str(row["lien"]).strip() == "":
        anomalies.append({
            "id_offre": row["id_offre"],
            "anomalie": "Lien manquant",
            "gravite": "Moyenne"
        })

    # Description manquante
    if pd.isna(row["description"]) or str(row["description"]).strip() == "":
        anomalies.append({
            "id_offre": row["id_offre"],
            "anomalie": "Description manquante",
            "gravite": "Moyenne"
        })

    # Description trop courte
    elif len(str(row["description"]).strip()) < 50:
        anomalies.append({
            "id_offre": row["id_offre"],
            "anomalie": "Description trop courte",
            "gravite": "Faible"
        })


df_anomalies = pd.DataFrame(
    anomalies,
    columns=["id_offre", "anomalie", "gravite"]
)

print("Nombre d'anomalies détectées :", len(df_anomalies))


# ==========================================
# 7. CONTROLE DES VALEURS MANQUANTES
# ==========================================

print("\nValeurs manquantes après nettoyage :")

valeurs_manquantes = (
    df_sans_doublons.isnull().sum()
    .reset_index()
)

valeurs_manquantes.columns = [
    "colonne",
    "nombre_manquant"
]


# ==========================================
# 8. RAPPORT DE NETTOYAGE
# ==========================================

rapport_general = pd.DataFrame({
    "Indicateur": [
        "Nombre initial d'offres",
        "Doublons par lien",
        "Doublons parfaitement identiques",
        "Nombre final d'offres",
        "Doublons potentiels détectés",
        "Anomalies détectées"
    ],

    "Valeur": [
        len(df),
        len(doublons_lien),
        len(doublons_exacts),
        len(df_sans_doublons),
        len(doublons_potentiels),
        len(df_anomalies)
    ]
})


# ==========================================
# 9. EXPORTATION DES RESULTATS
# ==========================================

df_sans_doublons.to_excel(
    fichier_sortie,
    index=False
)

with pd.ExcelWriter(fichier_rapport) as writer:

    rapport_general.to_excel(
        writer,
        sheet_name="Bilan",
        index=False
    )

    df_anomalies.to_excel(
        writer,
        sheet_name="Anomalies",
        index=False
    )

    doublons_lien.to_excel(
        writer,
        sheet_name="Doublons_lien",
        index=False
    )

    doublons_potentiels.to_excel(
        writer,
        sheet_name="Doublons_potentiels",
        index=False
    )

    valeurs_manquantes.to_excel(
        writer,
        sheet_name="Valeurs_manquantes",
        index=False
    )


# ==========================================
# 10. AFFICHAGE DU RESULTAT
# ==========================================

print("\n========== RESULTAT DU NETTOYAGE ==========")

print("Nombre initial :", len(df))

print("Nombre final :", len(df_sans_doublons))

print("Nombre d'offres supprimées :",
      len(df) - len(df_sans_doublons))

print("Nombre d'anomalies :", len(df_anomalies))

print("\nFichier nettoyé créé :")
print(fichier_sortie)

print("\nRapport créé :")
print(fichier_rapport)

print("\nNettoyage terminé avec succès !")