# SupportIQ AI — Customer Support RAG Assistant

Assistant de support pour **Orange Money, inwi money et MT Cash**, en français, en darija (alphabet arabe) et en arabizi. Le backend FastAPI récupère les extraits pertinents dans Neon PostgreSQL avec `pgvector`, puis génère une réponse avec Gemini. Dans l’interface React, Vite et Tailwind, posez directement votre question puis ouvrez **Sources (N)** pour consulter les extraits cités.

## Mode Auto (Tous)

La pastille **Auto (Tous)** indique le mode actif. Elle ne se clique pas. Les boutons de sélection manuelle Orange Money, Inwi Money et MT Cash ont été retirés. Le client envoie `"operator": "auto"` à `POST /api/v1/ask`. Le badge `Détecté : <Opérateur>` indique le résultat de la détection.

| Question | Recherche dans les sources officielles |
| --- | --- |
| « Comment payer mon forfait Flexi ? » | L’alias Flexi désigne Inwi. Le filtre s’applique avant le classement vectoriel, sans repli sur Orange. |
| « Orange Money et Inwi Money proposent-ils ce service ? » | Chaque opérateur cité est classé séparément. Une comparaison exige des citations pour chacun. |
| « Comment payer une facture ? » | Sans opérateur identifié, la recherche couvre les sources vérifiées du registre. |
| « Quels sont les frais de MT Cash ? » | MT Cash (IAM) est promu (`v1`). Les frais de retrait publiés s’appliquent ; pour un transfert, le barème chiffré n’étant pas détaillé dans l’extrait, l’assistant renvoie au catalogue officiel sans inventer de tarif. |

**Compatibilité HTTP 422.** L’ancienne instance de FastAPI rejetait `auto`. Le schéma corrigé accepte `auto` et `all` pour le routage automatique. Si une requête échoue avec un statut 422 sur le champ `operator`, vérifiez le modèle `AskRequest` dans `/docs` puis redémarrez Uvicorn avec la version corrigée.

## Architecture et fonctionnalités

- **Backend** — FastAPI, avec `GET /health` et `POST /api/v1/ask`.
- **Recherche vectorielle** — Neon PostgreSQL, extension `pgvector` et index HNSW en distance cosinus. Les embeddings utilisent `gemini-embedding-001` sur 768 dimensions.
- **Génération** — `gemini-3.5-flash-lite` avec la configuration locale ci-dessous. L'évaluation utilise le modèle configuré sans repli. L'API de démonstration conserve le repli de modèles.
- **Traçabilité** — Le badge **Sourcé** permet de consulter l’opérateur, le titre, la section et les métadonnées disponibles. Sans citation valide, l’interface affiche **Hors documentation**.
- **Pièces jointes** — Sélection de fichiers ou de dossiers et glisser-déposer. Jusqu’à cinq fichiers par session, 5 Mio par fichier, en PDF, image, TXT, Markdown, CSV ou DOCX. Les extraits et le texte reconnu par OCR restent dans une session temporaire de 30 minutes, séparée des tables officielles `documents` et `chunks`.
- **Voix** — Le microphone transcrit la question avant l’envoi (STT). **Écouter** lance la synthèse vocale de la réponse (TTS).

## Screenshots

| Accueil en mode Auto (Tous) | Détection Inwi et source officielle |
| --- | --- |
| ![Accueil avec les suggestions et la pastille Auto (Tous)](docs/screenshots/auto-mode-home.png) | ![Réponse sur le forfait Flexi avec la FAQ Inwi v2 ouverte](docs/screenshots/inwi-detected-response.png) |

Les [captures historiques](docs/screenshots/) regroupent aussi l’[introduction](docs/screenshots/supportIQ_intro.png), l’[accueil](docs/screenshots/supportIQ_app.png), la [recherche en cours](docs/screenshots/supportIQ_thinking.png) et la [réponse](docs/screenshots/supportIQ_answer.png). Les captures numérotées illustrent le [rapport d’évaluation](docs/EVALUATION_REPORT.md).

## Référence d'évaluation

