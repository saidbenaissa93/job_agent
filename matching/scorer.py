"""Rang relatif au corpus. Aucun score ne représente une probabilité."""

import re

from sklearn.feature_extraction.text import TfidfVectorizer

from config import DEFAULT, PROFILES, profile_text
from processing.filters import (
    _extract_min_experience_years,
    _normalize,
    is_junior_friendly,
    is_junior_in_title,
)


def mentions(text, term):
    return bool(
        re.search(
            r"(?<!\w)" + re.escape(_normalize(term)) + r"(?!\w)", _normalize(text)
        )
    )


def rank(rows, key=DEFAULT, cv=None, semantic=False):
    if not rows:
        return []
    rows = sorted(rows, key=lambda row: row["id"])
    role, terms = PROFILES[key]
    cv = cv if cv is not None else profile_text(key)
    if not cv.strip():
        raise ValueError("Profil vide")
    skills = [s for s in terms if mentions(cv, s)]
    texts = [f"{r['title']}. {r['title']}. {r['description'] or ''}" for r in rows]
    matrix = TfidfVectorizer(
        strip_accents="unicode", ngram_range=(1, 2), token_pattern=r"(?u)\b\w+\b"
    ).fit_transform([cv, *texts])
    lexical = (matrix[1:] @ matrix[0].T).toarray().ravel()
    if semantic:
        from matching.embeddings import get_model

        vectors = get_model().encode(
            [cv, *texts], normalize_embeddings=True, batch_size=32
        )
        cosines = vectors[1:] @ vectors[0]
    ranked = []
    for i, row in enumerate(rows):
        title, desc = row["title"], row["description"] or ""
        found = [t for t in skills if mentions(texts[i], t)]
        years = _extract_min_experience_years(texts[i])
        junior = (
            10
            if is_junior_in_title(title)
            else 5
            if is_junior_friendly(title, desc)
            else 0
        )
        parts = {
            "TF-IDF": float(lexical[i]) * (20 if semantic else 40),
            "Compétences": 30 * len(found) / max(1, len(skills)),
            "Intitulé": 20 if mentions(title, role) else 0,
            "Junior": junior,
            "Expérience": -min(20, 5 * (years or 0)),
        }
        if semantic:
            parts["MiniLM"] = max(0, float(cosines[i])) * 20
        score = round(max(0, min(100, sum(parts.values()))) / 100, 6)
        ranked.append(
            dict(
                row,
                score=score,
                lexical=float(lexical[i]),
                skills=found,
                missing=[s for s in skills if s not in found],
                parts={k: round(v, 2) for k, v in parts.items()},
                years=years,
            )
        )
    return sorted(ranked, key=lambda r: (-r["score"], r["id"]))


def score_all_offers(semantic=False):
    from storage.db import get_all_offers, get_connection, init_db

    init_db()
    rows = rank(get_all_offers(), DEFAULT, profile_text(DEFAULT, True), semantic)
    with get_connection() as conn:
        conn.executemany(
            "UPDATE offers SET score=? WHERE id=?",
            [(r["score"], r["id"]) for r in rows],
        )
    print(f"{len(rows)} offres classées.")


if __name__ == "__main__":
    score_all_offers()
