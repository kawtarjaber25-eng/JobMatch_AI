import re
from pathlib import Path

import pandas as pd
import streamlit as st

from pypdf import PdfReader
from docx import Document

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


# =====================================================
# CONFIGURATION
# =====================================================

BASE_DIR = Path(__file__).resolve().parent.parent

SKILLS = [
    "python", "java", "javascript", "php", "c++", "c#",
    "sql", "mysql", "mongodb", "postgresql", "oracle",
    "pandas", "numpy", "scikit-learn", "tensorflow",
    "pytorch", "machine learning", "deep learning",
    "data science", "data analysis", "power bi",
    "tableau", "excel", "spark", "pyspark",
    "hadoop", "docker", "kubernetes", "linux",
    "git", "github", "html", "css", "react",
    "angular", "node.js", "symfony", "laravel",
    "spring boot", "rest api", "flask", "django",
    "communication", "gestion de projet",
    "marketing", "comptabilité", "finance",
    "recrutement", "management"
]


# =====================================================
# EXTRACTION DU CV
# =====================================================

def extraire_texte_cv(fichier):

    extension = Path(fichier.name).suffix.lower()

    texte = ""

    if extension == ".pdf":

        reader = PdfReader(fichier)

        for page in reader.pages:

            texte += (page.extract_text() or "") + "\n"

    elif extension == ".docx":

        document = Document(fichier)

        for paragraph in document.paragraphs:

            texte += paragraph.text + "\n"

        for table in document.tables:

            for row in table.rows:

                texte += " ".join(
                    cell.text for cell in row.cells
                ) + "\n"

    return texte.strip()


# =====================================================
# EXTRACTION DES COMPETENCES
# =====================================================

def extraire_competences(texte):

    texte_normalise = texte.lower()

    competences = []

    for skill in SKILLS:

        pattern = r"(?<!\w)" + re.escape(skill.lower()) + r"(?!\w)"

        if re.search(pattern, texte_normalise):

            competences.append(skill)

    return sorted(set(competences))


# =====================================================
# CHARGEMENT DES OFFRES
# =====================================================

@st.cache_data(show_spinner=False)
def charger_offres():

    fichiers = [
        BASE_DIR / "04_IA_Gemini" / "offres_enrichies_ia.xlsx",
        BASE_DIR / "03_Machine_Learning" / "offres_classifiees_ml.xlsx",
        BASE_DIR / "02_Preprocessing" / "data_intermediaires" / "offres_preprocessees.xlsx",
        BASE_DIR / "data_finale" / "offres_finales.xlsx",
    ]

    for fichier in fichiers:

        if fichier.exists():

            df = pd.read_excel(fichier)

            st.session_state["source_offres"] = str(fichier)

            return df

    return pd.DataFrame()


# =====================================================
# PREPARATION DES OFFRES
# =====================================================

def preparer_offres(df):

    df = df.copy()

    df.columns = [
        str(col).strip().lower()
        for col in df.columns
    ]

    correspondances = {

        "titre": ["titre", "title", "poste", "job_title"],

        "entreprise": ["entreprise", "company", "company_name"],

        "description": ["description", "job_description"],

        "competences": [
            "competences_detectees",
            "competences",
            "skills"
        ],

        "ville": ["ville", "city"],

        "pays": ["pays", "country"],

        "lien": ["lien", "url", "link"],

        "domaine": ["domaine", "domain", "categorie"]

    }

    for destination, variantes in correspondances.items():

        if destination not in df.columns:

            for variante in variantes:

                if variante in df.columns:

                    df[destination] = df[variante]

                    break

        if destination not in df.columns:

            df[destination] = ""


    colonnes_texte = [

        "titre",
        "entreprise",
        "description",
        "competences",
        "ville",
        "pays",
        "lien",
        "domaine"

    ]

    for colonne in colonnes_texte:

        df[colonne] = (
            df[colonne]
            .fillna("")
            .astype(str)
        )

    df["texte_matching"] = (

     df["titre"] + " " +

     df["description"] + " " +

     df["competences"] + " " +

     df["domaine"] + " " +

     df.get("domaine_ia", pd.Series("", index=df.index)).fillna("").astype(str) + " " +

     df.get("experience_ia", pd.Series("", index=df.index)).fillna("").astype(str) + " " +

     df.get("type_contrat_ia", pd.Series("", index=df.index)).fillna("").astype(str)

    )

    df = df[
        df["texte_matching"].str.strip() != ""
    ].copy()

    return df.reset_index(drop=True)


# =====================================================
# CALCUL DU MATCHING
# =====================================================

def calculer_matching(texte_cv, offres):

    if offres.empty:

        return pd.DataFrame()

    textes = [

        texte_cv

    ] + offres["texte_matching"].tolist()


    vectorizer = TfidfVectorizer(

        stop_words=None,

        ngram_range=(1, 2),

        max_features=15000

    )

    try:

        matrice = vectorizer.fit_transform(textes)

        scores = cosine_similarity(

            matrice[0:1],

            matrice[1:]

        ).flatten()

    except ValueError:

        return pd.DataFrame()


    resultats = offres.copy()

    resultats["matching"] = scores * 100

    resultats["matching"] = (
        resultats["matching"].round(1)
    )

    return resultats.sort_values(

        "matching",

        ascending=False

    ).reset_index(drop=True)


