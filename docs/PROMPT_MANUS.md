# Mission — Produire le rapport universitaire de SupportIQ AI

Agis comme ingénieur en intelligence artificielle, spécialiste de la recherche d’information et rédacteur scientifique francophone. À partir des fichiers fournis, rédige, illustre, mets en page et livre un rapport de projet complet destiné à un professeur et à un jury universitaire en informatique. Produis les documents finaux dès cette mission, au-delà du plan de rédaction.

**Titre de couverture**

**SupportIQ AI — Conception, développement et évaluation d’un assistant conversationnel multilingue fondé sur la génération augmentée par récupération (RAG)**

*Application au support client d’Orange Money Maroc*

## 1. Livrables et méthode de travail

Livre les fichiers suivants en téléchargement direct.

- `Rapport_SupportIQ_AI.docx`, entièrement modifiable, avec styles, légendes, renvois, sommaire et listes automatiques.
- `Rapport_SupportIQ_AI.pdf`, prêt à imprimer, avec texte sélectionnable, signets, liens internes et pagination identique à celle du Word final.
- `Figures_SupportIQ_AI.zip`, contenant les diagrammes et graphiques en SVG ou PNG haute résolution et, si possible, leurs sources modifiables.

Vise 45 à 55 pages de corps de rapport, de l’introduction à la conclusion, hors pages préliminaires, bibliographie et annexes. Privilégie la précision et la lisibilité. Évite tout remplissage pour atteindre un nombre de pages.

Commence par lire `README.md`, `docs/EVALUATION_REPORT.md`, les deux résultats JSON désignés plus loin, les scripts, les tests, les sources documentaires et le code des interfaces. Travaille en lecture seule sur le projet. Crée les livrables dans un espace séparé. Ne modifie ni le code, ni les données, ni les résultats, ni l’historique Git. Ne relance aucune évaluation payante. N’ajoute pas Docker. N’ouvre et ne reproduis aucun secret, fichier `.env`, identifiant de connexion ou jeton. Pour les exemples de configuration, utilise des valeurs fictives clairement signalées.

Appuie chaque affirmation technique sur les fichiers fournis. En cas d’écart, identifie la version concernée et privilégie le JSON de la campagne pour ses métriques, le code pour le fonctionnement et le rapport d’audit pour les vérifications locales. Signale toute information impossible à vérifier. Ne fabrique ni capture, ni métrique, ni référence, ni partenariat, ni fonctionnalité. Distingue systématiquement l’existant, les mesures historiques, les correctifs locaux et les perspectives. Le projet est une étude académique indépendante, sans affiliation officielle revendiquée avec Orange Maroc.

Rédige en français académique naturel. Emploie « nous » pour décrire les travaux réalisés. Explique les termes techniques à leur première occurrence. Privilégie des phrases précises et des exemples tirés du projet. Ne mentionne pas Manus, ChatGPT ou Codex comme auteurs. Réserve les autres langues aux résumés, aux exemples authentiques et aux termes techniques utiles.

## 2. Ordre obligatoire du document

Chaque élément préliminaire et chaque chapitre commence sur une nouvelle page. Respecte cet ordre.

1. Page de garde sans numéro visible.
2. Dédicace facultative, uniquement si un texte personnel est fourni.
3. Remerciements sobres, sans personnes ni contributions inventées.
4. Résumé français et mots-clés.
5. Abstract en anglais et Keywords.
6. Résumé en arabe et mots-clés en arabe, avec composition de droite à gauche.
7. **Sommaire automatique, cliquable et paginé.**
8. **Liste des figures automatique, cliquable et paginée.**
9. **Liste des tableaux automatique, cliquable et paginée.**
10. **Liste des abréviations et sigles**, classée alphabétiquement et paginée.
11. Introduction générale.
12. Six chapitres selon le plan ci-dessous.
13. Conclusion générale.
14. Bibliographie et webographie.
15. Annexes identifiées A, B, C, etc.

