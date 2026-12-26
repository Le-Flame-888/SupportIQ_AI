# SupportIQ AI — Customer Support RAG Assistant

Assistant de support pour **Orange Money, inwi money et MT Cash**, en français, en darija (alphabet arabe) et en arabizi. Le backend FastAPI récupère les extraits pertinents dans Neon PostgreSQL avec `pgvector`, puis génère une réponse avec Gemini. Le frontend React, Vite et Tailwind permet de choisir un opérateur, poser une question et consulter les sources.

## Architecture & choix techniques

- **Backend** — FastAPI, avec `GET /health` et `POST /api/v1/ask`.
- **Recherche vectorielle** — Neon PostgreSQL, extension `pgvector` et index HNSW en distance cosinus. Les embeddings utilisent `gemini-embedding-001` sur 768 dimensions.
- **Génération** — `gemini-3.5-flash-lite` avec la configuration locale ci-dessous. L'évaluation utilise le modèle configuré sans repli. L'API de démonstration conserve le repli de modèles.
- **Frontend** — React, Vite et Tailwind. Le sélecteur couvre Orange Money, inwi money, MT Cash et tous les opérateurs. Le panneau de citations affiche le titre, l'opérateur, la section et les métadonnées de source disponibles.
- **Pièces jointes et voix** — Les clients peuvent joindre jusqu'à cinq PDF, images, fichiers TXT/Markdown/CSV ou documents DOCX, y compris par sélection de dossier ou glisser-déposer. Les fichiers sont isolés dans une session temporaire; les questions vocales sont transcrites avant envoi et les réponses peuvent être lues à voix haute.
- **Abstention** — Le frontend affiche un badge **Abstained** ou **Grounded** selon le champ `abstained` renvoyé par `/api/v1/ask`, et reconnaît aussi les formulations d'insuffisance prévues en secours lorsqu'aucune citation n'est présente.

## Screenshots

![SupportIQ introduction](docs/supportIQ_intro.png)
![SupportIQ application](docs/supportIQ_app.png)
![SupportIQ thinking](docs/supportIQ_thinking.png)
![SupportIQ answer](docs/supportIQ_answer.png)

## Référence d'évaluation

La référence verrouillée au commit `75043e8` est de **61/62 réponses fiables (98,39 %)** avec `gemini-3.5-flash-lite` et le prompt `e1918427…`. Le jeu de questions et les règles de score de cette référence sont conservés. Ce résultat porte sur le jeu d'évaluation utilisé pendant la mise au point. [Résultat de référence](eval/results/eval_20261217_121152_202737.json) · [Jeu de questions](eval/test_questions.csv)

### Structure du dépôt

~~~text
SupportIQ_AI/
├── .env.example
├── data/
│   ├── sources.csv               # Liste et métadonnées des sources
│   ├── curated/                  # Résumés paraphrasés et versionnés de sources officielles
│   └── raw/                      # Textes sources locaux, ignorés par Git
├── eval/
│   ├── test_questions.csv        # 62 questions
│   └── results/                  # Résultats JSON et tableau de bord généré
├── backend/
│   ├── app/                      # API, ingestion, recherche et génération
│   ├── scripts/                  # Initialisation, tests rapides et évaluation
│   └── requirements.txt
└── frontend/                     # Application React et configuration Vite
~~~

## Utilisation locale

Prérequis : Python 3.11 ou compatible, Node.js 22.12+ avec npm, une base Neon et une clé API Gemini.

### 1. Démarrer le backend

Ce projet utilise **FastAPI + Uvicorn** (il n'y a donc pas de fichier `manage.py` ; le point d'entrée ASGI est `app.main:app` dans `backend/app/main.py`).

Depuis la racine du dépôt, créez un environnement virtuel avec un interpréteur Python installé. Sous PowerShell, les commandes suivantes utilisent directement son exécutable :

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
~~~

Sous Linux ou macOS, utilisez `.venv/bin/python` à la place de `.\.venv\Scripts\python.exe`. Sous Windows, si `python` ouvre le Microsoft Store, utilisez `py -3.11 -m venv .venv` si Python 3.11 est installé, ou le chemin de votre interpréteur Python 64 bits.

Créez un fichier `.env` à la racine à partir de `.env.example` et renseignez vos propres identifiants. Le fichier `.env` est ignoré par Git.

~~~dotenv
DATABASE_URL=postgresql://...
GEMINI_API_KEY=...
EMBEDDING_MODEL=gemini-embedding-001
EMBEDDING_DIM=768
LLM_MODEL=gemini-3.5-flash-lite
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
~~~

Avec une base déjà initialisée et alimentée, lancez l'API depuis la racine :

~~~powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
~~~

Consultez `http://127.0.0.1:8000/health` pour vérifier la connexion à Neon et `http://127.0.0.1:8000/docs` pour explorer l'API.

### 2. Démarrer le frontend

Dans un deuxième terminal, depuis la racine du dépôt :

~~~bash
cd frontend
npm install
npm run dev
~~~

Ouvrez `http://localhost:5173`. En développement, Vite transmet les requêtes `/api` à `http://127.0.0.1:8000`. Si FastAPI est arrêté, le proxy renvoie **HTTP 503** et l'interface invite à démarrer le backend puis à réessayer. Depuis `frontend/`, `npm run build` génère la version de production dans `dist/`.

### Initialiser une nouvelle base et tester le RAG

Depuis `backend/`, avec l'environnement virtuel activé :

~~~bash
python scripts/init_db.py
python scripts/check_db.py
~~~

Les entrées actuelles de `data/sources.csv` pointent vers des résumés paraphrasés dans `data/curated/`; versionnez ces fichiers pour qu'un clone propre puisse prévalider et ingérer le corpus. Réservez `data/raw/` aux captures locales ignorées par Git. Pour ajouter une source, placez son résumé vérifié dans `data/curated/` ou son texte nettoyé local dans `data/raw/`, puis renseignez son chemin et ses métadonnées dans le registre. Vérifiez le registre et le découpage sans appeler les API :

~~~bash
python -m app.ingest --validate-only
~~~

Lancez ensuite l'ingestion, puis un test rapide :

~~~bash
python -m app.ingest
python scripts/test_rag.py
~~~

L'ingestion appelle l'API d'embeddings Gemini. Pour un contrôle ciblé de l'évaluation depuis `backend/`, utilisez `python -m scripts.evaluate --limit 5`. Pour évaluer le jeu complémentaire sans modifier la référence verrouillée, utilisez `python -m scripts.evaluate --questions ..\eval\additional_test_questions.csv --top-k 3`. Les résultats JSON et le tableau de bord `eval/results/metrics_comparison.html` sont générés à la fin du run. Les extraits complets restent dans des fichiers locaux `*.evidence.local.json` ignorés par Git.
