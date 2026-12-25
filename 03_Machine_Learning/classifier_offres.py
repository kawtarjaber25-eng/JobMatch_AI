"""Classification ML des offres tous secteurs (TF-IDF + LogisticRegression).

Entraîne un modèle sur les libellés fiables (règles à forte confiance et/ou
labels déjà validés par l'IA Gemini/Ollama), puis prédit le domaine de toutes
les offres avec une probabilité de confiance. Les offres ambiguës sont
exportées pour être revues par l'IA générative.

Sorties :
  - offres_classifiees_ml.xlsx
  - a_classifier_par_ia.xlsx
  - rapport_classification.xlsx
  - modele_domaine.joblib

Usage :
    python classifier_offres.py
"""
import sys
from pathlib import Path

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
from config import DATA_INTERMEDIAIRES, DOMAINE_KEYWORDS, DOMAINES  # noqa: E402

DOSSIER = Path(__file__).resolve().parent
ENTREE = DATA_INTERMEDIAIRES / "offres_preprocessees.xlsx"
ENRICHIS = BASE_DIR / "04_IA_Gemini" / "offres_enrichies_ia.xlsx"
SORTIE = DOSSIER / "offres_classifiees_ml.xlsx"
A_CLASSIFIER = DOSSIER / "a_classifier_par_ia.xlsx"
RAPPORT = DOSSIER / "rapport_classification.xlsx"
MODELE = DOSSIER / "modele_domaine.joblib"


def texte_offre(row):
    """Construit un texte enrichi pour classifier une offre."""
    titre = str(row.get("titre", "") or "")
    secteur = str(row.get("secteur", "") or "")
    fonction = str(row.get("fonction", "") or "")
    competences = str(row.get("competences_detectees", "") or "")
    description = str(row.get("description", "") or "")

    return " ".join([
        titre,
        titre,
        titre,
        secteur,
        fonction,
        competences,
        description
    ])


def seed_synthetique():
    """Jeu de sécurité si le corpus n'a pas encore assez de libellés fiables."""
    exemples = {
        "Informatique & Data": ["Data engineer Python Spark", "Développeur full stack React Node.js",
                                "Administrateur système Linux", "Analyste données SQL Power BI"],
        "Finance & Comptabilité": ["Comptable général Sage", "Auditeur externe IFRS",
                                   "Contrôleur de gestion budget", "Analyste financier banque"],
        "Design & Créatif": ["Web designer Figma Photoshop", "Graphiste identité visuelle",
                             "UX designer prototype", "Directeur artistique"],
        "Marketing & Communication": ["Chargé de marketing digital SEO", "Community manager réseaux sociaux",
                                      "Responsable communication", "Growth marketing Google Ads"],
        "Ressources Humaines": ["Chargé de recrutement talent acquisition", "Gestionnaire de paie RH",
                                "Assistant ressources humaines", "Responsable formation personnel"],
        "Commerce & Ventes": ["Commercial prospection B2B", "Business developer CRM",
                              "Responsable commercial export", "Acheteur supply chain"],
        "Administration & Support": ["Assistant administratif secrétariat", "Office manager accueil",
                                     "Secrétaire de direction", "Gestionnaire administratif back office"],
        "Ingénierie & Industrie": ["Ingénieur maintenance industrielle", "Technicien qualité ISO",
                                   "Ingénieur génie civil BTP", "Technicien électricité PLC"],
        "Santé & Parapharmacie": ["Infirmier clinique", "Pharmacien officine",
                                  "Médecin généraliste", "Biologiste laboratoire"],
    }
    lignes = []
    for domaine, titres in exemples.items():
        for t in titres:
            lignes.append({"texte": t, "domaine": domaine, "origine": "seed"})
    return pd.DataFrame(lignes)


def construire_entrainement(df):
    etiquettes = []

    # 1) Labels IA validés (prioritaires)
    colonne_ia = "domaine_ia" if "domaine_ia" in df.columns else "domaine_ollama"
    if colonne_ia in df.columns:
        for _, r in df[df[colonne_ia].isin(DOMAINES) & (df[colonne_ia] != "Autre / Non classé")].iterrows():
            etiquettes.append({"texte": texte_offre(r), "domaine": r[colonne_ia], "origine": "IA"})

    # 2) Pseudo-labels par règles à forte confiance
    if "domaine_regles" in df.columns and "confiance_regles" in df.columns:
        fiables = df[
            df["domaine_regles"].isin(DOMAINES)
            & (df["domaine_regles"] != "Autre / Non classé")
            & (df["confiance_regles"] >= 0.85)
        ]
        for _, r in fiables.iterrows():
            etiquettes.append({"texte": texte_offre(r), "domaine": r["domaine_regles"], "origine": "regles"})

    train = pd.DataFrame(etiquettes)
    if train.empty or train["domaine"].nunique() < 2:
        train = seed_synthetique()
    else:
        train = pd.concat([train, seed_synthetique()], ignore_index=True)
    return train.drop_duplicates(subset=["texte", "domaine"]).reset_index(drop=True)


