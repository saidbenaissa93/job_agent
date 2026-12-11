import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")

PROFILE = {
    "job_titles": [
        "Data Engineer",
        "Ingénieur Data",
        "Data Analyst",
        "Analyste Data",
        "Data Scientist",
        "Développeur BI",
        "Ingénieur BI",
        "Consultant Data",
        "ETL Developer",
        "Développeur ETL",
        "AI Engineer",
        "Ingénieur IA",
    ],
    "excluded_keywords": [
        "stage",
        "stagiaire",
        "apprenti",
        "apprentie",
        "apprentissage",
        "alternance",
        "alternant",
        "thèse",
        "doctorat",
        "doctorant",
        "doctorante",
    ],
    "contract_types": ["CDI", "CDD"],
    "excluded_sectors": [
        "banque",
        "assurance",
        "bancaire",
        "assurances",
        "services financiers",
    ],
}

PROFILES = {
    "science": (
        "Data Scientist",
        ["Python", "SQL", "R", "machine learning", "scikit-learn", "statistiques"],
    ),
    "engineering": (
        "Data Engineer",
        ["SQL", "Python", "ETL", "Spark", "dbt", "Databricks"],
    ),
    "analytics": (
        "Data Analyst",
        ["SQL", "Power BI", "Excel", "Python", "KPI", "Tableau"],
    ),
}
DEFAULT = os.getenv("JOB_PROFILE", "science")
if DEFAULT not in PROFILES:
    raise ValueError("JOB_PROFILE attendu : science, engineering ou analytics")
FRANCE_TRAVAIL_CLIENT_ID = os.getenv("FT_CLIENT_ID")
FRANCE_TRAVAIL_CLIENT_SECRET = os.getenv("FT_CLIENT_SECRET")


def profile_text(key, personal=False):
    role, skills = PROFILES[key]
    if personal and os.getenv("JOB_CV"):
        return (ROOT / os.environ["JOB_CV"]).read_text(encoding="utf-8").strip()
    return f"{role} junior. " + ", ".join(skills)