Sur la couverture, prévoir [Nom de l’université], [Établissement], [Département], [Filière], [Module], [Logo de l’établissement], « Rapport de projet », le titre, le sous-titre, « Réalisé par [Nom et prénom] », « Encadré par [Nom du professeur] » et « Année universitaire [À compléter] ». Complète uniquement les éléments communiqués. Conserve les autres comme champs modifiables. Utilise une illustration discrète autour des documents et de la recherche vectorielle.

Chaque résumé présente brièvement la problématique, la méthode, les données, le résultat de 61/62 et une limite de la validation. Assure la cohérence des trois versions.

## 3. Sommaire, listes et pagination Word

Ces exigences font partie des critères de livraison.

### Pagination

- Crée trois sections Word distinctes par des sauts de section « Page suivante ». Dissocie leurs en-têtes et pieds de page aux changements de numérotation.
- Couverture sans en-tête, pied de page ni numéro visible. Première page préliminaire après la couverture numérotée **i**. Poursuis en chiffres romains minuscules **ii, iii, iv…** jusqu’à la fin de la liste des abréviations et sigles.
- Recommence à **1** en chiffres arabes à l’introduction générale. Continue sans remise à zéro jusqu’à la dernière page des annexes, bibliographie comprise. Une ouverture de chapitre conserve la séquence.
- Insère le champ Word natif `PAGE` en bas à droite. En pied de page à gauche, inscris « Rapport de projet — Intelligence artificielle ». En haut, place « SupportIQ AI » à gauche et le titre court de la section ou du chapitre courant à droite, avec un léger filet de séparation. Utilise `STYLEREF` si possible.

### Sommaire

Génère un seul sommaire détaillé à partir des styles Word natifs Titre 1, Titre 2 et Titre 3, liés à une numérotation multiniveau de type 1, 1.1 et 1.1.1. Utilise un champ `TOC` avec hyperliens, retraits hiérarchiques, points de suite automatiques et numéros de page alignés à droite. Ajoute les rubriques préliminaires pertinentes, les trois listes, l’introduction, les six chapitres, la conclusion, la bibliographie et les annexes. Utilise un style de titre non numéroté inclus au sommaire pour les rubriques hors chapitres. Évite une entrée du sommaire vers lui-même.

### Liste des figures et liste des tableaux

Crée deux listes séparées au moyen des légendes natives Word et de champs `TOC` filtrés respectivement sur « Figure » et « Tableau ». Chaque entrée doit reprendre le numéro, le titre exact et la page réelle avec lien interne, points de suite et numéro aligné à droite. Ne saisis aucun numéro manuellement.

Numérote automatiquement chaque série par chapitre avec les champs `SEQ` et le numéro du chapitre. Par exemple, « Figure 3.1 — Architecture générale de SupportIQ AI » sous l’image et « Tableau 5.2 — Résultats expérimentaux » au-dessus du tableau. Les figures comprennent les schémas, graphiques, diagrammes et captures. Place la source dans un paragraphe distinct pour éviter qu’elle apparaisse dans la liste. Introduis chaque figure et tableau dans le texte par un renvoi automatique et explique ce qu’il permet de comprendre. Garde la légende solidaire de son objet.

### Liste des abréviations et sigles

Crée une rubrique dédiée avec un tableau à trois colonnes « Sigle », « Signification originale », « Explication en français ». Fais figurer sa page dans le sommaire et conserve la pagination romaine sur chaque page de la liste. Répète l’en-tête si elle s’étend sur plusieurs pages. Vérifie chaque développement et classe les entrées par ordre alphabétique.

Recense tous les sigles réellement employés, notamment AI, ANN, API, BDD, CGU, CORS, CSS, CSV, DH, FAQ, HNSW, HTML, HTTP, HTTPS, IA, IR, JSON, JSONL, LLM, MAD, ML, NLP, RAG, REST, RTL, SDK, SQL, TALN, UI, UML, URL et UX selon leur présence. Développe également chaque sigle à sa première apparition dans le texte. Distingue DH, abréviation usuelle du dirham, et MAD, code monétaire.

