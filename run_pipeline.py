"""Orchestrateur du pipeline JobMatch AI.

Enchaîne les étapes dans l'ordre, avec reprise sur erreur et messages clairs :
  1. Extraction RapidAPI (multi-domaines) + Rekrute (multi-catégories)
  2. Préprocessing complet (intégration, nettoyage, dates, manquants, transformation)
  3. Classification Machine Learning (TF-IDF + LogisticRegression)
  4. Enrichissement IA (Gemini, repli Ollama)
  5. Export du dataset final
  6. Transformation Spark (Parquet + agrégats)
  7. Chargement MongoDB (si serveur/Atlas disponible)

Usage :
    python run_pipeline.py                 # étapes 1 à 5
    python run_pipeline.py --full          # toutes les étapes (1 à 7)
    python run_pipeline.py --skip-extraction --ia --spark
"""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_FINALE = BASE_DIR / "data_finale"


def lancer(relatif, args=None):
    script = BASE_DIR / relatif
    cmd = [sys.executable, str(script)] + (args or [])
    print(f"\n{'=' * 70}\n▶ {relatif}\n{'=' * 70}")
    res = subprocess.run(cmd, cwd=BASE_DIR)
    if res.returncode != 0:
        print(f"⚠ Étape {relatif} terminée avec le code {res.returncode}")
    return res.returncode == 0


def choisir_dataset_final():
    candidats = [
        BASE_DIR / "04_IA_Gemini" / "offres_enrichies_ia.xlsx",
        BASE_DIR / "03_Machine_Learning" / "offres_classifiees_ml.xlsx",
        BASE_DIR / "02_Preprocessing" / "data_intermediaires" / "offres_preprocessees.xlsx",
    ]
    for p in candidats:
        if p.exists():
            destination = DATA_FINALE / "offres_finales.xlsx"
            shutil.copy2(p, destination)
            print(f"Dataset final : {destination} (copié depuis {p.name})")
            return destination
    raise FileNotFoundError("Aucun dataset produit.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--skip-extraction", action="store_true")
    parser.add_argument("--ia", action="store_true")
    parser.add_argument("--spark", action="store_true")
    parser.add_argument("--mongo", action="store_true")
    parser.add_argument("--pages", type=int, default=2)
    args = parser.parse_args()

    DATA_FINALE.mkdir(exist_ok=True)
    if not args.skip_extraction:
        lancer("01_Extraction/extraire_rapidapi.py", ["--pages", str(args.pages)])
        lancer("01_Extraction/extraire_rekrute.py")

    ok = lancer("02_Preprocessing/pipeline.py")
    if not ok:
        sys.exit("Pipeline interrompu : vérifie les données brutes.")
    lancer("03_Machine_Learning/classifier_offres.py")
    if args.ia or args.full:
        lancer("04_IA_Gemini/enrichir_ia.py")
    choisir_dataset_final()
    if args.spark or args.full:
        lancer("05_Big_Data_Spark/spark_transformation.py")
    if args.mongo or args.full:
        lancer("06_Database_MongoDB/charger_mongodb.py")

    print("\n✅ Pipeline terminé. Dashboard : python -m streamlit run 07_Dashboard/app.py")


if __name__ == "__main__":
    main()
