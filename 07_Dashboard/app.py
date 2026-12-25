"""JobMatch AI — portail des domaines + tableaux de bord interactifs."""

import sys
from pathlib import Path
from cv_matching import afficher_cv_matching
import pandas as pd
import plotly.express as px
import streamlit as st
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from config import DATA_FINALE, ENV_FILE  # noqa: E402

load_dotenv(ENV_FILE)

st.set_page_config(
    page_title="JobMatch AI",
    page_icon="💼",
    layout="wide",
    initial_sidebar_state="collapsed"
)
st.markdown("""
<style>
header[data-testid="stHeader"] {
    display: none !important;
}

div[data-testid="stToolbar"] {
    display: none !important;
}

div[data-testid="stDecoration"] {
    display: none !important;
}

#MainMenu, footer {
    display: none !important;
}

div[data-testid="stAppViewBlockContainer"] {
    padding-top: 1rem !important;
}
</style>
""", unsafe_allow_html=True)
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&display=swap');

html, body, [class*="css"] {
    font-family: 'DM Sans', sans-serif;
}

.stApp {
    background: #f5f7fb;
}

.block-container {
    padding-top: 1.4rem;
    padding-bottom: 3rem;
    max-width: 1450px;
}

.hero {
    padding: 42px 46px;
    border-radius: 24px;
    color: white;
    margin: 8px 0 28px;
    background: linear-gradient(
        115deg,
        rgba(8,28,54,.96),
        rgba(13,91,112,.82)
    ),
    url('https://images.unsplash.com/photo-1497366754035-f200968a6e72?auto=format&fit=crop&w=1800&q=85');
    background-size: cover;
    background-position: center;
}

.hero h1 {
    color: white;
    font-size: 2.7rem;
    line-height: 1.1;
    margin: 0 0 12px;
    font-weight: 800;
}

.hero p {
    color: #e4eef5;
    font-size: 1.08rem;
    max-width: 760px;
}

.eyebrow {
    text-transform: uppercase;
    letter-spacing: 2px;
    font-size: .75rem;
    font-weight: 700;
    color: #78d6d0;
}

.section-title {
    font-size: 1.65rem;
    font-weight: 800;
    color: #142d48;
    margin: 26px 0 5px;
}

.section-sub {
    color: #68798d;
    margin-bottom: 20px;
}

.domain-card {
    background: white;
    border: 1px solid #e7edf3;
    border-radius: 18px;
    overflow: hidden;
    box-shadow: 0 5px 22px rgba(20,45,72,.07);
    margin-bottom: 8px;
}

.domain-card img {
    width: 100%;
    height: 150px;
    object-fit: cover;
    display: block;
}

.domain-card .inside {
    padding: 15px 17px 18px;
}

.domain-card h3 {
    font-size: 1.08rem;
    color: #17324e;
    margin: 0 0 6px;
}

.domain-card p {
    font-size: .86rem;
    color: #718096;
    min-height: 38px;
    margin: 0 0 8px;
}

.domain-card .count {
    font-size: .78rem;
    color: #0b8f91;
    font-weight: 700;
}

.metric-card {
    background: white;
    border: 1px solid #e7edf3;
    border-radius: 16px;
    padding: 17px 19px;
}

.metric-label {
    font-size: .83rem;
    color: #718096;
}

.metric-value {
    font-size: 1.8rem;
    font-weight: 800;
    color: #17324e;
}

div.stButton > button {
    border-radius: 10px;
    font-weight: 700;
    min-height: 42px;
}

div.stButton > button[kind="primary"] {
    background: #087f83;
    border-color: #087f83;
}

