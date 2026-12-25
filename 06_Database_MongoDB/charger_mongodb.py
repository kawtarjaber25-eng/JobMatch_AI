"""Chargement du dataset final dans MongoDB (base NoSQL) + index + agrégations.

Configuration dans .env :
    MONGO_URI=mongodb://localhost:27017        (ou URI MongoDB Atlas)
    MONGO_DB=jobmatch_ai
    MONGO_COLLECTION=offres

Usage :
    python charger_mongodb.py
"""
import os
import sys
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from pymongo import ASCENDING, DESCENDING, MongoClient, TEXT

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
from config import DATA_FINALE, ENV_FILE  # noqa: E402

load_dotenv(ENV_FILE)
DOSSIER = Path(__file__).resolve().parent
ENTREE = BASE_DIR / "03_Machine_Learning" / "offres_classifiees_ml.xlsx"

def nettoyer_doc(row):
    doc = {}
    for k, v in row.items():
        if pd.isna(v):
            doc[k] = None
        elif hasattr(v, "isoformat"):
            doc[k] = v.isoformat()
        else:
            doc[k] = v.item() if hasattr(v, "item") else v
    return doc


def main():
    if not ENTREE.exists():
        raise FileNotFoundError("Lance d'abord le pipeline et la classification")
    uri = os.getenv("MONGO_URI", "mongodb://localhost:27017")
    db_name = os.getenv("MONGO_DB", "jobmatch_ai")
    col_name = os.getenv("MONGO_COLLECTION", "offres")

    df = pd.read_excel(ENTREE)
    print(f"Chargement de {len(df)} offres depuis {ENTREE.name}")

    try:
        client = MongoClient(uri, serverSelectionTimeoutMS=5000)
        client.admin.command("ping")
    except Exception as exc:
        print(f"Connexion MongoDB impossible ({uri}) : {exc}")
        print("Installe/démarre MongoDB Community ou mets une URI Atlas dans .env (MONGO_URI).")
        print("Le dataset Excel/Parquet reste utilisable sans MongoDB.")
        return

    db = client[db_name]
    col = db[col_name]

    docs = [nettoyer_doc(row) for _, row in df.iterrows()]
    result = []
    for doc in docs:
        oid = doc.get("id_offre")
        if oid:
            col.replace_one({"id_offre": oid}, doc, upsert=True)
            result.append(oid)

    col.create_index([("id_offre", ASCENDING)], unique=True)
    col.create_index([("date_publication", DESCENDING)])
    col.create_index([("domaine", ASCENDING)])
    col.create_index([("pays", ASCENDING), ("ville", ASCENDING)])
    col.create_index([("titre", TEXT), ("description", TEXT)])

    print(f"Mongo OK : {len(result)} documents upsertés dans {db_name}.{col_name}")
    print("Indexes créés : id_offre (unique), date_publication, domaine, pays/ville, texte")

    # Exemple d'agrégation NoSQL
    top = list(col.aggregate([
        {"$match": {"domaine": {"$ne": None}}},
        {"$group": {"_id": "$domaine", "offres": {"$sum": 1},
                    "completude_moy": {"$avg": "$completude"}}},
        {"$sort": {"offres": -1}},
    ]))
    print("\nAgrégation par domaine :")
    for r in top:
        print(f"  {r['_id']}: {r['offres']} offres")
    client.close()


if __name__ == "__main__":
    main()
