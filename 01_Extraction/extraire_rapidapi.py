"""Extraction multi-domaines depuis JSearch (RapidAPI).

Améliorations par rapport à fichier.py :
- clé API lue depuis .env (jamais codée en dur) ;
- requêtes couvrant tous les secteurs (IT, finance, design, marketing, RH...),
  pas uniquement « data engineer » ;
- pagination, retries, journal par requête ;
- mode incrémental : fusionne et déduplique avec les extractions précédentes
  au lieu d'écraser le fichier.

Usage :
    python extraire_rapidapi.py                 # 2 pages par requête
    python extraire_rapidapi.py --pages 3
    python extraire_rapidapi.py --queries "comptable Maroc" "designer Maroc"
"""
import argparse
import os
import sys
import time
from pathlib import Path

import pandas as pd
import requests
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
from config import DATA_BRUNES, ENV_FILE, RECHERCHES_RAPIDAPI  # noqa: E402

load_dotenv(ENV_FILE)

URL = "https://jsearch.p.rapidapi.com/search-v2"
SORTIE = DATA_BRUNES / "offres_rapidapi.xlsx"
RAPPORT = DATA_BRUNES / "rapport_extraction_rapidapi.xlsx"
HISTORIQUE = [DATA_BRUNES / "offres.xlsx", SORTIE]


def get_headers():
    key = os.getenv("RAPIDAPI_KEY")
    if not key:
        raise ValueError("RAPIDAPI_KEY absente du fichier .env")
    return {
        "x-rapidapi-key": key,
        "x-rapidapi-host": "jsearch.p.rapidapi.com",
    }


def extraire_page(headers, query, country, pages, delay):
    langues = {
        "ma": "fr",
        "fr": "fr",
        "sn": "fr",
        "us": "en",
        "ca": "en",
        "gb": "en",
        "de": "de",
        "in": "en",
        "au": "en",
        "za": "en",
    }

    params = {
        "query": query,
        "country": country,
        "language": langues.get(country.lower(), "en"),
        "date_posted": "all",
        "num_pages": str(pages),
    }

    for essai in range(3):
        try:
            r = requests.get(
                URL,
                headers=headers,
                params=params,
                timeout=30
            )

            if r.status_code == 200:
                body = r.json()
                data = body.get("data", [])

                if isinstance(data, dict):
                    data = data.get("jobs", [])

                return data if isinstance(data, list) else []

            if r.status_code in (429, 500, 502, 503):
                print(
                    f"  ! HTTP {r.status_code} : "
                    f"nouvel essai {essai + 1}/3"
                )
                time.sleep(delay * (essai + 2))
                continue

            print(f"  ! HTTP {r.status_code} : {r.text[:200]}")
            return []

        except requests.RequestException as exc:
            print(f"  ! Erreur réseau : {exc}")
            time.sleep(delay * (essai + 1))

    return []


def normaliser_offre(o, query, country):
    return {
        "titre": o.get("job_title"),
        "entreprise": o.get("employer_name"),
        "ville": o.get("job_city"),
        "pays": o.get("job_country") or country.upper(),
        "source": o.get("job_publisher"),
        "date": o.get("job_posted_at_datetime_utc") or o.get("job_posted_at"),
        "lien": o.get("job_apply_link") or o.get("job_id"),
        "description": o.get("job_description"),
        "mot_cle_source": query,
    }


def charger_historique():
    frames = []
    for path in HISTORIQUE:
        if path.exists():
            df = pd.read_excel(path)
            if "mot_cle_source" not in df.columns:
                df["mot_cle_source"] = "extraction initiale"
            frames.append(df)
    if frames:
        return pd.concat(frames, ignore_index=True)
    return pd.DataFrame()


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--pages",
        type=int,
        default=int(os.getenv("RAPIDAPI_PAGES", "2"))
    )

    parser.add_argument(
        "--delay",
        type=float,
        default=float(os.getenv("RAPIDAPI_DELAY", "0.4"))
    )

    parser.add_argument(
        "--queries",
        nargs="*",
        default=None,
        help='Format: "intitulé:pays" (ex: "Data Analyst:us")'
    )

    args = parser.parse_args()

    # Vérifier les paramètres
    if args.pages < 1:
        parser.error("--pages doit être supérieur ou égal à 1")

    if args.delay < 0:
        parser.error("--delay ne peut pas être négatif")

    # Préparer les recherches
    if args.queries:
        recherches = []

        for element in args.queries:
            if ":" not in element:
                parser.error(
                    f"Format invalide : {element}. "
                    "Utilisez intitulé:pays (ex: Data Analyst:us)"
                )

            query, country = element.rsplit(":", 1)
            query = query.strip()
            country = country.strip().lower()

            if not query or len(country) != 2 or not country.isalpha():
                parser.error(f"Requête invalide : {element}")

            recherches.append((query, country))
    else:
        recherches = RECHERCHES_RAPIDAPI

    headers = get_headers()
    brut, journal = [], []

    # Extraction
    for query, country in recherches:
        offres = extraire_page(
            headers, query, country, args.pages, args.delay
        )

        for offre in offres:
            brut.append(
                normaliser_offre(offre, query, country)
            )

        total = len(offres)
        statut = "OK" if total > 0 else "Aucune offre"

        print(f"[{statut}] {query} ({country}) -> {total} offres")

        journal.append({
            "requete": query,
            "pays": country,
            "pages": args.pages,
            "offres": total,
            "statut": statut,
            "date_execution": pd.Timestamp.now().normalize(),
        })

        time.sleep(args.delay)
    # Fusion avec l'historique
    df_nouveau = pd.DataFrame(brut)
    df_avant = charger_historique()

    colonnes = list(dict.fromkeys(
        list(df_avant.columns) + list(df_nouveau.columns)
    ))

    df_total = pd.concat(
        [df_avant, df_nouveau],
        ignore_index=True
    )

    df_total = df_total[
        [c for c in colonnes if c in df_total.columns]
    ]

    # Suppression des doublons
    if "lien" in df_total.columns:
        avec_lien = df_total[
            df_total["lien"].notna()
            & (df_total["lien"].astype(str).str.strip() != "")
        ]

        sans_lien = df_total[
            df_total["lien"].isna()
            | (df_total["lien"].astype(str).str.strip() == "")
        ]

        avec_lien = avec_lien.drop_duplicates(
            subset=["lien"],
            keep="first"
        )

        df_total = pd.concat(
            [avec_lien, sans_lien],
            ignore_index=True
        )

    colonnes_dedup = [
        c for c in ["titre", "entreprise", "date"]
        if c in df_total.columns
    ]

    if colonnes_dedup:
        df_total = df_total.drop_duplicates(
            subset=colonnes_dedup,
            keep="first"
        )

    # Sauvegarde
    DATA_BRUNES.mkdir(parents=True, exist_ok=True)

    df_total.to_excel(SORTIE, index=False)
    pd.DataFrame(journal).to_excel(RAPPORT, index=False)

    print(f"\nNouvelles lignes collectées : {len(df_nouveau)}")
    print(
        f"Total après fusion/déduplication : "
        f"{len(df_total)} offres -> {SORTIE}"
    )
    print(f"Journal -> {RAPPORT}")


if __name__ == "__main__":
    main()