## 4. Problématique et plan de rédaction

**Problématique centrale**

« Comment concevoir un assistant multilingue qui fournisse des réponses vérifiables à partir d’une documentation métier, limite les informations non étayées et tienne compte des usages linguistiques marocains ? »

Présente les objectifs, la démarche et les contributions dès l’introduction générale. Chaque chapitre s’ouvre sur une courte introduction et se termine par une synthèse qui prépare le suivant. Numérote les sections et sous-sections. Les indications de longueur sont souples.

### Chapitre 1 — Contexte général et analyse des besoins (5 à 6 pages)

Présente le support documentaire dans les services financiers mobiles, le cas Orange Money Maroc, les difficultés d’accès à une information évolutive, les motivations et les objectifs. Identifie les acteurs à partir des usages vérifiés. Distingue les besoins fonctionnels des exigences de qualité. Présente des tableaux avec identifiant, besoin, justification et critère de vérification. Traite l’accès multilingue, la recherche, la citation, l’abstention, la confidentialité et la traçabilité. Décris les limites du périmètre documentaire et distingue la consultation d’informations de l’exécution d’opérations financières.

### Chapitre 2 — État de l’art et fondements théoriques (8 à 10 pages)

Explique l’IA générative, le TALN, les Transformers, l’attention, les LLM, les hallucinations, les embeddings, la recherche sémantique et les bases vectorielles. Présente les plus proches voisins approximatifs, HNSW, le RAG, l’ancrage documentaire, la génération structurée et l’abstention. Relie chaque notion à une décision du projet. Compare théoriquement chatbot à règles, LLM seul, fine-tuning et RAG selon la mise à jour des connaissances, les données d’entraînement, la traçabilité, la maintenance, les risques d’erreur et l’adaptation métier. N’attribue aucun score aux architectures non testées.

Compose les équations dans l’éditeur d’équations Word. Explique les variables, le sens du classement et la différence entre proximité vectorielle et exactitude factuelle.

- Similarité cosinus : cos(q,d) = (q · d) / (‖q‖ × ‖d‖).
- Distance cosinus : 1 − cos(q,d).
- Sélection des k passages les plus proches : Dₖ = TopKᵢ sim(q,dᵢ).
- Génération conditionnée par la requête et les passages : P(y | q, Dₖ).

Consacre une section au français, à la darija marocaine en caractères arabes et à l’arabizi en caractères latins. Analyse la translittération par chiffres, les variantes orthographiques, l’alternance des langues et la recherche multilingue. Choisis des exemples authentiques et donne leur sens en français. Le fichier `data/darija_qa_draft.jsonl` contient 20 exemples provisoires, dont 15 avec réponse et 5 avec abstention. Ce jeu est distinct des 62 questions. Ne lui attribue aucun entraînement ou fine-tuning de Gemini.

### Chapitre 3 — Analyse et conception du système (7 à 9 pages)

Présente les vues fonctionnelle, logique et technique, les cas d’utilisation, les séquences, les activités, le modèle relationnel, le dictionnaire des données et les mécanismes de traçabilité. Vérifie les colonnes, types, clés, contraintes et index dans `backend/app/db.py` et `backend/scripts/init_db.py`. Représente la relation entre `documents` et `chunks`. Distingue les colonnes SQL des métadonnées JSON et des champs de réponse API. N’ajoute aucune table hypothétique.

Décris trois chaînes de traitement et indique à chaque étape les données d’entrée, de sortie et les erreurs possibles.

1. **Ingestion.** Préparation des documents Markdown, validation de `data/sources.csv`, découpage par titres ou articles pour préserver les unités de sens, conservation des métadonnées, calcul des embeddings, stockage PostgreSQL et indexation HNSW. Évite de présenter ce découpage structurel comme une segmentation apprise.
2. **Question.** Saisie, requête REST, validation, vectorisation, classement par distance cosinus, récupération de trois passages par défaut, construction du contexte et du prompt, génération Gemini, validation JSON, détection de l’abstention, filtrage des identifiants, restitution des sources.
3. **Évaluation.** Chargement des questions, exécution du RAG, comparaison avec les rubriques attendues, contrôle des citations, nombres, faits et abstentions, calcul des indicateurs, conservation des preuves et résultats JSON, comparaison des campagnes.

