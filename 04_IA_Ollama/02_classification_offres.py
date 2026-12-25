import requests
import pandas as pd
import json
from pathlib import Path

# Configuration
URL = "http://localhost:11434/api/generate"
MODEL = "qwen2.5:3b"

# Chemins des fichiers
BASE_DIR = Path(__file__).resolve().parent.parent
FICHIER_ENTREE = BASE_DIR / "03_Machine_Learning" / "offres_a_classifier.xlsx"

FICHIER_SORTIE = BASE_DIR / "04_IA_Ollama" / "offres_classifiees_ollama.xlsx"

DOMAINES = [
    "Informatique",
    "Finance",
    "Marketing",
    "Design",
    "Ressources Humaines",
    "Commerce",
    "Administration"
]

def classifier_offre(titre, description):

    prompt = f"""
Tu es un expert en recrutement.

Classe cette offre dans UN SEUL domaine professionnel parmi :
{", ".join(DOMAINES)}

Titre : {titre}
Description : {description}

Réponds uniquement au format JSON :
{{
    "domaine": "nom du domaine",
    "justification": "justification courte"
}}
"""

    response = requests.post(
        URL,
        json={
            "model": MODEL,
            "prompt": prompt,
            "stream": False,
            "format": "json"
        },
        timeout=180
    )

    response.raise_for_status()

    resultat = json.loads(response.json()["response"])

    return resultat["domaine"], resultat["justification"]


# Lecture des données
print("Chemin du fichier :", FICHIER_ENTREE)
print("Fichier existe :", FICHIER_ENTREE.exists())

if FICHIER_ENTREE.exists():
    print("Taille :", FICHIER_ENTREE.stat().st_size, "octets")

df = pd.read_excel(FICHIER_ENTREE, engine="openpyxl")

# Classification avec Ollama
domaines = []
justifications = []

for index, ligne in df.iterrows():

    print(f"Classification de l'offre {index + 1}/{len(df)}...")

    try:
        domaine, justification = classifier_offre(
            str(ligne["titre"]),
            str(ligne["description"])
        )

    except Exception as e:
        print(f"Erreur : {e}")
        domaine = "Erreur"
        justification = str(e)

    domaines.append(domaine)
    justifications.append(justification)


# Ajout des résultats sans modifier les colonnes originales
df["domaine_ollama"] = domaines
df["justification_ollama"] = justifications

# Exportation
df.to_excel(FICHIER_SORTIE, index=False)

print("\nClassification terminée !")
print(f"Fichier créé : {FICHIER_SORTIE}")