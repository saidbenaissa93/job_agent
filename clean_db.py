"""Détecter les offres à réexaminer, sans suppression automatique."""

from processing.filters import passes_hard_filters
from storage.db import get_all_offers, init_db, set_status


def review(apply=False):
    init_db()
    for row in get_all_offers():
        if row["feedback"] not in (None, "À lire"):
            continue
        # Contrat et secteur ne sont pas enregistrés dans l'ancien schéma.
        raw = {
            "typeContrat": "CDI",
            "intitule": row["title"],
            "description": row["description"] or "",
            "entreprise": {"nom": row["company"] or ""},
        }
        if not passes_hard_filters(raw):
            print(row["id"], row["title"])
            if apply:
                set_status(row["id"], "Écartée")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--apply", action="store_true", help="Classer les résultats comme écartés"
    )
    review(parser.parse_args().apply)