### Chapitre 4 — Réalisation et implémentation (9 à 11 pages)

Justifie les technologies réellement présentes et les compromis d’un pipeline personnalisé en Python, Gemini et PostgreSQL. Évite de réduire ce chapitre à un catalogue d’outils.

- **Interface.** React 19, Vite 7, JavaScript/JSX, composants TypeScript/TSX, Tailwind CSS 4, Framer Motion, GSAP et React Markdown. Explique l’adaptation aux écrans, le choix de langue, le sens RTL, le panneau des sources, les badges « Sourcé » et « Hors documentation ». Distingue l’affichage progressif côté client du streaming réseau.
- **Serveur.** Python, FastAPI, Uvicorn, Pydantic, Psycopg 3, SDK Google GenAI, python-dotenv, HTTPX, CORS, validation des entrées et des sorties, gestion des erreurs et des quotas.
- **Recherche.** Neon PostgreSQL, pgvector, HNSW, distance cosinus, `gemini-embedding-001`, 768 dimensions et Top-K de 3 par défaut.
- **Génération.** `gemini-3.5-flash-lite`, température 0,1, instructions système, contexte, sortie JSON, identifiants des passages, gestion des modèles de secours et du repli en texte libre. Vérifie les différences entre le mode interactif et l’évaluation, notamment `allow_fallback=False` dans le script.

Présente le rôle de `backend/app/{config,db,ingest,retrieve,answer,main,reliability}.py`, des scripts `init_db.py`, `check_db.py`, `evaluate.py`, `plot_results.py`, des tests `backend/tests/test_rag_pipeline.py` et des fichiers `frontend/src/main.jsx`, `index.css` et `components/`. Insère de courts extraits exacts, commentés et associés à leur chemin. N’attribue pas au projet des dépendances absentes telles que LangChain, LlamaIndex, Pinecone, FAISS ou Docker.

Présente dans un tableau les sept fichiers de `data/curated/` préfixés par `orange_money_` et terminés par `.md` : `withdrawal`, `tarifs`, `faq`, `domestic_transfers`, `deposit`, `cgu`, `bill_payments`. Vérifie pour chacun le sujet, la source et la stratégie de découpage. Explique le rôle de `source_key`, `source_title`, `source_url`, `doc_type`, `doc_version`, `captured_at`, `chunk_id`, `chunk_index`, `heading`, `article_label`, `embedding_model` et `embedding_dim`. Analyse le risque d’obsolescence ou de contradiction entre tarifs, plafonds et versions.

Décris les services locaux documentés : interface `http://localhost:5173`, API `http://127.0.0.1:8000`, Swagger `/docs`, santé `/health` et `POST /api/v1/ask`. Vérifie les contraintes de requête dans `main.py`. Illustre l’appel avec cet exemple.

```json
{
  "question": "Comment augmenter le plafond de mon compte Orange Money à 100 000 DH et quels documents sont demandés ?",
  "top_k": 3
}
```

Explique les champs `question`, `answer`, `abstained`, `model_used`, `citations` et les champs de chaque citation, dont `chunk_id`, `heading`, `source_title`, `source_url`, `similarity`, `doc_type`, `doc_version` et `captured_at`. Utilise une réponse authentique ou présente uniquement le schéma si la réponse brute manque.

### Chapitre 5 — Tests, évaluation et discussion (10 à 12 pages)

Fais de ce chapitre le cœur scientifique du rapport. Analyse `eval/test_questions.csv`, `backend/scripts/evaluate.py` et `backend/app/reliability.py`. Explique les objectifs, les annotations, le protocole, la conservation des extraits, les empreintes des prompts, les critères automatiques et les limites. Donne les formules de chaque métrique et ses dénominateurs. Sépare bien les deux exécutions complètes sauvegardées sur 62 questions, dont 53 couvertes et 9 hors documentation.

