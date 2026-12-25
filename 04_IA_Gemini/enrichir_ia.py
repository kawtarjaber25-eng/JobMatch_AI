"""Enrichissement par IA générative : Gemini en primaire, Ollama en repli.

Cas d'usage :
- classer les offres ambiguës (faible confiance ML ou désaccord avec les règles) ;
- proposer les champs manquants UNIQUEMENT s'ils sont explicitement présents
  dans le titre ou la description (jamais inventés).

Gemini : clé GEMINI_API_KEY dans .env, modèle GEMINI_MODEL (défaut gemini-2.5-flash).
Repli automatique : Ollama local (OLLAMA_MODEL, défaut qwen2.5:3b) si la clé
Gemini est absente, refusée (403 free tier / billing) ou en quota.

Usage :
    python enrichir_ia.py                 # traite les offres à vérifier
    python enrichir_ia.py --limite 50
    python enrichir_ia.py --provider ollama
    python enrichir_ia.py --provider gemini
"""
import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

import pandas as pd
import requests
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))
from config import DOMAINES, ENV_FILE  # noqa: E402

load_dotenv(ENV_FILE)

DOSSIER = Path(__file__).resolve().parent
ML_FILE = BASE_DIR / "03_Machine_Learning" / "offres_classifiees_ml.xlsx"
A_REVOIR = BASE_DIR / "03_Machine_Learning" / "a_classifier_par_ia.xlsx"
CACHE = DOSSIER / "cache_ia.xlsx"
SORTIE = DOSSIER / "offres_enrichies_ia.xlsx"
OLLAMA_URL = "http://localhost:11434/api/generate"


def prompt_json(row):
    domaines = ", ".join(DOMAINES)
    return f"""Tu es un expert en recrutement et en qualité de données.
Analyse cette offre d'emploi et réponds UNIQUEMENT avec un objet JSON valide.

Domaines possibles : {domaines}

Règles strictes :
- « domaine » doit être EXACTEMENT l'un des domaines ci-dessus.
- « entreprise », « ville » et « experience » ne doivent être remplis QUE si
  l'information est explicitement écrite dans le titre ou la description ;
  sinon utilise null (ne devine jamais).
- « type_contrat » : CDI, CDD, Stage, Alternance, Freelance ou null.
- « justification » : une phrase courte en français.

Format attendu :
{{"domaine": "...", "entreprise": null, "ville": null, "experience": null,
  "type_contrat": null, "justification": "..."}}

Titre : {row.get('titre') or ''}
Entreprise connue : {row.get('entreprise') or ''}
Ville connue : {row.get('ville') or ''}
Secteur : {row.get('secteur') or ''}
Description : {str(row.get('description') or '')[:700]}
"""


def extraire_json(texte):
    texte = str(texte).strip()
    texte = re.sub(r"^```(?:json)?\s*|\s*```$", "", texte, flags=re.I)
    m = re.search(r"\{.*\}", texte, flags=re.S)
    if not m:
        raise ValueError("Pas de JSON dans la réponse")
    obj = json.loads(m.group(0))
    if obj.get("domaine") not in DOMAINES:
        obj["domaine"] = "Autre / Non classé"
    return obj


def appeler_gemini(prompt, retry=2):
    from google import genai
    from google.genai import types

    key = os.getenv("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("GEMINI_API_KEY absente de .env")
    client = genai.Client(api_key=key)
    modele = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    for essai in range(retry + 1):
        try:
            rep = client.models.generate_content(
                model=modele,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0,
                ),
            )
            return extraire_json(rep.text), f"Gemini ({modele})"
        except Exception as exc:
            msg = str(exc)
            if "403" in msg or "429" in msg or "RESOURCE_EXHAUSTED" in msg or "PERMISSION_DENIED" in msg:
                if "403" in msg:
                    raise RuntimeError(f"Gemini 403 (free tier / billing) : {msg[:160]}") from exc
                time.sleep(2 * (essai + 1))
                continue
            if essai == retry:
                raise RuntimeError(f"Gemini indisponible : {msg[:160]}") from exc
    raise RuntimeError("Gemini indisponible après retries")


