# Job Agent · Classement explicable d’offres d’emploi

**Quelles offres lire en premier pour un premier poste dans la data ?** Nous avons développé Job Agent en binôme pour comparer des annonces à un profil et comprendre pourquoi certaines remontent dans le classement.

[Saïd Benaissa](https://github.com/saidbenaissa93) et [Mehdi Aït-Mesbah](https://github.com/mehdiaitmesbah)

[Classement en Python](matching/scorer.py) · [Protocole d’évaluation](demo.py) · [Tests](tests/test_job.py) · [Collecteurs](collectors/)

![Aperçu du classement sur douze annonces fictives dans Streamlit](docs/apercu.png)

## Essayer en local

Avec Python 3.12, depuis la racine du dépôt sur macOS ou Linux, lancer les commandes suivantes.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Sous Windows, créer le même environnement avec `py -3.12 -m venv .venv`, installer les dépendances avec `.venv\Scripts\python.exe -m pip install -r requirements.txt`, puis ouvrir `start_app.bat`.

La démo fonctionne hors ligne après installation. Choisir **Data Scientist**, **Data Engineer** ou **Data Analyst** et ouvrir *Pourquoi ce score ?*. Comparer la première offre avant et après un changement de profil. Filtrer par ville, entreprise ou compétence, enregistrer un favori et exporter la sélection au format CSV. Les statuts de démonstration disparaissent en fin de session. La sélection locale utilise SQLite.

## Du texte au classement

1. Les [collecteurs](collectors/) convertissent les annonces vers un format commun. Les [règles métier](processing/filters.py) examinent le contrat, l’intitulé, les secteurs exclus et l’expérience minimale détectée en français ou en anglais.
2. [SQLite](storage/db.py) actualise les offres par identifiant, conserve leur statut et retire les offres non suivies absentes depuis plus de 48 h après une collecte non vide de la même source.
3. [Scikit-learn](matching/scorer.py) pondère les mots et les paires de mots avec TF-IDF. Le corpus inclut le profil et les annonces, dont le titre est répété pour renforcer son poids. La similarité cosinus mesure la proximité lexicale.
4. Streamlit recalcule le classement avant les filtres d’affichage. Les contributions sont visibles pour chaque offre. Aucune candidature n’est envoyée.

| Composante | Points |
|---|---:|
| Proximité TF-IDF | 40 maximum |
| Part des compétences du référentiel présentes dans le profil et retrouvées dans l’offre | 30 maximum |
| Intitulé cible présent dans le titre | 20 |
| Mention junior dans le titre ou signal débutant ailleurs | 10 ou 5 |
| Expérience minimale détectée | −5 par an, jusqu’à −20 |

En mode sémantique, 20 des 40 points de texte sont attribués à la similarité cosinus positive des embeddings multilingues MiniLM. Le résultat est borné entre 0 et 100. Les poids sont définis à la main. Le score dépend du corpus et ne prédit aucune probabilité de recrutement.

## Le score combiné améliore-t-il les premiers résultats ?

```bash
python demo.py
python -m unittest discover -s tests -v
```

Le jeu de démonstration contient 12 annonces fictives et trois profils, avec une liste de pertinence binaire par profil dans [demo.py](demo.py). La précision à 3 mesure la proportion d’offres pertinentes parmi les trois premières. Le nDCG à 5 donne davantage de poids aux premières positions et normalise la mesure par rapport au classement idéal.

| Profil | Précision à 3 TF-IDF | Précision à 3 combinée | nDCG à 5 TF-IDF | nDCG à 5 combiné |
|---|---:|---:|---:|---:|
| Data Scientist | 1,000 | 1,000 | 0,983 | 1,000 |
| Data Engineer | 1,000 | 1,000 | 1,000 | 1,000 |
| Data Analyst | 1,000 | 0,667 | 1,000 | 0,967 |

Le score combiné change peu le classement pour la science des données et fait sortir une offre pertinente du top 3 pour le profil analyste. Ces exemples servent à repérer les régressions. Pour estimer le gain réel, il faudrait annoter des offres indépendantes, régler les poids sur un premier ensemble et évaluer sur une période ultérieure. MiniLM reste à comparer sur ces mêmes données.

## Utiliser ses propres offres

Copier `.env.example` vers `.env` et renseigner localement les deux identifiants France Travail. Le texte du profil peut rester générique ou provenir d’un fichier texte UTF-8 indiqué dans `JOB_CV`, par exemple `private/cv.txt`. Conserver les fichiers privés en dehors des commits.

```bash
python refresh.py --titles "Data Scientist" "Data Analyst"
python -m streamlit run app.py
```

Choisir **Base locale**. Pour réutiliser une sauvegarde de l’ancienne base, en copier une version dans `private/jobs.db` avant le premier lancement. En local, le statut est partagé entre les profils de cette base. Les liens peuvent expirer et les annonces conservées ne sont pas nécessairement encore ouvertes.

### Modules facultatifs

```bash
python -m pip install -r requirements-extra.txt
python -m playwright install chromium
python refresh.py --sources hellowork wttj --titles "Data Scientist"
```

- **Collecte web** — Utiliser les sources autorisées. Les sélecteurs HTML, contrats et dates peuvent manquer. Les règles peuvent écarter des annonces pertinentes. Des doublons entre plateformes restent possibles. Une recherche ciblée ne renouvelle que les offres qu’elle retrouve.
- **MiniLM** — Cocher l’option dans l’interface ou ajouter `--semantic` à la collecte. Les poids sont téléchargés au premier usage. Les longs textes peuvent être tronqués.
- **Ollama** — Avec le service local sur le port 11434 et le modèle `qwen2.5:7b` disponible, poser une question dans l’onglet Assistant local. Le modèle reçoit la question et propose des filtres. Python applique ces filtres aux lignes affichées. Une mauvaise interprétation reste possible. Les outils sont en lecture seule.
- **Maintenance** — `python clean_db.py` liste les annonces à réexaminer. L’option `--apply` les marque comme écartées.

## Automatisation et confidentialité

Le [workflow GitHub Actions](.github/workflows/scrape.yml) exécute les tests et la comparaison sur les pull requests et les mises à jour de main. La collecte France Travail est facultative. Pour l’activer, configurer les secrets FT_CLIENT_ID et FT_CLIENT_SECRET et la variable ENABLE_FT à true. Elle peut être lancée manuellement ou à 7 h, 12 h, 17 h et 21 h UTC. Seul un bilan est conservé dans les journaux. La base temporaire ne se synchronise pas avec le poste local. Pour alimenter sa propre base, lancer refresh.py localement.

L’application est prévue pour une seule personne sur sa machine. Éviter de déployer publiquement une instance reliée à un profil ou à une base privés.
