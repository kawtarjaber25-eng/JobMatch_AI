"""Transformation distribuée avec Apache Spark (PySpark).

Le dataset consolidé est distribué dans Spark, nettoyé et agrégé en parallèle.
Les résultats sont ensuite écrits en Parquet (pyarrow) et en agrégats CSV
lisibles par le dashboard / Excel.

Cette approche évite le dépendance à `winutils.exe` / `HADOOP_HOME` sous Windows
tout en gardant le calcul distribué dans Spark. Sur un cluster Linux, on peut
remplacer les exports pandas par `df.write.parquet(...)` directement.

Prérequis : Java 17+ et `pip install pyspark pyarrow`.
Usage :
    python spark_transformation.py
"""
import os
import sys
from pathlib import Path

import pandas as pd
from pyspark.sql import SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import DateType, DoubleType, IntegerType, StringType

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
from config import DATA_FINALE  # noqa: E402

DOSSIER = Path(__file__).resolve().parent
ENTREE = BASE_DIR / "03_Machine_Learning" / "offres_classifiees_ml.xlsx"
PARQUET = DOSSIER / "parquet" / "offres.parquet"
AGREGATS = DOSSIER / "agregats"


def exporter_csv(nom, sdf):
    """Collecte un agrégat Spark et l'écrit en CSV UTF-8 compatible Excel."""
    pdf = sdf.toPandas()
    path = AGREGATS / f"{nom}.csv"
    pdf.to_csv(path, index=False, encoding="utf-8-sig", sep=";")
    print(f"  Agrégat {nom} : {len(pdf)} lignes -> {path.name}")


def main():
    if not ENTREE.exists():
        raise FileNotFoundError("Lance d'abord le pipeline et la classification")
    # Sur Windows, le lanceur « Python est introuvable » du Microsoft Store
    # peut être pris par les workers Spark : on force l'interpréteur du .venv.
    os.environ["PYSPARK_PYTHON"] = sys.executable
    os.environ["PYSPARK_DRIVER_PYTHON"] = sys.executable

    pdf = pd.read_excel(ENTREE)
    print(f"Dataset source : {ENTREE.name} ({len(pdf)} lignes)")

    # Types pandas compatibles Spark (dates -> date Python, NA -> None)
    for col in ("date_publication", "date_collecte"):
        if col in pdf.columns:
            pdf[col] = pd.to_datetime(pdf[col], errors="coerce").dt.date
    pdf = pdf.astype(object).where(pd.notna(pdf), None)

    spark = (
        SparkSession.builder
        .appName("JobMatchAI-Transformation")
        .master("local[*]")
        .config("spark.sql.shuffle.partitions", "8")
        .config("spark.sql.execution.arrow.pyspark.enabled", "false")
        .config("spark.ui.showConsoleProgress", "false")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("ERROR")

    df = spark.createDataFrame(pdf)
    for col in ("titre", "entreprise", "ville", "pays", "domaine", "lien"):
        if col in df.columns:
            df = df.withColumn(col, F.trim(F.col(col).cast(StringType())))
    if "date_publication" in df.columns:
        df = df.withColumn("date_publication", F.to_date(F.col("date_publication").cast(DateType())))
    if "confiance_clf" in df.columns:
        df = df.withColumn("confiance_clf", F.col("confiance_clf").cast(DoubleType()))
    if "nombre_competences" in df.columns:
        df = df.withColumn("nombre_competences", F.col("nombre_competences").cast(IntegerType()))
    if "completude" in df.columns:
        df = df.withColumn("completude", F.col("completude").cast(DoubleType()))
    df = df.filter(F.col("titre").isNotNull() & (F.col("titre") != ""))
    if "lien" in df.columns:
        df = df.dropDuplicates(["lien"])
    if "domaine" in df.columns:
        df = df.withColumn("domaine", F.coalesce(F.col("domaine"), F.lit("Autre / Non classé")))

    # Partitionnement distribué par domaine avant collecte
    df_part = df.repartition("domaine") if "domaine" in df.columns else df
    resultat = df_part.toPandas()
    PARQUET.parent.mkdir(parents=True, exist_ok=True)
    AGREGATS.mkdir(parents=True, exist_ok=True)
    resultat.to_parquet(PARQUET, index=False)
    print(f"Parquet écrit : {PARQUET} ({len(resultat)} offres)")

    if "domaine" in df.columns:
        exporter_csv("par_domaine", df.groupBy("domaine").agg(
            F.count("*").alias("offres"),
            F.round(F.avg("completude"), 1).alias("completude_moyenne"),
        ).orderBy(F.desc("offres")))

    if "pays" in df.columns and "domaine" in df.columns:
        exporter_csv("par_pays_domaine", df.groupBy("pays", "domaine").agg(
            F.count("*").alias("offres")
        ).orderBy(F.desc("offres")))

    if "ville" in df.columns:
        exporter_csv("par_ville", df.filter(F.col("ville").isNotNull()).groupBy("ville").agg(
            F.count("*").alias("offres")
        ).orderBy(F.desc("offres")))

    if "date_publication" in df.columns:
        exporter_csv("par_mois", df.filter(F.col("date_publication").isNotNull()).groupBy(
            F.date_format(F.col("date_publication"), "yyyy-MM").alias("mois")
        ).agg(F.count("*").alias("offres")).orderBy("mois"))

    if "competences_detectees" in df.columns:
        expl = df.select(F.explode(F.split(F.col("competences_detectees"), ",\\s*")).alias("competence"))
        expl = expl.filter(F.trim(F.col("competence")) != "").select(F.trim(F.col("competence")).alias("competence"))
        exporter_csv("top_competences", expl.groupBy("competence").agg(
            F.count("*").alias("offres")
        ).orderBy(F.desc("offres")))

    spark.stop()
    print("\nTransformation Spark terminée.")


if __name__ == "__main__":
    main()