La référence verrouillée au commit `75043e8` pour **Orange Money** est de **61/62 réponses fiables (98,39 %)** avec `gemini-3.5-flash-lite` et le prompt `e1918427…` ([Résultat de référence](eval/results/eval_20261217_121152_202737.json) · [Jeu de questions](eval/test_questions.csv)).

Les jeux complémentaires multi-opérateur ont également été évalués sur les sources actives dans Neon ([rapport détaillé](docs/EVALUATION_REPORT.md)) :
- **Inwi Money v2** ([test_questions_inwi.csv](eval/test_questions_inwi.csv)) : **9/9 réponses fiables (100 %)**, `hit@3 = 6/6`, abstention `3/3`.
- **MT Cash / IAM v1** ([test_questions_iam.csv](eval/test_questions_iam.csv)) : **8/9 réponses fiables (88,89 %)**, `hit@3 = 7/7`, abstention `2/2`, ancrage numérique `7/7`.

## Structure du dépôt

~~~text
SupportIQ_AI/
├── .env.example
├── data/
│   ├── sources.csv               # Liste et métadonnées des sources
│   ├── curated/                  # Résumés paraphrasés et versionnés de sources officielles
│   └── raw/                      # Textes sources locaux, ignorés par Git
├── docs/
│   ├── screenshots/              # Interface actuelle et captures historiques
│   ├── INWI_SOURCE.md            # Vérification de la FAQ v2
│   └── EVALUATION_REPORT.md      # Rapport de référence
├── eval/
│   ├── test_questions.csv        # 62 questions
│   ├── test_questions_inwi.csv   # Jeu complémentaire Inwi
│   ├── test_questions_iam.csv    # Jeu complémentaire IAM
│   └── results/                  # Résultats JSON et tableau de bord généré
├── backend/
│   ├── app/                      # API, ingestion, recherche et génération
│   ├── scripts/                  # Initialisation, tests rapides et évaluation
│   ├── tests/                    # Tests unitaires
│   └── requirements.txt
└── frontend/                     # Application React et configuration Vite
~~~

## Utilisation locale

Prérequis : Python 3.11 ou compatible, Node.js 22.12+ avec npm, une base Neon et une clé API Gemini.

### 1. Démarrer le backend

Le point d’entrée ASGI est `app.main:app`. Pour une base vide, suivez la section « Initialiser une nouvelle base » après la configuration de `.env` et avant le lancement d’Uvicorn.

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

Le [registre](data/sources.csv) associe chaque opérateur à ses [documents](data/curated/). Validez le découpage hors ligne avant d’écrire dans Neon.

~~~bash
python -m app.ingest --operator orange --validate-only
python -m app.ingest --operator inwi --validate-only
~~~

**Inwi v2.** La [fiche Inwi](data/curated/inwi_money_faq.md) issue de la [FAQ officielle](https://inwi.ma/fr/faq) produit **5 extraits (chunks)** sur les paiements, les recharges et les forfaits. L’ancienne URL de la FAQ est exclue. La [note de vérification](docs/INWI_SOURCE.md) détaille les limites de couverture.

**IAM (MT Cash) v1.** Les 4 [fiches MT Cash](data/sources.csv) ont été vérifiées sur les pages actives de `mtcash.ma` (`v1`, `7` extraits). Le garde-fou `draft-v1` / `[A VERIFIER - SOURCE OFFICIELLE]` reste actif pour bloquer toute nouvelle source non vérifiée lors de l’ingestion.

Sur une base neuve, les commandes suivantes appellent Gemini et écrivent dans Neon :

~~~bash
python -m app.ingest --operator orange
python -m app.ingest --operator inwi
python -m app.ingest --operator iam
python scripts/test_rag.py
~~~

### Tests et évaluation

Depuis `backend/`, lancez les `59` tests unitaires avec `python -m unittest discover -s tests`. Pour évaluer chaque opérateur :

~~~bash
python -m scripts.evaluate --operator orange --top-k 3
python -m scripts.evaluate --operator inwi --top-k 3
python -m scripts.evaluate --operator iam --top-k 3
~~~

Pour le jeu complémentaire, utilisez `python -m scripts.evaluate --questions ../eval/additional_test_questions.csv --top-k 3`. Les nouvelles exécutions produisent leurs propres résultats dans `eval/results/<opérateur>/`. Conservez la référence verrouillée.