def main():
    source = ENTREE
    if not source.exists():
        raise FileNotFoundError(f"Lance d'abord 02_Preprocessing/pipeline.py : {ENTREE} absent")
    df = pd.read_excel(source)
    print(f"Dataset chargé : {source.name} ({len(df)} offres)")

    train = construire_entrainement(df)
    print(f"Jeu d'entraînement : {len(train)} exemples, {train['domaine'].nunique()} domaines")
    print(train["origine"].value_counts().to_dict())

    x, y = train["texte"].astype(str), train["domaine"]
    classes = y.nunique()
    if classes >= 2 and len(train) >= 12:
        stratify = y if y.value_counts().min() >= 2 else None
        x_tr, x_te, y_tr, y_te = train_test_split(
            x, y, test_size=0.25, random_state=42, stratify=stratify
        )
        modele = Pipeline([
            ("tfidf", TfidfVectorizer(
                strip_accents="unicode", ngram_range=(1, 2),
                sublinear_tf=True, min_df=1, max_features=20000,
            )),
            ("clf", LogisticRegression(C=1.0, max_iter=2000, class_weight="balanced")),
        ])
        modele.fit(x_tr, y_tr)
        pred_te = modele.predict(x_te)
        acc = accuracy_score(y_te, pred_te)
        print(f"Accuracy sur jeu de test : {acc:.2%}")
        if len(set(y_te)) > 1:
            print(classification_report(y_te, pred_te, zero_division=0))
    else:
        modele = Pipeline([
            ("tfidf", TfidfVectorizer(strip_accents="unicode", ngram_range=(1, 2), sublinear_tf=True)),
            ("clf", LogisticRegression(C=1.0, max_iter=2000, class_weight="balanced")),
        ])
        modele.fit(x, y)
        acc = None

    # Prédiction sur toutes les offres
    textes = df.apply(texte_offre, axis=1).astype(str)
    probas = modele.predict_proba(textes)
    classes_modele = modele.classes_
    domaines_pred = classes_modele[probas.argmax(axis=1)]
    confiances = probas.max(axis=1).round(3)

    # Accord avec les règles : on conserve la prédiction ML mais on le signale
    desaccord = []
    if "domaine_regles" in df.columns:
        desaccord = [
            bool(pd.notna(reg) and reg != pred and conf < 0.85)
            for reg, pred, conf in zip(df["domaine_regles"], domaines_pred, confiances)
        ]

    df["domaine"] = domaines_pred
    df["confiance_clf"] = confiances
    df["methode_clf"] = "ML TF-IDF + LogisticRegression"
    df["desaccord_regles"] = desaccord
    df["a_classifier_par_ia"] = (confiances < 0.60) | pd.Series(desaccord, index=df.index)

    # Domaine final : on fait confiance aux règles uniquement si le ML est très incertain
    if "domaine_regles" in df.columns:
        masque = df["confiance_clf"] < 0.45
        df.loc[masque & df["domaine_regles"].notna(), "domaine"] = df.loc[masque, "domaine_regles"]
        df.loc[masque, "methode_clf"] = "Règles (ML incertain)"

    df.to_excel(SORTIE, index=False)
    a_revoir = df[df["a_classifier_par_ia"]].copy()
    a_revoir.to_excel(A_CLASSIFIER, index=False)
    try:
        import joblib
        joblib.dump(modele, MODELE)
    except ImportError:
        pass

    bilan = pd.DataFrame({
        "Indicateur": ["Accuracy test", "Offres classifiées", "Confiance moyenne",
                       "Offres à faire valider par IA", "Domaines représentés"],
        "Valeur": [f"{acc:.2%}" if acc is not None else "N/A", len(df),
                   round(float(df["confiance_clf"].mean()), 3), len(a_revoir),
                   df["domaine"].nunique()],
    })
    repartition = df["domaine"].value_counts().reset_index()
    repartition.columns = ["domaine", "offres"]
    with pd.ExcelWriter(RAPPORT, engine="openpyxl") as writer:
        bilan.to_excel(writer, sheet_name="Bilan", index=False)
        repartition.to_excel(writer, sheet_name="Repartition", index=False)

    print("\n========== CLASSIFICATION ML ==========")
    print(bilan.to_string(index=False))
    print(repartition.to_string(index=False))
    print(f"\nSortie : {SORTIE}")
    print(f"À valider par Gemini/Ollama : {A_CLASSIFIER} ({len(a_revoir)} offres)")


if __name__ == "__main__":
    main()
