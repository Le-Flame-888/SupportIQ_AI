# SupportIQ AI — Customer Support RAG Assistant

Application de support client basée sur **RAG (Retrieval-Augmented Generation)** avec recherche vectorielle **PostgreSQL + `pgvector`** (hébergée sur **Neon**), génération via l'API **Gemini** (avec fallback de modèles), citations des sources, gestion de l'abstention hors périmètre et une suite d'évaluation multilingue (**français**, **darija en alphabet arabe** et **arabizi**) sur une FAQ publique marocaine (*Assistance Orange Money*).

---

## Architecture & choix techniques

- **Backend API :** FastAPI (`/health`, `/api/v1/ask`)
- **Base de données & vecteurs :** PostgreSQL serverless (Neon) avec extension `pgvector` (index `HNSW` en distance cosinus)
- **Embeddings :** `gemini-embedding-001` (`768` dimensions, `RETRIEVAL_DOCUMENT` à l'ingestion et `RETRIEVAL_QUERY` à la requête)
- **Génération (LLM) :** `gemini-3.8-flash` (avec repli automatique vers des modèles de secours en cas d'indisponibilité temporaire `503`)
- **Évaluation :** Jeu de 50 questions (`eval/test_questions.csv`) et journaux de résultats horodatés (`eval/results/`)

### Structure du dépôt

```text
SupportIQ_AI/
├── README.md
├── .gitignore
├── .env.example
├── data/
│   ├── sources.csv               # Titre, URL, date de copie (versionné)
│   └── raw/                      # Textes bruts copiés (ignoré par Git)
├── eval/
│   ├── test_questions.csv        # 50 questions (FR, Darija, Arabizi, hors périmètre)
│   └── results/                  # Rapports d'évaluation JSON par exécution
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── config.py             # Chargement de la configuration (.env)
│   │   ├── db.py                 # Connexion psycopg + pgvector, initialisation du schéma
│   │   ├── ingest.py             # Découpage par titres '##', embeddings et insertion Neon
│   │   ├── retrieve.py           # Recherche top-k par similarité cosinus dans pgvector
│   │   ├── answer.py             # Construction du contexte, prompt ancré, citations et abstention
│   │   └── main.py               # Application FastAPI (/health et /api/v1/ask)
│   ├── scripts/
│   │   ├── check_db.py           # Vérification PostgreSQL et extension vector
│   │   ├── init_db.py            # Création des tables et index
│   │   ├── test_rag.py           # Test rapide de bout en bout (FR, Darija, Arabizi, hors périmètre)
│   │   └── evaluate.py           # Exécution de l'évaluation et sauvegarde dans eval/results/
│   └── requirements.txt
└── frontend/                     # Interface web (prévue lors d'une phase ultérieure)
```

---

## Prérequis et installation

1. **Cloner le dépôt et créer un environnement virtuel Python** (depuis la racine du projet) :

   ```bash
   python -m venv .venv
   # Windows (Git Bash / PowerShell)
   source .venv/Scripts/activate
   # Linux / macOS
   source .venv/bin/activate
   ```

2. **Installer les dépendances backend :**

   ```bash
   pip install -r backend/requirements.txt
   ```

3. **Configurer les variables d'environnement :**

   Copiez `.env.example` vers `.env` à la racine du projet et renseignez vos identifiants (ne jamais commiter `.env`) :

   ```env
   DATABASE_URL=postgresql://...
   GEMINI_API_KEY=...
   EMBEDDING_MODEL=gemini-embedding-001
   EMBEDDING_DIM=768
   LLM_MODEL=gemini-3.8-flash
   ```

---

## Utilisation

Les commandes ci-dessous s'exécutent depuis le dossier `backend/` avec l'environnement virtuel activé.

### 1. Vérifier la connexion et initialiser la base Neon + `pgvector`

```bash
python scripts/check_db.py
python scripts/init_db.py
```

### 2. Ingérer la FAQ dans `pgvector`

Placez le texte nettoyé de la source dans `data/raw/orange_money_faq.md` et documentez la source dans `data/sources.csv`, puis lancez l'ingestion :

```bash
python -m app.ingest
```

### 3. Tester le pipeline RAG

```bash
python scripts/test_rag.py
```

### 4. Lancer l'évaluation sur `eval/test_questions.csv`

```bash
python scripts/evaluate.py
```

Les résultats détaillés sont enregistrés dans `eval/results/eval_<timestamp>.json` avec les métriques (`hit@1`, `hit@3`, taux d'abstention sur les questions hors périmètre), les similarités et les réponses générées.

### 5. Démarrer l'API FastAPI

```bash
uvicorn app.main:app --reload
```

- **Santé & `pgvector` :** `GET http://127.0.0.1:8000/health`
- **Question RAG avec citations :** `POST http://127.0.0.1:8000/api/v1/ask`
- **Documentation interactive :** `http://127.0.0.1:8000/docs`

Exemple de requête `POST /api/v1/ask` :

```json
{
  "question": "ila bghit ntl3 l plafond l 4000 DH f Orange Money, achmn wraq khassni n3ti?",
  "top_k": 3
}
```

---

## Bonnes pratiques & limites actuelles

- **Données publiques uniquement :** Les contenus ingérés proviennent de pages d'aide publiques et ne contiennent aucune donnée personnelle ou confidentielle.
- **Ancrage et abstention :** Le système est instruit de répondre uniquement à partir des extraits récupérés, de citer la source et de refuser d'inventer des règles lorsque l'information est absente de la FAQ.
- **Évolutions prévues :** Répartition détaillée des scores par langue/registre (`fr`, `darija`, `arabizi`), ajout de sources FAQ supplémentaires, authentification/journaux d'audit et interface frontend dédiée.