footer {
    visibility: hidden;
}
</style>
""", unsafe_allow_html=True)


@st.cache_data(show_spinner=False)
def charger_donnees():

    candidats = [
        BASE_DIR / "04_IA_Gemini" / "offres_enrichies_ia.xlsx",
        DATA_FINALE / "offres_finales.xlsx",
        BASE_DIR / "03_Machine_Learning" / "offres_classifiees_ml.xlsx",
        BASE_DIR / "02_Preprocessing" / "data_intermediaires" / "offres_preprocessees.xlsx",
    ]

    for path in candidats:

        if path.exists():

            data = pd.read_excel(path)
            data.attrs["source"] = path.name

            return data

    return pd.DataFrame()


df = charger_donnees()

if df.empty:

    st.error(
        "Aucune donnée trouvée. Vérifie les fichiers de sortie du pipeline."
    )

    st.stop()


for col in ["domaine", "pays", "ville", "titre", "entreprise"]:

    if col in df.columns:

        df[col] = df[col].fillna("").astype(str).str.strip()


if "domaine" not in df.columns:

    st.error("La colonne 'domaine' est absente du dataset.")

    st.stop()


DOMAINES_CONFIG = {

    "Informatique & Data": (
        "Développement logiciel, data, réseaux, systèmes et intelligence artificielle.",
        "https://images.unsplash.com/photo-1519389950473-47ba0277781c?auto=format&fit=crop&w=900&q=85"
    ),

    "Marketing & Communication": (
        "Marketing digital, communication, publicité, contenu et stratégie de marque.",
        "https://images.unsplash.com/photo-1552664730-d307ca884978?auto=format&fit=crop&w=900&q=85"
    ),

    "Finance & Comptabilité": (
        "Comptabilité, audit, contrôle de gestion, finance et banque.",
        "https://images.unsplash.com/photo-1460925895917-afdab827c52f?auto=format&fit=crop&w=900&q=85"
    ),

    "Ingénierie & Industrie": (
        "Ingénierie, production, maintenance, qualité et métiers industriels.",
        "https://images.unsplash.com/photo-1581091226825-a6a2a5aee158?auto=format&fit=crop&w=900&q=85"
    ),

    "https://images.unsplash.com/photo-1507238691740-187a5b1d37b8?auto=format&fit=crop&w=900&q=85"

    "Commerce & Ventes": (
        "Vente, développement commercial, relation client et négociation.",
        "https://images.unsplash.com/photo-1556761175-b413da4baf72?auto=format&fit=crop&w=900&q=85"
    ),

    "Ressources Humaines": (
        "Recrutement, gestion des talents, formation et administration RH.",
        "https://images.unsplash.com/photo-1521737711867-e3b97375f902?auto=format&fit=crop&w=900&q=85"
    ),

    "Santé & Parapharmacie": (
        "Métiers de la santé, pharmacie, soins et accompagnement médical.",
        "https://images.unsplash.com/photo-1576091160399-112ba8d25d1d?auto=format&fit=crop&w=900&q=85"
    ),

    "Administration & Support": (
        "Assistanat, secrétariat, gestion administrative et support opérationnel.",
        "https://images.unsplash.com/photo-1497215842964-222b430dc094?auto=format&fit=crop&w=900&q=85"
    ),
}


GLOBAL_IMAGE = (
    "https://images.unsplash.com/photo-1522071820081-009f0129c71c"
    "?auto=format&fit=crop&w=1200&q=85"
)

domain_values = sorted(
    x for x in df["domaine"].dropna().unique()
    if str(x).strip()
)

domain_counts = df["domaine"].value_counts().to_dict()


if "selected_domain" not in st.session_state:

    st.session_state.selected_domain = None


st.markdown("### 💼 JobMatch AI")

col1, col2 = st.columns([3, 1])

with col1:
    st.caption(
        "Explorez les opportunités. Comprenez le marché. Décidez avec la data."
    )

with col2:
    if st.button("📄 Analyser mon CV", use_container_width=True):
        st.session_state.selected_domain = "__CV__"
        st.rerun()
if st.session_state.selected_domain == "__CV__":

    if st.button("← Retour aux domaines"):
        st.session_state.selected_domain = None
        st.rerun()

    afficher_cv_matching()

    st.stop()

if st.session_state.selected_domain is not None:

    if st.button("← Retour aux domaines"):

        st.session_state.selected_domain = None

        st.rerun()


# =====================================================
# PAGE D'ACCUEIL : CHOIX DES DOMAINES
# =====================================================

if st.session_state.selected_domain is None:

    st.html("""
    <div class="hero">

        <div class="eyebrow">
            Votre explorateur intelligent du marché de l'emploi
        </div>

        <h1>
            Trouvez votre univers<br>
            professionnel.
        </h1>

        <p>
            Explorez les offres d'emploi au Maroc et à l'international.
            Choisissez un domaine pour découvrir ses opportunités et ses tendances,
            ou consultez la vision globale du marché.
        </p>

    </div>
    """)


    a, b, c = st.columns(3)

    for col, label, value in [

        (a, "Offres disponibles", f"{len(df):,}".replace(",", " ")),

        (
            b,
            "Domaines professionnels",
            str(df["domaine"].replace("", pd.NA).nunique())
        ),

        (
            c,
            "Pays couverts",
            str(df["pays"].replace("", pd.NA).nunique())
            if "pays" in df.columns else "—"
        ),

    ]:

        with col:

            st.html(
                f"""
                <div class="metric-card">

                    <div class="metric-label">
                        {label}
                    </div>

                    <div class="metric-value">
                        {value}
                    </div>

                </div>
                """
            )


    st.markdown(
        """
        <div class="section-title">
            Explorez par domaine
        </div>

        <div class="section-sub">
            Choisissez un univers pour accéder à son tableau de bord dédié.
        </div>
        """,
        unsafe_allow_html=True
    )


    st.html(
        f"""
        <div class="domain-card">

            <img src="{GLOBAL_IMAGE}">

            <div class="inside">

                <h3>🌍 Tous les domaines</h3>

                <p>
                    Vue complète du marché : comparaison des secteurs,
                    répartition géographique et ensemble des offres.
                </p>

                <div class="count">
                    {len(df)} offres · Vue globale
                </div>

            </div>

        </div>
        """
    )


    if st.button(
        "Explorer tous les domaines →",
        key="global",
        type="primary",
        use_container_width=True
    ):

        st.session_state.selected_domain = "__ALL__"

        st.rerun()


    ordered = (
        [d for d in DOMAINES_CONFIG if d in domain_values]
        + [d for d in domain_values if d not in DOMAINES_CONFIG]
    )


    for start in range(0, len(ordered), 3):

        cols = st.columns(3)

        for col, domain in zip(cols, ordered[start:start + 3]):

            desc, img = DOMAINES_CONFIG.get(
                domain,
                (
                    "Découvrez les offres et tendances de ce domaine.",
                    GLOBAL_IMAGE
                )
            )

            with col:

                st.html(
                    f"""
                    <div class="domain-card">

                        <img src="{img}">

                        <div class="inside">

                            <h3>{domain}</h3>

                            <p>{desc}</p>

                            <div class="count">
                                {domain_counts.get(domain, 0)}
                                offres disponibles
                            </div>

                        </div>

                    </div>
                    """
                )


                if st.button(
                    "Explorer →",
                    key=f"domain_{start}_{domain}",
                    use_container_width=True
                ):

                    st.session_state.selected_domain = domain

                    st.rerun()


    st.stop()


# =====================================================
# TABLEAU DE BORD : DOMAINE OU VUE GLOBALE
# =====================================================

selected = st.session_state.selected_domain

is_global = selected == "__ALL__"

if is_global:

    f = df.copy()

else:

    f = df[df["domaine"] == selected].copy()


st.markdown(
    f"""
    <div class="section-title">
        {
            "Vue globale du marché de l’emploi"
            if is_global else selected
        }
    </div>
    """,
    unsafe_allow_html=True
)


st.markdown(
    """
    <div class="section-sub">
        Analyse des offres et tendances à partir des données disponibles
        dans JobMatch AI.
    </div>
    """,
    unsafe_allow_html=True
)


st.caption(
    f"Source : {df.attrs.get('source', 'dataset')} · {len(f)} offres dans cette vue"
)


# =====================================================
# FILTRES
# =====================================================

with st.sidebar:

    st.header("🔎 Filtres")

    if st.button("↻ Recharger les données"):

        st.cache_data.clear()

        st.rerun()


    search = st.text_input(
        "Mot-clé (poste, entreprise, compétence)"
    )


    countries = st.multiselect(
        "Pays",
        sorted(
            x for x in f.get(
                "pays",
                pd.Series(dtype=str)
            ).unique() if x
        )
    )


    cities = st.multiselect(
        "Ville",
        sorted(
            x for x in f.get(
                "ville",
                pd.Series(dtype=str)
            ).unique() if x
        )
    )


    exp_opts = (
        sorted(f["niveau_experience"].dropna().astype(str).unique())
        if "niveau_experience" in f.columns else []
    )

    experiences = st.multiselect(
        "Niveau d'expérience",
        exp_opts
    )


    contract_opts = (
        sorted(f["type_contrat"].dropna().astype(str).unique())
        if "type_contrat" in f.columns else []
    )

    contracts = st.multiselect(
        "Type de contrat",
        contract_opts
    )


if countries:

    f = f[f["pays"].isin(countries)]


if cities:

    f = f[f["ville"].isin(cities)]


if experiences and "niveau_experience" in f.columns:

    f = f[
        f["niveau_experience"].astype(str).isin(experiences)
    ]


if contracts and "type_contrat" in f.columns:

    f = f[
        f["type_contrat"].astype(str).isin(contracts)
    ]


if search.strip():

    cols_search = [
        c for c in [
            "titre",
            "entreprise",
            "competences_detectees",
            "description"
        ]
        if c in f.columns
    ]

    mask = (
        f[cols_search]
        .fillna("")
        .astype(str)
        .agg(" ".join, axis=1)
        .str.casefold()
        .str.contains(
            search.casefold().strip(),
            regex=False
        )
    )

    f = f[mask]


if f.empty:

    st.warning(
        "Aucune offre ne correspond aux filtres sélectionnés."
    )

    st.stop()


# =====================================================
# INDICATEURS KPI
# =====================================================

k1, k2, k3, k4 = st.columns(4)

k1.metric(
    "Offres affichées",
    f"{len(f):,}".replace(",", " ")
)

k2.metric(
    "Entreprises",
    f["entreprise"].replace("", pd.NA).nunique()
    if "entreprise" in f.columns else "—"
)

k3.metric(
    "Pays",
    f["pays"].replace("", pd.NA).nunique()
    if "pays" in f.columns else "—"
)

k4.metric(
    "Complétude moyenne",
    f"{f['completude'].mean():.0f} %"
    if "completude" in f.columns
    and f["completude"].notna().any()
    else "—"
)


# =====================================================
# GRAPHIQUES
# =====================================================

left, right = st.columns(2)


with left:

    st.subheader("Répartition géographique")

    if "pays" in f.columns:

        country_data = (
            f[f["pays"] != ""]["pays"]
            .value_counts()
            .head(12)
            .rename_axis("Pays")
            .reset_index(name="Offres")
        )

        if not country_data.empty:

            fig = px.bar(
                country_data,
                x="Offres",
                y="Pays",
                orientation="h",
                text="Offres",
                color="Offres",
                color_continuous_scale="Teal",
                template="plotly_white"
            )

            fig.update_layout(
                height=360,
                yaxis={"categoryorder": "total ascending"},
                coloraxis_showscale=False
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )


with right:

    st.subheader("Types de contrat")

    if "type_contrat" in f.columns:

        contract_data = (
            f["type_contrat"]
            .fillna("Non précisé")
            .value_counts()
            .rename_axis("Contrat")
            .reset_index(name="Offres")
        )

        fig = px.pie(
            contract_data,
            names="Contrat",
            values="Offres",
            hole=.55,
            template="plotly_white"
        )

        fig.update_layout(height=360)

        st.plotly_chart(
            fig,
            use_container_width=True
        )


# =====================================================
# COMPARAISON DES DOMAINES
# =====================================================

if is_global:

    st.subheader("Comparaison des domaines")

    domain_data = (
        f["domaine"]
        .replace("", "Non classé")
        .value_counts()
        .rename_axis("Domaine")
        .reset_index(name="Offres")
    )

    fig = px.bar(
        domain_data,
        x="Offres",
        y="Domaine",
        orientation="h",
        text="Offres",
        color="Offres",
        color_continuous_scale="Teal",
        template="plotly_white"
    )

    fig.update_layout(
        height=420,
        yaxis={"categoryorder": "total ascending"},
        coloraxis_showscale=False
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )


# =====================================================
# COMPÉTENCES LES PLUS DEMANDÉES
# =====================================================

if "competences_detectees" in f.columns:

    st.subheader("Compétences les plus demandées")

    counts = {}

    for value in f["competences_detectees"].dropna():

        for skill in str(value).split(","):

            skill = skill.strip()

            if skill:

                counts[skill] = counts.get(skill, 0) + 1


    if counts:

        skills = pd.DataFrame(
            sorted(
                counts.items(),
                key=lambda x: x[1],
                reverse=True
            )[:12],
            columns=["Compétence", "Offres"]
        )

        fig = px.bar(
            skills,
            x="Offres",
            y="Compétence",
            orientation="h",
            text="Offres",
            color="Offres",
            color_continuous_scale="Teal",
            template="plotly_white"
        )

        fig.update_layout(
            height=380,
            yaxis={"categoryorder": "total ascending"},
            coloraxis_showscale=False
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )


# =====================================================
# TABLEAU DES OFFRES D'EMPLOI
# =====================================================

st.subheader("Offres d'emploi")


display_cols = [
    c for c in [
        "titre",
        "entreprise",
        "ville",
        "pays",
        "domaine",
        "date_publication",
        "niveau_experience",
        "type_contrat",
        "competences_detectees",
        "lien"
    ]
    if c in f.columns
]


table = f[display_cols].copy()


if "date_publication" in table.columns:

    table["date_publication"] = (
        pd.to_datetime(
            table["date_publication"],
            errors="coerce"
        )
        .dt.strftime("%Y-%m-%d")
    )


st.dataframe(
    table,
    use_container_width=True,
    hide_index=True,
    height=550,
    row_height=45,
    column_config={
        "titre": st.column_config.TextColumn(
            "Poste",
            width="large"
        ),
        "entreprise": st.column_config.TextColumn(
            "Entreprise",
            width="medium"
        ),
        "ville": st.column_config.TextColumn(
            "Ville",
            width="medium"
        ),
        "pays": st.column_config.TextColumn(
            "Pays",
            width="small"
        ),
        "domaine": st.column_config.TextColumn(
            "Domaine",
            width="medium"
        ),
        "date_publication": st.column_config.DateColumn(
            "Date de publication",
            format="DD/MM/YYYY"
        ),
        "niveau_experience": st.column_config.TextColumn(
            "Expérience",
            width="medium"
        ),
        "type_contrat": st.column_config.TextColumn(
            "Contrat",
            width="medium"
        ),
        "competences_detectees": st.column_config.TextColumn(
            "Compétences",
            width="large"
        ),
        "lien": st.column_config.LinkColumn(
            "Consulter l'offre",
            display_text="🔗 Ouvrir",
            width="small"
        )
    }
)


st.download_button(
    "⬇️ Exporter les offres affichées (CSV)",
    data=table.to_csv(
        index=False,
        sep=";"
    ).encode("utf-8-sig"),
    file_name="jobmatch_offres_filtrees.csv",
    mime="text/csv"
)


st.caption(
    "JobMatch AI · Analyse intelligente des offres d'emploi au Maroc et à l'international."
)