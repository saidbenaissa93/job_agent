from config import FRANCE_TRAVAIL_CLIENT_ID, FRANCE_TRAVAIL_CLIENT_SECRET, PROFILE
from storage.db import delete_old_offers, init_db, save_offers


def collect(source, titles):
    if source == "france_travail":
        if not (FRANCE_TRAVAIL_CLIENT_ID and FRANCE_TRAVAIL_CLIENT_SECRET):
            raise ValueError("Identifiants manquants")
        from collectors.france_travail import fetch_offers

        for title in titles:
            yield fetch_offers(title)
    elif source == "hellowork":
        from collectors.hellowork import fetch_offers_batch

        yield from fetch_offers_batch(titles, max_hours=24).values()
    elif source == "wttj":
        from collectors.wttj import fetch_offers_batch

        yield from fetch_offers_batch(titles, headless=True).values()
    else:
        raise ValueError(source)


def run(sources=("france_travail", "hellowork", "wttj"), titles=None):
    init_db()
    completed = 0
    for source in sources:
        found = added = 0
        try:
            for batch in collect(source, titles or PROFILE["job_titles"]):
                found += len(batch)
                added += save_offers(batch)
        except Exception as exc:
            print(
                f"{source} interrompu ({type(exc).__name__}). Vérifier accès et dépendances."
            )
            continue
        if found:
            delete_old_offers(source)
        completed += 1
        print(f"{source} : {found} résultats, {added} nouveaux.")
    if not completed:
        raise RuntimeError("Aucune collecte achevée. Vérifier .env et les sources.")


if __name__ == "__main__":
    run()
