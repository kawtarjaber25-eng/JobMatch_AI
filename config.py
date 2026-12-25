"""Configuration partagée du projet JobMatch AI.

Toutes les listes métier (domaines, recherches, compétences, villes) sont
centralisées ici afin que l'extraction, le preprocessing, le ML, Spark et le
dashboard utilisent exactement les mêmes référentiels.
"""
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
ENV_FILE = BASE_DIR / ".env"
DATA_BRUNES = BASE_DIR / "01_Extraction" / "data_brutes"
DATA_INTERMEDIAIRES = BASE_DIR / "02_Preprocessing" / "data_intermediaires"
DATA_FINALE = BASE_DIR / "data_finale"
DATA_FINALE.mkdir(exist_ok=True)

# ---------------------------------------------------------------------------
# Domaines professionnels : le projet couvre TOUS les secteurs, pas seulement
# l'informatique (finance, design, marketing, RH, commerce, industrie...).
# ---------------------------------------------------------------------------
DOMAINES = [
    "Informatique & Data",
    "Finance & Comptabilité",
    "Design & Créatif",
    "Marketing & Communication",
    "Ressources Humaines",
    "Commerce & Ventes",
    "Administration & Support",
    "Ingénierie & Industrie",
    "Santé & Parapharmacie",
    "Autre / Non classé",
]

# Mots-clés par domaine (utilisés pour les règles de référence et le seed ML).
DOMAINE_KEYWORDS = {
    "Informatique & Data": [
        "data engineer", "data analyst", "data scientist", "machine learning",
        "développeur", "developpeur", "developer", "back-end", "backend",
        "front-end", "frontend", "full stack", "fullstack", "devops",
        "ingénieur informatique", "ingenieur informatique", "administrateur réseau",
        "administrateur systeme", "système", "sysadmin", "cloud", "pyramid",
        "java", "python", "php", ".net", "react", "angular", "sql", "bi ",
        "business intelligence", "power bi", "etl", "big data", "spark",
        "cybersécurité", "cybersecurite", "testeur", "qa ", "software",
        "technicien informatique", "support informatique", "informatique",
    ],
    "Finance & Comptabilité": [
        "comptable", "comptabilité", "comptabilite", "auditeur", "audit",
        "contrôleur de gestion", "controleur de gestion", "contrôle de gestion",
        "analyste financier", "analyste financiere", "finance", "financier",
        "financière", "fiscal", "fiscalité", "trésorier", "tresorier",
        "banque", "banquier", "credit", "crédit", "actuaire", "budget",
        "chargé de recouvrement", "payroll", "paie",
    ],
    "Design & Créatif": [
        "web designer", "webdesigner", "designer", "design graphique",
        "graphiste", "ux designer", "ui designer", "ux/ui", "product designer",
        "directeur artistique", "illustrateur", "photographe", "vidéaste",
        "motion designer", "figma", "photoshop", "design", "créatif",
    ],
    "Marketing & Communication": [
        "marketing", "seo", "sem", "community manager", "social media",
        "communication", "chargé de communication", "chargee de communication",
        "growth", "brand manager", "chef de produit marketing", "content",
        "rédacteur", "redacteur", "publicité", "publicite", "digital marketing",
        "e-commerce", "ecommerce", "événementiel", "evenementiel",
    ],
    "Ressources Humaines": [
        "ressources humaines", "rh ", "drh", "recruteur", "recrutement",
        "talent acquisition", "chargé de recrutement", "gestionnaire de paie",
        "responsable paie", "plan de formation", "responsable formation",
        "employee relations", "administration du personnel", "grh",
    ],
    "Commerce & Ventes": [
        "commercial", "commerciale", "business developer", "sales",
        "vente", "vendeur", "vendeuse", "account manager", "key account",
        "chargé d'affaires", "charge d'affaires", "développement commercial",
        "export", "négociateur", "negociateur", "prospection", "retail",
        "acheteur", "achats", "supply chain", "logistique",
    ],
    "Administration & Support": [
        "assistant administratif", "assistante administrative",
        "responsable administratif", "secrétaire", "secretaire",
        "office manager", "assistant de direction", "assistant de gestion",
        "agent d'accueil", "accueil", "standardiste", "huissier",
        "gestionnaire administratif", "back office", "back-office",
    ],
    "Ingénierie & Industrie": [
        "ingénieur", "ingenieur", "technicien", "maintenance", "production",
        "qualité", "qualite", "btp", "génie civil", "genie civil", "électricité",
        "electricite", "mécanique", "mecanique", "automatisation", "plc",
        "chantier", "architecture", "agroalimentaire", "chimie", "logisticien",
    ],
    "Santé & Parapharmacie": [
        "médecin", "medecin", "infirmier", "infirmière", "pharmacien",
        "pharmacienne", "kinésithérapeute", "kinesitherapeute", "dentiste",
        "sage-femme", "laboratoire", "biologiste", "santé", "sante",
        "paramédical", "paramedical", "clinique",
    ],
}

