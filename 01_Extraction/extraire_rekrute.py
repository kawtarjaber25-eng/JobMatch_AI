"""Extraction multi-catégories depuis Rekrute (IT + autres secteurs).

Reprend la logique de fichier2.py (remontée jusqu'au bloc d'une seule offre)
avec les améliorations suivantes :
- UTF-8 forcé (fichier2.py produisait des caractères « � ») ;
- plusieurs catégories : informatique, banque/finance, marketing, RH,
  commercial, industrie... ;
- carte complète conservée (pas de troncature à 600 caractères) ;
- fusion incrémentale avec offres_rekrute.xlsx et rapport par catégorie.

Usage :
    python extraire_rekrute.py
    python extraire_rekrute.py --categories "Finance & Comptabilité"
"""
import argparse
import re
import sys
import time
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
from config import CATEGORIES_REKRUTE, DATA_BRUNES  # noqa: E402

BASE = "https://www.rekrute.com"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; JobMatchAI/1.0; projet étudiant)"}
PATTERN = re.compile(r"/offre-emploi-.*-(\d+)\.html")
SORTIE = DATA_BRUNES / "offres_rekrute.xlsx"
RAPPORT = DATA_BRUNES / "rapport_extraction_rekrute.xlsx"


def nettoyer_href(href):
    return href.split("?")[0]


def carte_offre(a):
    """Remonte jusqu'au bloc HTML contenant exactement une offre."""
    node = a
    while node.parent is not None:
        parent = node.parent
        hrefs = {nettoyer_href(x["href"]) for x in parent.find_all("a", href=PATTERN)}
        if len(hrefs) > 1:
            break
        node = parent
    return node


def titre_offre(bloc, href):
    textes = [
        (x.get("title") or x.get_text(" ", strip=True)).strip()
        for x in bloc.find_all("a", href=PATTERN)
        if nettoyer_href(x["href"]) == href
    ]
    textes = [t for t in textes if t and "4K" not in t and "Lancer" not in t]
    return max(textes, key=len) if textes else None


def scraper_categorie(path, domaine_hint, delay):
    url = f"{BASE}/{path}"
    try:
        r = requests.get(url, headers=HEADERS, timeout=30)
        r.encoding = "utf-8"
        if r.status_code != 200:
            print(f"  ! HTTP {r.status_code} sur {url}")
            return [], {"url": url, "categorie": domaine_hint, "statut": f"HTTP {r.status_code}", "offres": 0}
    except requests.RequestException as exc:
        print(f"  ! Erreur réseau sur {url} : {exc}")
        return [], {"url": url, "categorie": domaine_hint, "statut": str(exc)[:120], "offres": 0}

    soup = BeautifulSoup(r.text, "lxml")
    offres, vus = [], set()
    for a in soup.find_all("a", href=PATTERN):
        href = nettoyer_href(a["href"])
        lien = href if href.startswith("http") else BASE + href
        if lien in vus:
            continue
        vus.add(lien)
        bloc = carte_offre(a)
        offres.append({
            "titre": titre_offre(bloc, href),
            "source": "Rekrute",
            "lien": lien,
            "carte": bloc.get_text(" | ", strip=True),
            "categorie_source": domaine_hint,
        })
    time.sleep(delay)
    return offres, {"url": url, "categorie": domaine_hint, "statut": "OK", "offres": len(offres)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--categories", nargs="*", default=None)
    parser.add_argument("--delay", type=float, default=0.3)
    args = parser.parse_args()

    categories = args.categories or list(CATEGORIES_REKRUTE)
    ancien = pd.read_excel(SORTIE) if SORTIE.exists() else pd.DataFrame()
    if "categorie_source" not in ancien.columns:
        ancien["categorie_source"] = None

    nouvelles, journal = [], []
    for domaine in categories:
        for path in CATEGORIES_REKRUTE.get(domaine, []):
            offres, ligne = scraper_categorie(path, domaine, args.delay)
            nouvelles.extend(offres)
            journal.append(ligne)
            print(f"[{ligne['statut']}] {domaine} ({path}) -> {ligne['offres']} offres")

    df_nouveau = pd.DataFrame(nouvelles)
    df_total = pd.concat([ancien, df_nouveau], ignore_index=True)
    colonnes = list(dict.fromkeys(list(df_total.columns)))
    df_total = df_total[colonnes]
    if "lien" in df_total.columns:
        df_total = df_total.drop_duplicates(subset=["lien"], keep="first")

    DATA_BRUNES.mkdir(parents=True, exist_ok=True)
    df_total.to_excel(SORTIE, index=False)
    pd.DataFrame(journal).to_excel(RAPPORT, index=False)

    print(f"\nNouvelles lignes collectées : {len(df_nouveau)}")
    print(f"Total après fusion/déduplication : {len(df_total)} offres -> {SORTIE}")
    print(f"Journal -> {RAPPORT}")


if __name__ == "__main__":
    main()
