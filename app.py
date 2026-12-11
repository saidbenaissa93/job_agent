import csv
import io

import streamlit as st

from agent.tools import interpret, search_offers
from config import DEFAULT, PROFILES, profile_text
from demo import examples
from matching.scorer import rank
from storage.db import get_all_offers, init_db, set_status

st.set_page_config(page_title="Job Agent · Sélection", layout="wide")
st.markdown(
    """<style>
.block-container {max-width:1140px;padding-top:3.4rem}
[data-testid=stMetricValue]{color:#00685b;font-weight:700}
[data-testid=stSidebar] {background:#eff5f4}
h1,h2,h3 {letter-spacing:-.035em}
</style>""",
    unsafe_allow_html=True,
)
states = ["À lire", "Favori", "Candidature envoyée", "Écartée"]
with st.sidebar:
    st.title("Job Agent")
    local = (
        st.radio("Données", ["Démo fictive", "Base locale"], horizontal=True)
        == "Base locale"
    )
    key = st.selectbox(
        "Profil",
        list(PROFILES),
        index=list(PROFILES).index(DEFAULT),
        format_func=lambda k: PROFILES[k][0],
    )
    semantic = st.checkbox(
        "Ajouter MiniLM", help="Option locale. Téléchargement initial des poids requis."
    )
    try:
        default_text = profile_text(key, local)
    except OSError:
        st.error("Fichier du profil introuvable. Vérifie JOB_CV.")
        st.stop()
    cv = st.text_area(
        "Texte de comparaison", default_text, key=f"cv-{key}-{local}", height=115
    )
    if not cv.strip():
        st.warning("Saisis un profil.")
        st.stop()
if local:
    init_db()
    raw = get_all_offers()
else:
    raw = examples()
    for row in raw:
        row["feedback"] = st.session_state.get("demo-" + row["id"])
st.caption(
    "VEILLE EMPLOI   /   "
    + ("BASE LOCALE" if local else "DÉMONSTRATION · OFFRES FICTIVES")
)
st.title("Ma sélection d’offres")
if not raw:
    st.info("Base vide. Configure .env et lance python refresh.py ou passe en démo.")
    st.stop()
try:
    ranked = rank(raw, key, cv, semantic)
except Exception as exc:
    st.error(
        f"Classement impossible ({type(exc).__name__}). Vérifie le profil et les dépendances. MiniLM est facultatif."
    )
    st.stop()
with st.sidebar:
    st.divider()
    keyword = st.text_input("Recherche", placeholder="Python, entreprise…")
    city = st.selectbox(
        "Ville", ["Toutes"] + sorted({r["location"] for r in raw if r["location"]})
    )
    status = st.selectbox("Suivi", ["Tous"] + states)
    minimum = st.slider("Score minimum", 0, 100, 0)
    st.caption("Les statuts de démo durent le temps de la session.")
rows = search_offers(
    ranked, "" if city == "Toutes" else city, keyword, minimum / 100, 10000
)
rows = [
    r
    for r in rows
    if (city == "Toutes" or city == r["location"])
    and (status == "Tous" or status == (r["feedback"] or states[0]))
]
if not rows:
    st.info("Aucun résultat. Essaie un score plus bas ou enlève un filtre.")
    st.stop()
a, b, c, d = st.columns(4)
a.metric("Offres retenues", f"{len(rows)} / {len(raw)}")
b.metric("Meilleur score", f"{rows[0]['score'] * 100:.1f} / 100")
c.metric("Favoris", sum(r["feedback"] == states[1] for r in rows))
d.metric("Candidatures", sum(r["feedback"] == states[2] for r in rows))
st.caption(
    "Le score mesure la proximité avec le profil. Il ne prédit pas les chances d’embauche."
)
tab, stats, chat = st.tabs(["Classement", "Compétences", "Assistant local"])
with tab:
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=";")
    writer.writerow(
        ["Poste", "Entreprise", "Ville", "Source", "Score /100", "Suivi", "Lien"]
    )
    for r in rows:
        values = [
            r["title"],
            r["company"],
            r["location"],
            r["source"],
            round(r["score"] * 100, 2),
            r["feedback"] or states[0],
            r["url"],
        ]
        writer.writerow(
            [
                "'" + str(v) if str(v).lstrip().startswith(("=", "-", "+", "@")) else v
                for v in values
            ]
        )
    left, right = st.columns([3, 1])
    page = left.number_input("Page · 8 offres par page", 1, (len(rows) + 7) // 8, 1)
    right.write("")
    right.download_button(
        "Exporter en CSV",
        buf.getvalue().encode("utf-8-sig"),
        "selection.csv",
        "text/csv",
    )
    for r in rows[(page - 1) * 8 : page * 8]:
        with st.container(border=True):
            a, b = st.columns([3, 1])
            with a:
                st.subheader(r["title"][:100].replace("[", "［").replace("<", "＜"))
                st.text(f"{r['company']}  ·  {r['location']}  ·  {r['source']}")
                st.caption("Compétences repérées")
                st.text(" · ".join(r["skills"]) or "Aucune du référentiel")
            with b:
                st.metric("Score", f"{100 * r['score']:.1f}")
                old = r["feedback"] if r["feedback"] in states else states[0]
                new = st.selectbox(
                    "Suivi",
                    states,
                    index=states.index(old),
                    key=f"{local}-{r['id']}",
                    label_visibility="collapsed",
                )
                if new != old:
                    if local:
                        set_status(r["id"], new)
                    else:
                        st.session_state["demo-" + r["id"]] = new
                    st.rerun()
            with st.expander("Pourquoi ce score ?"):
                st.text(r["description"] or "Description indisponible")
                st.json(r["parts"])
                st.text(
                    "Non repérées dans l’extrait : "
                    + (", ".join(r["missing"]) or "aucune")
                )
                if local:
                    st.text(f"Dernière collecte UTC : {r['scraped_at']}")
                    if (r["url"] or "").startswith("https://"):
                        st.link_button("Consulter sur le site source", r["url"])
with stats:
    st.subheader("Présence dans les offres filtrées")
    for skill in rows[0]["skills"] + rows[0]["missing"]:
        count = sum(skill in r["skills"] for r in rows)
        st.progress(count / len(rows), text=f"{skill} · {count} sur {len(rows)}")
    st.caption(
        "Seules les compétences du référentiel présentes dans ton profil sont comptées."
    )
with chat:
    st.write(
        "Ollama facultatif · La question seule est transmise au serveur local. Les résultats proviennent du classement."
    )
    question = st.text_input(
        "Question", placeholder="Les trois meilleures offres à Paris"
    )
    if st.button("Interroger") and question:
        try:
            label, results = interpret(rows, question)
            st.text(label)
            for item in results:
                st.text(
                    f"{item['title']} · {item['company']} · {item['location']} · {item['score'] * 100:.1f}/100"
                )
            if not results and label.startswith("{"):
                st.info("Aucune offre correspondante.")
        except Exception:
            st.warning(
                "Vérifie Ollama et qwen2.5:7b, ou reformule ta question. Les filtres manuels restent disponibles."
            )
