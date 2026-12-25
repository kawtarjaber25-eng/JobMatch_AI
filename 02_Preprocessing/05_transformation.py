import pandas as pd
import re
from pathlib import Path

# ==========================================
# 1. CONFIGURATION
# ==========================================

DOSSIER = Path(__file__).parent
FICHIER_ENTREE = DOSSIER / "data_intermediaires" / "offres_completees.xlsx"

FICHIER_SORTIE = DOSSIER / "data_intermediaires" / "offres_transformees.xlsx"
FICHIER_RAPPORT = DOSSIER / "data_intermediaires" / "rapport_transformation.xlsx"


# ==========================================
# 2. DICTIONNAIRE DES COMPETENCES
# ==========================================

competences = [
    "Python", "Java", "JavaScript", "PHP", "C++", "C#",
    "HTML", "CSS", "SQL", "MySQL", "PostgreSQL",
    "MongoDB", "Oracle", "PL/SQL",
    "Power BI", "Excel", "Tableau",
    "Spark", "PySpark", "Hadoop", "Kafka",
    "Docker", "Kubernetes",
    "AWS", "Azure", "Google Cloud",
    "Git", "Linux", "Windows Server",
    "React", "Angular", "Vue.js",
    "Spring", "Symfony", "Django", "Flask",
    "Node.js", ".NET",
    "TensorFlow", "PyTorch", "Scikit-learn",
    "Machine Learning", "Deep Learning",
    "Data Analysis", "Data Engineering",
    "Figma", "Photoshop", "Illustrator",
    "SEO", "Google Analytics",
    "Salesforce", "SAP"
]


# ==========================================
# 3. FONCTIONS DE NETTOYAGE
# ==========================================

def nettoyer_texte(texte):

    if pd.isna(texte):
        return ""

    texte = str(texte)

    # Supprimer les espaces multiples
    texte = re.sub(r"\s+", " ", texte)

    # Supprimer les espaces au début et à la fin
    return texte.strip()


# ==========================================
# 4. DETECTION DES COMPETENCES
# ==========================================

def detecter_competences(texte):

    if not texte:
        return []

    texte = texte.lower()

    competences_trouvees = []

    for competence in competences:

        pattern = (
            r"(?<![a-z0-9])"
            + re.escape(competence.lower())
            + r"(?![a-z0-9])"
        )

        if re.search(pattern, texte):
            competences_trouvees.append(competence)

    return competences_trouvees


# ==========================================
# 5. CHARGEMENT DES DONNEES
# ==========================================

print("Chargement des données...")

df = pd.read_excel(FICHIER_ENTREE)

nombre_initial = len(df)

print("Nombre d'offres chargées :", nombre_initial)


# ==========================================
# 6. NETTOYAGE DES TEXTES
# ==========================================

print("Nettoyage des textes...")

df["titre"] = df["titre"].apply(nettoyer_texte)
df["description"] = df["description"].apply(nettoyer_texte)


# ==========================================
# 7. CREATION DU TEXTE COMPLET
# ==========================================

print("Création du texte complet...")

df["texte_complet"] = (
    df["titre"] + " " + df["description"]
).str.strip()


# ==========================================
# 8. CALCUL DE LA LONGUEUR
# ==========================================

print("Calcul de la longueur des descriptions...")

df["longueur_description"] = df["description"].apply(len)


# ==========================================
# 9. EXTRACTION DES COMPETENCES
# ==========================================

print("Détection des compétences...")

df["competences_detectees"] = df["texte_complet"].apply(
    detecter_competences
)

df["nombre_competences"] = df["competences_detectees"].apply(len)

# Conversion de la liste en texte pour Excel
df["competences_detectees"] = df["competences_detectees"].apply(
    lambda liste: ", ".join(liste)
)


# ==========================================
# 10. PREPARATION DE LA CLASSIFICATION
# ==========================================

print("Préparation de la colonne domaine...")

if "domaine" not in df.columns:
    df["domaine"] = None


# ==========================================
# 11. GENERATION DU RAPPORT
# ==========================================

print("Génération du rapport...")

bilan = pd.DataFrame({
    "Indicateur": [
        "Nombre initial d'offres",
        "Nombre final d'offres",
        "Nombre de colonnes",
        "Nombre total de compétences détectées",
        "Moyenne des compétences par offre",
        "Moyenne de longueur des descriptions"
    ],

    "Valeur": [
        nombre_initial,
        len(df),
        len(df.columns),
        df["nombre_competences"].sum(),
        round(df["nombre_competences"].mean(), 2),
        round(df["longueur_description"].mean(), 2)
    ]
})

# Fréquence des compétences
frequences = {}

for liste in df["competences_detectees"]:
    for competence in liste.split(", "):

        if competence:
            frequences[competence] = frequences.get(competence, 0) + 1

rapport_competences = pd.DataFrame(
    list(frequences.items()),
    columns=["Competence", "Nombre_offres"]
)

if not rapport_competences.empty:
    rapport_competences = rapport_competences.sort_values(
        by="Nombre_offres",
        ascending=False
    )

# Aperçu des données transformées
apercu = df[
    [
        "id_offre",
        "titre",
        "longueur_description",
        "competences_detectees",
        "nombre_competences",
        "domaine"
    ]
]


# ==========================================
# 12. EXPORTATION
# ==========================================

print("Exportation des fichiers...")

df.to_excel(FICHIER_SORTIE, index=False)

with pd.ExcelWriter(FICHIER_RAPPORT, engine="openpyxl") as writer:

    bilan.to_excel(writer, sheet_name="Bilan", index=False)

    rapport_competences.to_excel(
        writer,
        sheet_name="Competences",
        index=False
    )

    apercu.to_excel(
        writer,
        sheet_name="Apercu",
        index=False
    )


# ==========================================
# 13. RESULTATS
# ==========================================

print("\n========== RESULTAT DE LA TRANSFORMATION ==========")

print("Nombre d'offres :", len(df))

print("Nombre de colonnes :", len(df.columns))

print("Compétences détectées :", df["nombre_competences"].sum())

print("\nTop compétences détectées :")

print(rapport_competences.head(10))

print("\nFichier créé :", FICHIER_SORTIE)

print("Rapport créé :", FICHIER_RAPPORT)

print("\nTransformation terminée avec succès !")