"""Le modèle propose des filtres, l'application affiche les lignes originales."""

from processing.filters import _normalize

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_offers",
            "description": "Filtrer les résultats déjà classés",
            "parameters": {
                "type": "object",
                "properties": {
                    "location": {"type": "string"},
                    "keyword": {"type": "string"},
                    "min_score": {"type": "number", "minimum": 0, "maximum": 1},
                    "limit": {"type": "integer", "minimum": 1, "maximum": 20},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_stats",
            "description": "Compter les résultats affichés",
            "parameters": {"type": "object", "properties": {}},
        },
    },
]


def search_offers(rows, location="", keyword="", min_score=0, limit=20):
    if not isinstance(location, str) or not isinstance(keyword, str):
        raise ValueError("Filtre invalide")
    if not 0 <= float(min_score) <= 1:
        raise ValueError("Score invalide")
    return [
        r
        for r in rows
        if r["score"] >= float(min_score)
        and _normalize(location) in _normalize(r["location"] or "")
        and _normalize(keyword)
        in _normalize(f"{r['title']} {r['company']} {r['description']}")
    ][: max(1, min(int(limit), 10000))]


def interpret(rows, question):
    from ollama import Client

    reply = Client(host="http://127.0.0.1:11434", timeout=30).chat(
        model="qwen2.5:7b",
        tools=TOOLS,
        messages=[
            {
                "role": "system",
                "content": "Choisis un outil. Pour les meilleures offres utilise search_offers sans mot-clé. Score entre 0 et 1.",
            },
            {"role": "user", "content": question[:500]},
        ],
    )
    calls = reply.message.tool_calls
    if not calls:
        raise ValueError("Aucun filtre proposé")
    fn = calls[0].function
    if fn.name == "get_stats":
        return f"{len(rows)} offres dans la sélection.", []
    if fn.name != "search_offers":
        raise ValueError("Outil inconnu")
    args = dict(fn.arguments)
    args["limit"] = min(20, max(1, int(args.get("limit", 5))))
    return str(args), search_offers(rows, **args)