# ---------------------------------------------------------------------------
# Requêtes RapidAPI JSearch : volontairement multi-domaines et multi-villes.
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# Recherches RapidAPI JSearch : multi-domaines et multi-pays
# ---------------------------------------------------------------------------

RECHERCHES_RAPIDAPI = [

    # ================= INFORMATIQUE / DATA =================
    ("Data Engineer", "us"),
    ("Data Analyst", "ca"),
    ("Software Developer", "gb"),
    ("Développeur informatique", "fr"),
    ("Data Scientist", "de"),
    ("IT Support Engineer", "in"),
    ("Cloud Engineer", "au"),
    ("Développeur Python", "ma"),
    ("Data Engineer", "za"),
    ("Software Developer", "sn"),

    # ================= FINANCE / COMPTABILITE =================
    ("Accountant", "us"),
    ("Financial Analyst", "ca"),
    ("Comptable", "fr"),
    ("Finance Manager", "gb"),
    ("Auditor", "de"),
    ("Contrôleur de gestion", "ma"),
    ("Financial Controller", "au"),
    ("Comptable", "sn"),

    # ================= DESIGN / CREATIF =================
    ("UX UI Designer", "us"),
    ("Graphic Designer", "ca"),
    ("Web Designer", "fr"),
    ("Product Designer", "gb"),
    ("UI Designer", "de"),
    ("Designer graphique", "ma"),

    # ================= MARKETING / COMMUNICATION =================
    ("Digital Marketing Specialist", "us"),
    ("Marketing Manager", "ca"),
    ("Community Manager", "fr"),
    ("SEO Specialist", "gb"),
    ("Social Media Manager", "de"),
    ("Marketing Digital", "ma"),

    # ================= RESSOURCES HUMAINES =================
    ("Human Resources Manager", "us"),
    ("HR Specialist", "ca"),
    ("Responsable Ressources Humaines", "fr"),
    ("Talent Acquisition Specialist", "gb"),
    ("Recruitment Officer", "de"),
    ("Responsable RH", "ma"),

    # ================= COMMERCE / VENTES =================
    ("Sales Manager", "us"),
    ("Business Developer", "ca"),
    ("Commercial", "fr"),
    ("Account Manager", "gb"),
    ("Sales Representative", "de"),
    ("Business Developer", "ma"),

    # ================= ADMINISTRATION / SUPPORT =================
    ("Administrative Assistant", "us"),
    ("Office Manager", "ca"),
    ("Assistant Administratif", "fr"),
    ("Administrative Officer", "gb"),
    ("Gestionnaire Administratif", "ma"),

    # ================= INGENIERIE / INDUSTRIE =================
    ("Mechanical Engineer", "us"),
    ("Industrial Engineer", "ca"),
    ("Ingénieur industriel", "fr"),
    ("Maintenance Technician", "de"),
    ("Electrical Engineer", "au"),
    ("Ingénieur", "ma"),

    # ================= SANTE =================
    ("Registered Nurse", "us"),
    ("Healthcare Assistant", "gb"),
    ("Pharmacist", "ca"),
    ("Médecin", "fr"),
    ("Infirmier", "ma"),

]

# Catégories Rekrute (vérifiées sur le site) : IT + autres secteurs.
CATEGORIES_REKRUTE = {
    "Informatique & Data": [
        "offres-emploi-metiers-de-l-it.html",
        "offres-emploi-informatique-24.html",
        "offres-emploi-informatique-electronique-fonction-13.html",
        "offres-emploi-internet-multimedia-25.html",
    ],
    "Finance & Comptabilité": [
        "offres-emploi-banque-finance-10.html",
        "offres-emploi-gestion-comptabilite-finance-fonction-12.html",
    ],
    "Marketing & Communication": [
        "offres-emploi-marketing-ebusiness-fonction-16.html",
    ],
    "Ressources Humaines": [
        "offres-emploi-rh-personnel-formation-fonction-21.html",
    ],
    "Commerce & Ventes": [
        "offres-emploi-commercial-vente-export-fonction-27.html",
    ],
    "Administration & Support": [
        "offres-emploi-offshoring-nearshoring-48.html",
    ],
    "Ingénierie & Industrie": [
        "offres-emploi-production-qualite-securite-fonction-20.html",
        "offres-emploi-btp-genie-civil-11.html",
    ],
}

