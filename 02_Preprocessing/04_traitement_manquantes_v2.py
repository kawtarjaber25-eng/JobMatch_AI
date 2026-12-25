import pandas as pd
import re
from pathlib import Path

# Phase 4 - Traitement prudent des valeurs manquantes
# Les valeurs ne sont completees que lorsqu'une information explicite est trouvee.
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data_intermediaires"
INPUT_FILE = DATA_DIR / "offres_normalisees_v2.xlsx"
OUTPUT_FILE = DATA_DIR / "offres_completees_v2.xlsx"
REPORT_FILE = DATA_DIR / "rapport_valeurs_manquantes_v2.xlsx"

def missing(v):
    return pd.isna(v) or str(v).strip() == ""

def text_of(row):
    title = "" if missing(row.get("titre")) else str(row["titre"])
    desc = "" if missing(row.get("description")) else str(row["description"])
    return title + "\n" + desc

def extract_experience(text, title=""):
    # Les durees numeriques sont extraites uniquement si elles sont explicites.
    patterns = [
        r"\b(?:minimum|min\.?)\s*(\d+\s*(?:à|a|-|to)\s*\d+|\d+\s*\+?)\s*(?:ans?|years?)\b",
        r"\b(\d+\s*(?:à|a|-|to)\s*\d+|\d+\s*\+?)\s*(?:ans?|years?)\s*(?:d'expérience|d.experience|of experience)\b",
        r"\b(?:expérience|experience)\s*(?:de|of)?\s*(\d+\s*(?:à|a|-|to)\s*\d+|\d+\s*\+?)\s*(?:ans?|years?)\b"
    ]
    for pat in patterns:
        m = re.search(pat, text, flags=re.I)
        if m:
            val = m.group(1).strip().replace("to", "à").replace("-", " à ")
            val = re.sub(r"\s+", " ", val)
            if "+" in val:
                return val.replace("+", " ans et plus")
            return val + " ans"

    # Les niveaux qualitatifs sont recherchés uniquement dans le titre.
    title = "" if missing(title) else str(title)
    if re.search(r"\bjunior\b", title, flags=re.I):
        return "Junior (durée non précisée)"
    if re.search(r"\bsenior\b|\bsénior\b", title, flags=re.I):
        return "Senior (durée non précisée)"
    if re.search(r"\bstage\b|\bstagiaire\b", title, flags=re.I):
        return "Stage (durée non précisée)"
    return None

# Suggestions are separate from original fields: no automatic assignment of a sector
# or function from broad keywords.
def propose_domain(title):
    t = title.lower()
    rules = [
        ("Informatique", ["développeur", "developer", "data engineer", "data analyst", "technicien", "technician", "ia ", "back-end", "backend", "full stack", "java", "réseau"]),
        ("Finance", ["comptable", "comptabilité", "auditeur", "audit", "contrôleur de gestion", "finance", "fiscal"]),
        ("Marketing", ["marketing", "seo", "community manager", "communication", "growth"]),
        ("Design", ["designer", "design", "ux", "ui", "graphiste", "web designer"]),
        ("RH", ["ressources humaines", "recruteur", "recrutement", "talent acquisition", "gestionnaire paie"]),
        ("Commerce", ["commercial", "business developer", "sales", "vente", "account manager"]),
        ("Administration", ["assistant administratif", "responsable administratif", "secrétaire", "office manager"])
    ]
    found = [domain for domain, keys in rules if any(k in t for k in keys)]
    return found[0] if len(found) == 1 else None

def main():
    if not INPUT_FILE.exists():
        raise FileNotFoundError(f"Fichier introuvable : {INPUT_FILE}")

    df = pd.read_excel(INPUT_FILE)
    original = df.copy()
    changes = []

    # 1) Experience: fill only from explicit evidence in title/description.
    if "experience" in df.columns:
        for i, row in df.iterrows():
            if missing(row["experience"]):
                value = extract_experience(text_of(row), row.get("titre"))
                if value:
                    df.at[i, "experience"] = value
                    changes.append({
                        "id_offre": row.get("id_offre"),
                        "colonne": "experience",
                        "ancienne_valeur": None,
                        "nouvelle_valeur": value,
                        "source": "Titre/description",
                        "methode": "Regex avec contexte explicite"
                    })

    # 2) Add a review suggestion for domain; do not overwrite sector/function.
    df["domaine_suggere_phase4"] = df["titre"].apply(
        lambda x: propose_domain("" if missing(x) else str(x))
    )
    df["statut_domaine_suggere"] = df["domaine_suggere_phase4"].apply(
        lambda x: "À vérifier" if not missing(x) else "À classifier"
    )

    # 3) Missing-value inventory before and after.
    cols = list(original.columns)
    bilan = pd.DataFrame({
        "Colonne": cols,
        "Manquants_avant": [original[c].isna().sum() for c in cols],
        "Manquants_apres": [df[c].isna().sum() for c in cols]
    })
    modifications = pd.DataFrame(changes, columns=[
        "id_offre", "colonne", "ancienne_valeur", "nouvelle_valeur", "source", "methode"
    ])
    remaining = df[df[cols].isna().any(axis=1)].copy()
    review = df[df["domaine_suggere_phase4"].notna()][
        ["id_offre", "titre", "secteur", "fonction", "domaine_suggere_phase4", "statut_domaine_suggere"]
    ].copy()

    df.to_excel(OUTPUT_FILE, index=False)
    with pd.ExcelWriter(REPORT_FILE) as writer:
        bilan.to_excel(writer, sheet_name="Bilan", index=False)
        modifications.to_excel(writer, sheet_name="Modifications", index=False)
        remaining.to_excel(writer, sheet_name="Valeurs_restantes", index=False)
        review.to_excel(writer, sheet_name="Domaines_a_verifier", index=False)

    print("Traitement terminé.")
    print("Offres :", len(df))
    print("Valeurs complétées :", len(modifications))
    print("Fichier :", OUTPUT_FILE)
    print("Rapport :", REPORT_FILE)
    print("\\nBilan :")
    print(bilan.to_string(index=False))

if __name__ == "__main__":
    main()