# =====================================================
# INTERFACE STREAMLIT
# =====================================================

def afficher_cv_matching():

    st.html(
        """
        <div style="
            background:linear-gradient(110deg,#102b48,#087f83);
            padding:35px;
            border-radius:20px;
            color:white;
            margin-bottom:25px;
        ">

            <h1 style="color:white;">
                Analyse intelligente de votre CV
            </h1>

            <p style="color:#e2f1f2;">
                Importez votre CV et découvrez les offres
                qui correspondent le mieux à votre profil.
            </p>

        </div>
        """
    )


    fichier = st.file_uploader(

        "📄 Importez votre CV",

        type=["pdf", "docx"],

        help="Formats acceptés : PDF et DOCX"

    )


    if fichier is None:

        st.info(
            "Veuillez importer votre CV pour commencer l'analyse."
        )

        return


    if fichier.size > 10 * 1024 * 1024:

        st.error(
            "Le fichier dépasse la taille maximale de 10 Mo."
        )

        return


    if st.button(

        "🔍 Analyser mon CV et trouver les offres",

        type="primary",

        use_container_width=True

    ):

        with st.spinner(
            "Extraction et analyse de votre CV..."
        ):

            try:

                texte_cv = extraire_texte_cv(fichier)

                if len(texte_cv) < 30:

                    st.error(
                        "Le texte du CV est vide ou insuffisant. "
                        "Vérifiez que votre PDF n'est pas un scan image."
                    )

                    return


                competences_cv = extraire_competences(
                    texte_cv
                )

                df = charger_offres()

                if df.empty:

                    st.error(
                        "Aucun fichier contenant des offres n'a été trouvé."
                    )

                    return


                offres = preparer_offres(df)
                st.info(f"Source : {st.session_state.get('source_offres', 'Inconnue')}")
                st.info(f"Nombre d'offres disponibles pour le matching : {len(offres)}")
                resultats = calculer_matching(

                    texte_cv,

                    offres

                )


                if resultats.empty:

                    st.error(
                        "Impossible de calculer le matching."
                    )

                    return


                st.session_state["cv_resultats"] = resultats

                st.session_state["cv_competences"] = competences_cv

                st.session_state["cv_texte"] = texte_cv


            except Exception as erreur:

                st.error(
                    f"Erreur pendant l'analyse : {erreur}"
                )

                return


    if "cv_resultats" not in st.session_state:

        return


    resultats = st.session_state["cv_resultats"]

    competences_cv = st.session_state["cv_competences"]


    st.success("Analyse du CV terminée avec succès !")


    st.subheader("📊 Résumé de votre profil")


    col1, col2, col3 = st.columns(3)


    col1.metric(

        "Compétences détectées",

        len(competences_cv)

    )


    col2.metric(

        "Offres analysées",

        len(resultats)

    )


    col3.metric(

        "Meilleur matching",

        f"{resultats.iloc[0]['matching']} %"

    )


    st.subheader("🧠 Compétences identifiées")


    if competences_cv:

        st.write(

            " · ".join(competences_cv)

        )

    else:

        st.warning(
            "Aucune compétence de la liste n'a été détectée."
        )


    st.divider()


    st.subheader("🎯 Top 10 des offres recommandées")


    top10 = resultats.head(10)


    for numero, (_, offre) in enumerate(

        top10.iterrows(),

        start=1

    ):

        score = offre["matching"]

        with st.container(border=True):

            col1, col2 = st.columns([4, 1])


            with col1:

                st.markdown(

                    f"### {numero}. {offre['titre']}"

                )

                st.write(

                    f"🏢 {offre['entreprise']}"

                )

                st.write(

                    f"📍 {offre['ville']} · {offre['pays']}"

                )

                st.caption(

                    f"Domaine : {offre['domaine']}"

                )


            with col2:

                st.metric(

                    "Matching",

                    f"{score:.1f}%"

                )


            st.progress(

                min(float(score) / 100, 1.0)

            )


            if offre["lien"].startswith("http"):

                st.link_button(

                    "Consulter l'offre →",

                    offre["lien"]

                )


    st.divider()


    st.subheader("📚 Compétences à développer")


    texte_offres = " ".join(

        top10["texte_matching"].tolist()

    )

    competences_offres = extraire_competences(

        texte_offres

    )

    competences_manquantes = [

        skill

        for skill in competences_offres

        if skill not in competences_cv

    ]


    if competences_manquantes:

        st.write(

            "Compétences présentes dans les offres recommandées "
            "mais non détectées dans votre CV :"

        )

        st.info(

            " · ".join(competences_manquantes)

        )

    else:

        st.success(

            "Votre profil couvre les compétences détectées "
            "dans les offres recommandées."

        )


    st.caption(

        "Le score de matching mesure la similarité textuelle "
        "entre le CV et le contenu des offres. "
        "Il ne représente pas une garantie de recrutement."

    )