# Dictionnaire de compétences enrichi (informatique + finance + design + RH...).
COMPETENCES = [
    # Data / IT
    "Python", "Java", "JavaScript", "TypeScript", "PHP", "C++", "C#", "Scala",
    "R", "Go", "HTML", "CSS", "SQL", "MySQL", "PostgreSQL", "MongoDB",
    "Oracle", "PL/SQL", "NoSQL", "Redis", "Power BI", "Excel", "Tableau",
    "Looker", "Spark", "PySpark", "Hadoop", "Kafka", "Airflow", "dbt",
    "Databricks", "Microsoft Fabric", "Docker", "Kubernetes", "CI/CD",
    "AWS", "Azure", "Google Cloud", "Git", "Linux", "Windows Server",
    "React", "Angular", "Vue.js", "Node.js", "Spring", "Symfony", "Django",
    "Flask", ".NET", "TensorFlow", "PyTorch", "Scikit-learn",
    "Machine Learning", "Deep Learning", "Data Analysis", "Data Engineering",
    "ETL", "API REST", "Cybersécurité", "SAP",
    # Finance / Comptabilité
    "SAP FI", "Oracle Financials", "IFRS", "Audit", "Contrôle de gestion",
    "Fiscalité", "Trésorerie", "Budget", "Comptabilité générale",
    "Comptabilité analytique", "Paie", "Sage", "Cegid",
    # Design / Marketing
    "Figma", "Adobe XD", "Photoshop", "Illustrator", "InDesign", "Premiere Pro",
    "After Effects", "SEO", "SEA", "Google Analytics", "Google Ads",
    "Meta Ads", "HubSpot", "Salesforce", "WordPress", "Shopify",
    # RH / Commerce / Industrie
    "Recrutement", "ATS", "SIRH", "Paie", "Négoce", "CRM", "Supply Chain",
    "Lean", "Six Sigma", "ISO 9001", "AutoCAD", "SolidWorks", "PLC",
]

VILLES_MAROC = [
    "Casablanca", "Rabat", "Marrakech", "Tanger", "Fès", "Meknès",
    "Kénitra", "Agadir", "Oujda", "Tétouan", "Salé", "Mohammédia",
    "El Jadida", "Béni Mellal", "Nador", "Safi", "Témara", "Laâyoune",
]

PAYS_MAP = {
    "morocco": "Maroc", "maroc": "Maroc", "ma": "Maroc", "mar": "Maroc",
    "france": "France", "fr": "France",
    "tunisia": "Tunisie", "tunisie": "Tunisie", "tn": "Tunisie",
    "belgium": "Belgique", "belgique": "Belgique", "be": "Belgique",
    "united states": "États-Unis", "usa": "États-Unis", "us": "États-Unis",
    "united kingdom": "Royaume-Uni", "uk": "Royaume-Uni", "gb": "Royaume-Uni",
    "uae": "Émirats arabes unis", "dubai": "Émirats arabes unis",
    "spain": "Espagne", "espagne": "Espagne", "es": "Espagne",
    "germany": "Allemagne", "allemagne": "Allemagne", "de": "Allemagne",
    "canada": "Canada", "ca": "Canada",
    "australia": "Australie",
    "au": "Australie",
    "india": "Inde",
    "in": "Inde",
    "south africa": "Afrique du Sud",
    "za": "Afrique du Sud",
    "senegal": "Sénégal",
    "sn": "Sénégal",
}

VILLE_MAP = {
    "casablanca-settat": "Casablanca", "rabat, rabat-salé-kénitra, maroc": "Rabat",
    "rabat sale kenitra": "Rabat", "rabat-salé-kénitra": "Rabat",
    "fes": "Fès", "fez": "Fès", "meknes": "Meknès", "kenitra": "Kénitra",
    "tangier": "Tanger", "tanger-tetouan-al hoceima": "Tanger",
    "marrakesh": "Marrakech", "marrakech-safi": "Marrakech",
    "agadir": "Agadir", "rabat": "Rabat", "casablanca": "Casablanca",
    "paris": "Paris", "lyon": "Lyon", "tunis": "Tunis",
}

SECTEUR_MAP = {
    "informatique / electronique": "Informatique",
    "informatique/electronique": "Informatique",
    "info": "Informatique", "it": "Informatique",
    "finance / comptabilite": "Finance",
    "finance/comptabilite": "Finance",
    "banque / finance": "Finance",
    "indifferent": "Non précisé", "indifférent": "Non précisé",
    "autres services": "Autres",
}

SCHEMA_FINAL = [
    "id_offre", "titre", "entreprise", "ville", "pays",
    "source_collecte", "site_origine", "mot_cle_source",
    "date_publication", "date_originale", "date_statut",
    "lien", "description", "secteur", "fonction", "experience",
    "niveau_experience", "type_contrat", "domaine", "confiance_clf",
    "methode_clf", "competences_detectees", "nombre_competences",
    "longueur_description", "completude", "a_verifier", "date_collecte",
]