**A — Référence du 17 décembre 2026.** Commit de référence documenté `75043e8`, révision du README communiquée `35e6458`, fichier `eval/results/eval_20261217_121152_202737.json`, empreinte `e1918427…`.

**B — Comparaison du 19 décembre 2026.** Fichier `eval/results/eval_20261219_161341_418863.json`, empreinte `669a8ab9…`. Même modèle principal et même valeur de K. Ne confonds pas cette exécution avec les campagnes de neuf questions du même jour.

| Indicateur | A — 17 décembre | B — 19 décembre |
|---|---:|---:|
| Fiabilité globale | 61/62 (98,39 %) | 61/62 (98,39 %) |
| Hit@1 | 52/53 (98,11 %) | 52/53 (98,11 %) |
| Hit@3 | 53/53 (100 %) | 53/53 (100 %) |
| Abstention hors documentation | 9/9 (100 %) | 9/9 (100 %) |
| Abstention incorrecte | 1/53 (1,89 %) | 0/53 (0 %) |
| Présence de citations | 52/52 (100 %) | 53/53 (100 %) |
| Ancrage numérique | 52/52 (100 %) | 53/53 (100 %) |
| Couverture moyenne des faits | 98,06 % sur 47 réponses | 97,48 % sur 48 réponses |

Explique que Hit@K mesure la présence de la rubrique attendue dans les K premiers résultats. Pour une question couverte, le score de fiabilité exige une réponse, un Hit@3 réussi, une citation présente, un contrôle numérique réussi et, lorsque la mesure existe, une couverture des faits d’au moins 80 %. Pour une question hors périmètre, le critère est l’abstention. Représente ces règles en pseudo-code et en arbre de décision. Explique pourquoi les populations servant à calculer les taux de citation, d’ancrage et de couverture varient.

Analyse en détail les deux échecs. En A, Q57 entraîne une abstention incorrecte face aux plafonds contradictoires d’une ancienne version et d’une documentation plus récente. En B, Q39 concerne la vérification d’identité après oubli du code secret d’un compte plafonné à 100 000 DH. La réponse couvre 66,67 % des faits, sous le seuil de 80 %. Compare les faits attendus aux réponses sauvegardées. Explique pourquoi Hit@3 à 100 % et 61/62 dans les deux cas peuvent masquer des erreurs différentes. Évite d’attribuer une causalité au seul changement de prompt.

Produis le tableau comparatif, un graphique horizontal des indicateurs, une comparaison des deux campagnes, une répartition 53/9 et une représentation 61/1. Combine les vues complémentaires pour éviter les doublons. Mentionne les dénominateurs, le sens favorable des taux et les fichiers sources. Analyse par langue et catégorie si les données sont vérifiables. Pour une éventuelle chronologie, sépare les évaluations complètes comparables, les sous-ensembles, les reprises et les recalculs de scores.

Discute la taille réduite du jeu, son usage pendant la mise au point, la variabilité des LLM, les limites du rapprochement lexical et le besoin d’un jeu indépendant. Une citation présente ne garantit pas que chaque affirmation est justifiée. Le contrôle numérique accepte les nombres normalisés des extraits, de la question ou des faits attendus. Un montant peut ainsi être rattaché à la mauvaise opération. Un taux automatique de 0 % d’hallucinations détectées ne prouve pas leur absence. Propose une validation humaine et sémantique sur des exemples inédits dans les trois formes linguistiques.

Présente séparément les tests unitaires, les contrôles simulés et les observations en conditions réelles. L’état documenté confirme le fonctionnement local de React et FastAPI, la connexion à Neon, la disponibilité de pgvector et un appel Gemini avec trois citations pour la question du plafond de 100 000 DH. Une demande de météo à Casablanca a déclenché une abstention. Ne transforme pas ces essais en campagne quantitative.

