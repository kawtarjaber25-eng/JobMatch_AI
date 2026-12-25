import pandas as pd
import unicodedata
from pathlib import Path
import sys

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
from config import DOMAINE_KEYWORDS

DOSSIER = Path(__file__).resolve().parent
ENTREE = DOSSIER / "validation_manuelle.xlsx"
SORTIE = DOSSIER / "validation_manuelle_propositions.xlsx"


def normaliser(texte):
    texte = str(texte or "").lower()
    texte = unicodedata.normalize("NFD", texte)
    return "".join(c for c in texte if unicodedata.category(c) != "Mn")


def proposer_domaine(titre, description):
    titre = normaliser(titre)
    description = normaliser(description)

    scores = {}

    for domaine, mots_cles in DOMAINE_KEYWORDS.items():
        score = 0

        for mot in mots_cles:
            mot = normaliser(mot.strip())

            if len(mot) < 2:
                continue

            if mot in titre:
                score += 3
            if mot in description:
                score += 1

        scores[domaine] = score

    classement = sorted(scores.items(), key=lambda x: x[1], reverse=True)

    meilleur_domaine, meilleur_score = classement[0]
    deuxieme_score = classement[1][1]

    if meilleur_score < 2 or meilleur_score == deuxieme_score:
        return "À vérifier", "À vérifier", meilleur_score

    return meilleur_domaine, "Proposition automatique", meilleur_score


def main():
    df = pd.read_excel(ENTREE)

    propositions = df.apply(
        lambda r: proposer_domaine(r["titre"], r["description"]),
        axis=1
    )

    df["domaine_propose"] = [p[0] for p in propositions]
    df["statut_validation"] = [p[1] for p in propositions]
    df["score_regles"] = [p[2] for p in propositions]

    df.to_excel(SORTIE, index=False)

    print("========== PRECLASSIFICATION ==========")
    print("Offres traitées :", len(df))
    print("\nStatuts :")
    print(df["statut_validation"].value_counts().to_string())
    print("\nDomaines proposés :")
    print(df["domaine_propose"].value_counts().to_string())
    print("\nFichier créé :", SORTIE)


if __name__ == "__main__":
    main()