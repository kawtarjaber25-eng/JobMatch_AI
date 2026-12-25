import pandas as pd
import re
import unicodedata
from pathlib import Path

# Phase 3 - Normalisation améliorée
# Le fichier source n'est jamais écrasé.
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data_intermediaires"
INPUT_FILE = DATA_DIR / "offres_nettoyees.xlsx"
OUTPUT_FILE = DATA_DIR / "offres_normalisees_v2.xlsx"
REPORT_FILE = DATA_DIR / "rapport_normalisation_v2.xlsx"

TEXT_COLUMNS = [
    "titre", "entreprise", "ville", "pays", "source_collecte",
    "site_origine", "lien", "description", "secteur", "fonction", "experience"
]

COUNTRY_MAP = {
    "morocco": "Maroc", "maroc": "Maroc", "ma": "Maroc", "mar": "Maroc",
    "france": "France", "fr": "France",
    "tunisia": "Tunisie", "tunisie": "Tunisie", "tn": "Tunisie",
    "united states": "États-Unis", "usa": "États-Unis", "us": "États-Unis",
    "united kingdom": "Royaume-Uni", "uk": "Royaume-Uni", "gb": "Royaume-Uni"
}

CITY_MAP = {
    "rabat, rabat-salé-kénitra, maroc": "Rabat",
    "rabat sale kenitra": "Rabat",
    "casablanca-settat": "Casablanca",
    "fes": "Fès", "fez": "Fès", "meknes": "Meknès",
    "kenitra": "Kénitra", "tangier": "Tanger", "tanger": "Tanger",
    "marrakesh": "Marrakech", "marrakech": "Marrakech",
    "paris": "Paris", "tunis": "Tunis"
}

SECTOR_MAP = {
    "informatique / electronique": "Informatique",
    "informatique/electronique": "Informatique",
    "info": "Informatique",
    "it": "Informatique",
    "finance / comptabilite": "Finance",
    "finance/comptabilité": "Finance"
}


def is_missing(value):
    return pd.isna(value) or str(value).strip() == ""


def clean_spaces(value):
    if is_missing(value):
        return pd.NA
    return re.sub(r"\s+", " ", str(value)).strip()


def remove_accents(value):
    return "".join(c for c in unicodedata.normalize("NFKD", value)
                   if not unicodedata.combining(c))


def normalize_country(value):
    value = clean_spaces(value)
    if pd.isna(value):
        return pd.NA
    return COUNTRY_MAP.get(value.casefold(), value)


def normalize_city(value):
    value = clean_spaces(value)
    if pd.isna(value):
        return pd.NA
    key = value.casefold()
    if key in CITY_MAP:
        return CITY_MAP[key]
    # Ne pas remplacer les noms composés inconnus par une valeur devinée.
    return value.title()


def normalize_sector(value):
    value = clean_spaces(value)
    if pd.isna(value):
        return pd.NA
    key = remove_accents(value).casefold()
    return SECTOR_MAP.get(key, value)


def normalize_experience(value):
    value = clean_spaces(value)
    if pd.isna(value):
        return pd.NA
    value = value.replace("–", "-").replace("—", "-")
    value = re.sub(r"\s+", " ", value)
    # Harmoniser les écritures évidentes sans inventer une durée.
    value = re.sub(r"\b(\d+)\s*\+\s*(?:ans?|years?)?\b", r"\1 ans et plus", value, flags=re.I)
    value = re.sub(r"\b(\d+)\s*(?:à|a|-|to)\s*(\d+)\s*(?:ans?|years?)?\b", r"\1 à \2 ans", value, flags=re.I)
    if re.fullmatch(r"\d+", value):
        value = f"{value} ans"
    return value


def normalize_date(value):
    if is_missing(value):
        return pd.NaT
    # Ne pas convertir de fuseau horaire : on conserve la date civile fournie.
    parsed = pd.to_datetime(value, errors="coerce", dayfirst=True, utc=False)
    if pd.isna(parsed):
        return pd.NaT
    if getattr(parsed, "tzinfo", None) is not None:
        parsed = parsed.tz_localize(None)
    return parsed.normalize()