### Chapitre 6 — Audit, sécurité et perspectives (5 à 6 pages)

Présente trois corrections vérifiées localement, sans commit et hors de `origin/main` dans l’état communiqué. Pour chaque correction, explique le risque, la modification, le contrôle effectué et sa limite.

1. `backend/app/answer.py` — après filtrage des identifiants, une réponse sans citation valide devient une abstention, y compris en mode texte libre. Illustre le test `if not abstained and not cited_chunks` et l’emploi de `_ABSTENTION_ANSWER`.
2. `backend/app/main.py` — journalisation de l’exception côté serveur et message générique « Internal server error » au client. Statuts 503 pour la santé de la base et 502 pour le traitement RAG.
3. `backend/app/db.py` — initialisation du schéma et de l’extension vector par connexion directe avant l’enregistrement des types sur les connexions ordinaires.

Rapporte les vérifications documentées : **14 tests unitaires sur 14 réussis**, syntaxe de 15 fichiers Python et imports des modules concernés validés. Les contrôles ciblés ont couvert les citations absentes, invalides ou mixtes, le repli en texte libre, le masquage des erreurs, la journalisation et l’ordre d’initialisation simulé. Distingue la connexion vérifiée sur base existante du test sur base vierge qui reste à confirmer. Les deux campagnes historiques précèdent les corrections. Aucune nouvelle campagne complète de 62 questions n’a été exécutée après elles. Ne leur attribue aucun gain chiffré.

Traite les variables d’environnement, la confidentialité des requêtes, les services externes et les limites avant mise en production. Construis une matrice de priorisation qualitative selon valeur, difficulté et urgence. Réserve aux **perspectives** la recherche hybride, le reranking, la calibration du seuil de similarité, la validation sémantique des citations et des affirmations, la normalisation darija/arabizi, un corpus de 300 à 500 questions, un jeu indépendant et une revue humaine. Inclure aussi mémoire conversationnelle, streaming serveur, cache sémantique, authentification, limitation des requêtes, pool de connexions, supervision, journalisation structurée, suivi des coûts, administration, retours utilisateurs, escalade humaine et intégration continue.

### Conclusion générale et annexes

Réponds à la problématique en distinguant ce que les observations démontrent et ce qui reste incertain. Résume les contributions, les limites et trois priorités justifiées. En annexe, fournis l’arborescence commentée, de courts extraits du code, les exemples API, des questions authentiques, une configuration anonymisée, les résultats complémentaires, le tableau des tests et un guide local fidèle au dépôt.

## 5. Illustrations et captures authentiques

Prépare les douze vues suivantes, vectorielles si possible, lisibles à l’impression et fidèles au code.

1. Architecture globale de SupportIQ AI.
2. Architecture logique par couches.
3. Diagramme UML des cas d’utilisation.
4. Diagramme de séquence du traitement d’une question.
5. Diagramme de séquence de l’ingestion.
6. Diagramme d’activité du pipeline RAG.
7. Modèle relationnel de la base.
8. Processus d’évaluation et conservation des preuves.
9. Arbre de décision de la fiabilité.
10. Recherche vectorielle et sélection Top-K, avec mention « schéma de principe » si les coordonnées sont illustratives.
11. Gestion des citations et des abstentions.
12. Déploiement local avec services externes Neon et Gemini.

Respecte les conventions UML pertinentes. Distingue les composants locaux des services externes. Évite les captures d’éditeur de code pour représenter un diagramme.

Intègre ces quatre fichiers après contrôle visuel. Donne à chacun un titre, une source, un renvoi et une interprétation.

| Chemin | Utilisation |
|---|---|
| `docs/screenshots/01-francais.png` | Réponse sur le plafond de 100 000 DH et sources ouvertes |
| `docs/screenshots/02-darija.png` | Question en darija écrite en caractères arabes sur le code secret |
| `docs/screenshots/03-abstention.png` | Météo à Casablanca et badge « Hors documentation » |
| `docs/screenshots/04-metriques.png` | Synthèse produite pour le rapport à partir des deux JSON, distincte de l’interface de discussion |

