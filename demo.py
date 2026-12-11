"""Données fictives déterministes, indépendantes de la base privée."""

from config import PROFILES
from matching.scorer import rank

EXAMPLES = [
    (
        "Data Scientist junior",
        "Orbite Santé",
        "Paris",
        "Python, SQL, machine learning, statistiques et scikit-learn. Études de parcours de soins.",
    ),
    (
        "Data Engineer junior",
        "Flux Nord",
        "Lille",
        "Pipelines ETL, Spark, SQL, dbt et Databricks. Industrialisation Python.",
    ),
    (
        "Data Analyst junior",
        "Mosaïque",
        "Lyon",
        "Suivi des KPI avec SQL, Excel et Power BI. Python pour les rapports.",
    ),
    (
        "Data Scientist",
        "Climat Lab",
        "Lyon",
        "Python, R et statistiques. Prévision de consommation. 1 an d’expérience.",
    ),
    (
        "Data Engineer",
        "Quai 7",
        "Paris",
        "Python, dbt, SQL et ETL sur des données de livraison. 2 ans d’expérience.",
    ),
    (
        "Data Analyst",
        "Nova Vélo",
        "Paris",
        "KPI, Tableau, Excel et SQL. Analyse des trajets. Débutant accepté.",
    ),
    (
        "Ingénieur IA junior",
        "Signal",
        "Nantes",
        "Python, scikit-learn et machine learning pour la classification de documents.",
    ),
    (
        "Développeur ETL",
        "Canopée",
        "Nantes",
        "Orchestration ETL, SQL, Spark et Python. Premier emploi.",
    ),
    (
        "Consultant BI",
        "Lumière",
        "Lille",
        "KPI et reporting avec Power BI, Tableau et SQL. 1 an d’expérience.",
    ),
    (
        "Statisticien junior",
        "Atlas",
        "Lille",
        "Modèles de survie, statistiques, R et Python pour la recherche.",
    ),
    (
        "Chargé de recrutement",
        "Cobalt",
        "Paris",
        "Recrutement de profils spécialisés en Python, SQL et machine learning.",
    ),
    (
        "Chef de produit",
        "Archipel",
        "Lyon",
        "Pilotage du lancement de produits et des études de marché.",
    ),
]
TARGETS = {"science": {1, 4, 7, 10}, "engineering": {2, 5, 8}, "analytics": {3, 6, 9}}


def examples():
    return [
        dict(
            id=str(i),
            title=t,
            company=c,
            location=l,
            description=d,
            url="",
            source="Simulation",
            posted_date="",
            feedback=None,
        )
        for i, (t, c, l, d) in enumerate(EXAMPLES, 1)
    ]


def benchmark():
    import math

    for key in PROFILES:
        ordered = rank(examples(), key)
        for name, rows in [
            ("TF-IDF", sorted(ordered, key=lambda r: (-r["lexical"], r["id"]))),
            ("Combiné", ordered),
        ]:
            hits = [int(r["id"]) in TARGETS[key] for r in rows[:5]]
            gain = lambda flags: sum(x / math.log2(i + 2) for i, x in enumerate(flags))
            print(
                key,
                name,
                "P@3",
                round(sum(hits[:3]) / 3, 3),
                "nDCG@5",
                round(gain(hits) / gain([1] * len(TARGETS[key])), 3),
            )


if __name__ == "__main__":
    benchmark()