def main():
    if not INPUT_FILE.exists():
        raise FileNotFoundError(f"Fichier introuvable : {INPUT_FILE}")

    df = pd.read_excel(INPUT_FILE)
    before = df.copy()
    changes = []

    for col in TEXT_COLUMNS:
        if col in df.columns:
            df[col] = df[col].apply(clean_spaces)

    for col, func in [("pays", normalize_country), ("ville", normalize_city),
                      ("secteur", normalize_sector), ("experience", normalize_experience)]:
        if col in df.columns:
            old = df[col].copy()
            df[col] = df[col].apply(func)
            for idx in df.index:
                if not is_missing(old.loc[idx]) and str(old.loc[idx]) != str(df.loc[idx]):
                    changes.append({"id_offre": df.at[idx, "id_offre"] if "id_offre" in df else idx,
                                    "colonne": col, "ancienne_valeur": old.loc[idx],
                                    "nouvelle_valeur": df.loc[idx], "methode": "Normalisation par règles"})

    if "date_publication" in df.columns:
        old_dates = df["date_publication"].copy()
        df["date_publication"] = df["date_publication"].apply(normalize_date)
        for idx in df.index:
            old, new = old_dates.loc[idx], df.loc[idx, "date_publication"]
            if not is_missing(old) and not pd.isna(new) and str(pd.Timestamp(old).date()) != str(new.date()):
                changes.append({"id_offre": df.at[idx, "id_offre"] if "id_offre" in df else idx,
                                "colonne": "date_publication", "ancienne_valeur": old,
                                "nouvelle_valeur": new, "methode": "Conversion date sans décalage de fuseau"})

    # Harmoniser le titre : retirer uniquement le suffixe reconnu "| Ville (Pays)".
    if "titre" in df.columns:
        for idx, title in df["titre"].items():
            if is_missing(title):
                continue
            match = re.search(r"\s*\|\s*(.*?)\s*\(([^()]*)\)\s*$", str(title))
            if match:
                city, country = match.group(1).strip(), match.group(2).strip()
                if is_missing(df.at[idx, "ville"]):
                    df.at[idx, "ville"] = normalize_city(city)
                if is_missing(df.at[idx, "pays"]):
                    df.at[idx, "pays"] = normalize_country(country)
                new_title = re.sub(r"\s*\|\s*.*?\s*\([^()]*\)\s*$", "", str(title)).strip()
                changes.append({"id_offre": df.at[idx, "id_offre"] if "id_offre" in df else idx,
                                "colonne": "titre", "ancienne_valeur": title,
                                "nouvelle_valeur": new_title, "methode": "Retrait suffixe de localisation reconnu"})
                df.at[idx, "titre"] = new_title

    # Rapport de qualité avant/après.
    columns = [c for c in df.columns if c in before.columns]
    summary = pd.DataFrame({
        "Colonne": columns,
        "Manquants_avant": [before[c].isna().sum() for c in columns],
        "Manquants_apres": [df[c].isna().sum() for c in columns],
        "Valeurs_uniques_apres": [df[c].nunique(dropna=True) for c in columns]
    })
    change_df = pd.DataFrame(changes, columns=["id_offre", "colonne", "ancienne_valeur", "nouvelle_valeur", "methode"])

    df.to_excel(OUTPUT_FILE, index=False)
    with pd.ExcelWriter(REPORT_FILE, engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="Bilan", index=False)
        change_df.to_excel(writer, sheet_name="Modifications", index=False)
        df[df.get("date_publication", pd.Series(index=df.index, dtype="object")).isna()].to_excel(writer, sheet_name="Dates_manquantes", index=False)

    print("Normalisation terminée.")
    print("Offres :", len(df))
    print("Modifications journalisées :", len(change_df))
    print("Fichier :", OUTPUT_FILE)
    print("Rapport :", REPORT_FILE)


if __name__ == "__main__":
    main()