Complète au besoin avec `docs/screenshots/supportIQ_intro.png`, `docs/screenshots/supportIQ_app.png`, `docs/screenshots/supportIQ_thinking.png` et `docs/screenshots/supportIQ_answer.png`. Conserve les proportions et la lisibilité. Si un fichier manque ou si un extrait est tronqué, indique la limite et fournis la liste des captures à refaire. Ne reconstitue pas une interface fictive.

## 6. Sources et bibliographie

Recherche et vérifie de 12 à 18 références pertinentes si les sources disponibles le permettent. Utilise le style IEEE, avec appels numérotés dans le texte et numérotation cohérente dans les références. Distingue publications scientifiques, documentation officielle et preuves internes. Ajoute DOI vérifiés, URL directes et dates réelles de consultation pour les ressources web. Ne cite que les références effectivement consultées. Signale les sources non accessibles.

Vérifie en priorité les articles de Vaswani et al. sur les Transformers, Lewis et al. sur le RAG, Karpukhin et al. sur la recherche dense, Reimers et Gurevych sur Sentence-BERT, Malkov et Yashunin sur HNSW, ainsi que des publications sur les hallucinations, l’évaluation RAG et la darija marocaine. Consulte les documentations officielles de FastAPI, PostgreSQL, pgvector, Neon, Google Gemini, React et les sources Orange Money Maroc référencées dans le corpus. Distingue les versions documentaires utilisées par l’application des pages publiques éventuellement actualisées.

## 7. Charte graphique

Adopte une mise en page A4 portrait, marges d’environ 2,5 cm, corps de 11 à 12 points, interligne de 1,3 à 1,5, hiérarchie sobre et paragraphes justifiés lorsque l’espacement reste naturel. Utilise une police de texte lisible, une police monospace pour le code et une police arabe adaptée. Vérifie les textes mixtes RTL/LTR, les chiffres et les unités. Palette : bleu nuit #102A43, orange d’accent #FF7900, anthracite #263238, gris clair #F3F5F7 et blanc #FFFFFF.

Pour les tableaux, utilise un en-tête bleu nuit à texte blanc, des lignes alternées discrètes, des bordures fines et des nombres alignés. Répète les en-têtes des tableaux longs. Pour les graphiques, affiche les valeurs, les unités et les sources. Préserve les proportions et évite les effets 3D et les axes qui exagèrent les écarts. Maintiens les titres avec le paragraphe suivant. Évite les pages artificiellement vides, les extraits illisibles et les images déformées.

## 8. Contrôle avant remise

Après la mise en page, actualise tous les champs Word, légendes, renvois, sommaire et listes. Repagine puis actualise à nouveau jusqu’à stabilisation. Exporte le PDF depuis le Word final. Ouvre le PDF et contrôle visuellement le résultat. Vérifie les points suivants avant de livrer.

- Couverture sans numéro, pages préliminaires en romain, introduction en page 1 et numérotation continue jusqu’aux annexes.
- Sommaire à trois niveaux et listes distinctes des figures et tableaux. Compare chaque entrée à la page réelle de son titre ou de sa légende. Contrôle la liste alphabétique des sigles et son numéro dans le sommaire.
- Titres, légendes, sources, hyperliens, signets et renvois fonctionnels. Aucune référence introuvable ni aucun code de champ affiché à la place de sa valeur.
- Cohérence des pages Word et PDF, lisibilité des diagrammes, rendu arabe, absence de contenu coupé, de doublons et de pages blanches accidentelles.
- Exactitude des deux séries de chiffres, des dénominateurs et de la chronologie. Vérification des sources, des citations et de l’absence de secrets.

Termine par les liens de téléchargement des livrables, le nombre réel de pages, de figures et de tableaux, puis les éventuels champs personnels à compléter. Si une fonction de génération ou de contrôle est indisponible, indique exactement ce qui reste à vérifier. Ne déclare aucune vérification accomplie sans l’avoir effectuée.