def appeler_ollama(prompt):
    modele = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")
    rep = requests.post(
        OLLAMA_URL,
        json={
            "model": modele, "prompt": prompt, "stream": False, "format": "json",
            "options": {"num_ctx": 1536, "num_predict": 180, "temperature": 0},
        },
        timeout=180,
    )
    rep.raise_for_status()
    return extraire_json(rep.json()["response"]), f"Ollama ({modele})"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", choices=["auto", "gemini", "ollama"], default="auto")
    parser.add_argument("--limite", type=int, default=100)
    parser.add_argument("--delay", type=float, default=float(os.getenv("IA_DELAY", "0.2")))
    parser.add_argument("--toutes", action="store_true", help="Traiter toutes les offres, pas seulement les ambiguës")
    parser.add_argument("--workers", type=int, default=2, help="Appels IA simultanés")
    args = parser.parse_args()

    base = ML_FILE if ML_FILE.exists() else BASE_DIR / "02_Preprocessing" / "data_intermediaires" / "offres_preprocessees.xlsx"
    if not base.exists():
        raise FileNotFoundError("Lance d'abord pipeline.py puis classifier_offres.py")
    df = pd.read_excel(base)
    cibles = df if args.toutes else (pd.read_excel(A_REVOIR) if A_REVOIR.exists() else df[df.get("a_classifier_par_ia", True)])
    ids = set(cibles["id_offre"])
    a_faire = df[df["id_offre"].isin(ids)]
    print(f"Offres à enrichir : {len(a_faire)} / {len(df)} (provider={args.provider})")

    cache = {}
    if CACHE.exists():
        for _, r in pd.read_excel(CACHE).iterrows():
            cache[str(r["id_offre"])] = {
                "domaine_ia": r.get("domaine_ia"),
                "entreprise_ia": r.get("entreprise_ia"),
                "ville_ia": r.get("ville_ia"),
                "experience_ia": r.get("experience_ia"),
                "type_contrat_ia": r.get("type_contrat_ia"),
                "justification_ia": r.get("justification_ia"),
                "methode_ia": r.get("methode_ia"),
            }

    def sauver_cache():
        if not cache:
            return
        cdf = pd.DataFrame.from_dict(cache, orient="index").reset_index().rename(
            columns={"index": "id_offre"}
        )
        cdf.to_excel(CACHE, index=False)

    gemini_ok = args.provider in ("auto", "gemini")
    if gemini_ok and not os.getenv("GEMINI_API_KEY"):
        gemini_ok = False
        print("Clé Gemini absente -> repli Ollama")

    from concurrent.futures import ThreadPoolExecutor, as_completed
    
    a_faire = a_faire[~a_faire["id_offre"].astype(str).isin(cache)]
    a_faire = a_faire.head(args.limite)
    etat = {"gemini_ok": gemini_ok}

    def traiter(row):
        oid = str(row["id_offre"])
        prompt = prompt_json(row)
        resultat, methode = None, None
        if etat["gemini_ok"]:
            try:
                resultat, methode = appeler_gemini(prompt)
            except Exception as exc:
                print(f"  Gemini indisponible ({str(exc)[:90]}) -> repli Ollama", flush=True)
                etat["gemini_ok"] = False
        if resultat is None:
            try:
                resultat, methode = appeler_ollama(prompt)
            except Exception as exc:
                return oid, None, f"Erreur : {str(exc)[:100]}"
        return oid, resultat, methode

    traitees = 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(traiter, row) for _, row in a_faire.iterrows()]
        for futur in as_completed(futures):
            oid, resultat, methode = futur.result()
            if resultat is None:
                print(f"  ! {oid} : {methode}", flush=True)
                continue
            cache[oid] = {
                "domaine_ia": resultat.get("domaine"),
                "entreprise_ia": resultat.get("entreprise"),
                "ville_ia": resultat.get("ville"),
                "experience_ia": resultat.get("experience"),
                "type_contrat_ia": resultat.get("type_contrat"),
                "justification_ia": resultat.get("justification"),
                "methode_ia": methode,
            }
            traitees += 1
            if traitees % 5 == 0:
                sauver_cache()
                print(f"  {traitees} offres enrichies...", flush=True)
            if args.delay:
                time.sleep(args.delay)

    if cache:
        sauver_cache()
        cache_df = pd.DataFrame.from_dict(cache, orient="index").reset_index().rename(
            columns={"index": "id_offre"}
        )
        df = df.merge(cache_df, on="id_offre", how="left")

        # Application prudente : le domaine IA remplace le ML si le ML était incertain
        if "domaine_ia" in df.columns:
            incertain = df["confiance_clf"].fillna(0) < 0.60
            maj = incertain & df["domaine_ia"].notna()
            df.loc[maj, "domaine"] = df.loc[maj, "domaine_ia"]
            df.loc[maj, "methode_clf"] = df.loc[maj, "methode_ia"]
            df.loc[maj, "confiance_clf"] = 0.95
            df["a_classifier_par_ia"] = incertain & ~maj

        for cible, source in [
            ("entreprise", "entreprise_ia"), ("ville", "ville_ia"),
            ("experience", "experience_ia"), ("type_contrat", "type_contrat_ia"),
        ]:
            if source in df.columns:
                masque = df[cible].isna() & df[source].notna() & (df[source].astype(str).str.lower() != "non précisé")
                df.loc[masque, cible] = df.loc[masque, source]

    df.to_excel(SORTIE, index=False)
    print(f"\nNouvelles réponses IA : {traitees} | Cache total : {len(cache)}")
    print(f"Dataset enrichi : {SORTIE}")


if __name__ == "__main__":
    main()
