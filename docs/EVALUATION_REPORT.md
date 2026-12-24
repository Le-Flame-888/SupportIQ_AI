# SupportIQ_AI — Rapport d’évaluation

**Assistant documentaire Orange Money Maroc · Décembre 2026**

Sur 62 questions, **61 satisfont les critères automatiques de fiabilité (98,39 %)**. Le système retrouve la rubrique attendue parmi les trois premiers extraits pour les 53 questions couvertes. Il s’abstient sur les 9 questions hors documentation. Les deux évaluations enregistrées atteignent ce même résultat global, mais échouent sur des questions différentes.

## 1. Objectif et périmètre

SupportIQ_AI répond en français, en darija marocaine écrite en caractères arabes et en arabizi. L’évaluation examine trois capacités de l’assistant : retrouver le bon passage, justifier la réponse par des sources et reconnaître les limites de la documentation.

Le [jeu d’évaluation](../eval/test_questions.csv) comprend 53 questions auxquelles la documentation permet de répondre et 9 questions hors périmètre. Le [jeu provisoire en darija](../data/darija_qa_draft.jsonl) contient séparément 20 exemples, dont 15 avec réponse et 5 avec abstention. Ces exemples ne sont pas ajoutés au dénominateur de 62.

## 2. Architecture et traçabilité

1. **Préparation des documents.** Le [module d’ingestion](../backend/app/ingest.py) valide le [registre des sources](../data/sources.csv) et découpe les documents Markdown en unités de sens selon les titres ou les articles. Les métadonnées conservent notamment la source, la version et la date de capture.
2. **Recherche vectorielle.** Le modèle `gemini-embedding-001` représente les extraits et la question par des vecteurs de 768 dimensions. La [recherche](../backend/app/retrieve.py) utilise la distance cosinus dans Neon PostgreSQL, avec l’extension `pgvector` et un index HNSW. L’évaluation retient les trois premiers extraits.
3. **Génération et restitution.** L’API FastAPI transmet la question et les extraits à `gemini-3.5-flash-lite`. Le [module de réponse](../backend/app/answer.py) lit le signal d’abstention ou le détecte dans le texte lors du repli en texte libre. Il rapproche les identifiants cités des extraits récupérés. L’interface React, Vite et Tailwind affiche la réponse, les sources ou la mention « Hors documentation ».
4. **Audit.** Le [script d’évaluation](../backend/scripts/evaluate.py) conserve les résultats par question, les extraits utilisés et l’empreinte du prompt. Les [règles de fiabilité](../backend/app/reliability.py) permettent d’examiner séparément la recherche, les citations, les nombres et les faits attendus.

## 3. Résultats et interprétation

Le [README](../README.md) à la révision `35e6458` désigne le commit `75043e8` comme référence. Le [résultat du 17 décembre](../eval/results/eval_20261217_121152_202737.json) correspond à cette référence (prompt `e1918427…`). Le [résultat du 19 décembre](../eval/results/eval_20261219_161341_418863.json) utilise un autre prompt (`669a8ab9…`). Les chiffres sont issus de ces deux fichiers sauvegardés. Aucune nouvelle évaluation complète n’a été lancée pour ce rapport.

| Indicateur | 17 décembre · Référence | 19 décembre · Comparaison |
|---|---:|---:|
| Fiabilité globale | **61/62 (98,39 %)** | **61/62 (98,39 %)** |
| Rubrique attendue au premier rang (Hit@1) | 52/53 (98,11 %) | 52/53 (98,11 %) |
| Rubrique attendue parmi les trois premières (Hit@3) | 53/53 (100 %) | 53/53 (100 %) |
| Abstention hors documentation | 9/9 (100 %) | 9/9 (100 %) |
| Abstention incorrecte sur une question couverte | 1/53 (1,89 %) | 0/53 (0 %) |
| Présence de citations | 52/52 (100 %) | 53/53 (100 %) |
| Ancrage numérique | 52/52 (100 %) | 53/53 (100 %) |
| Couverture moyenne des faits évaluables | 98,06 % sur 47 réponses | 97,48 % sur 48 réponses |

**Comment lire le score.** Pour une question couverte, la réponse doit satisfaire simultanément cinq critères : absence d’abstention, réussite du Hit@3, présence d’une citation, contrôle numérique réussi et couverture d’au moins 80 % des faits lorsque cette mesure est disponible. Pour une question hors périmètre, l’abstention suffit. Les taux de citation et d’ancrage portent sur les réponses effectivement fournies aux questions couvertes.

**Deux échecs distincts.** Le 17 décembre, le système s’abstient à tort sur Q57, qui demande quelle règle retenir face à des plafonds contradictoires entre versions. Le 19 décembre, il répond à Q39 sur la vérification d’identité après oubli du code secret, mais ne couvre que 66,67 % des faits attendus. Ces deux cas montrent pourquoi un Hit@3 de 100 % ne garantit pas une réponse complète.

### Limites de l’audit

Le jeu a servi à la mise au point. Les résultats ne suffisent donc pas à estimer les performances sur de nouvelles questions. Le contrôle structurel vérifie la présence de citations. Il ne détermine pas si chaque passage justifie chaque affirmation.

Le contrôle numérique recherche les nombres normalisés dans les extraits, la question ou les faits attendus. Un montant présent dans ces textes peut ainsi être attribué à la mauvaise opération sans déclencher d’alerte. Une **validation humaine et sémantique** sur des questions inédites dans les trois formes linguistiques devrait vérifier les montants, leurs conditions d’application et la correspondance entre affirmations et sources.

## 4. Correctifs locaux après audit

Les trois modifications vérifiées restent locales, hors de `origin/main` et sans commit. Les résultats historiques ci-dessus précèdent ces changements.

| Fichier | Comportement vérifié |
|---|---|
| [answer.py](../backend/app/answer.py) | En l’absence d’identifiant de citation valide après filtrage, le système remplace la réponse par une abstention, y compris en mode texte libre. |
| [main.py](../backend/app/main.py) | Les exceptions sont journalisées côté serveur. Le client reçoit un message générique avec le statut 503 pour la santé de la base ou 502 pour le traitement de la question. |
| [db.py](../backend/app/db.py) | Une connexion directe initialise l’extension `vector` avant que les connexions ordinaires n’enregistrent ses types. |

**Vérification locale : 14 tests unitaires réussis sur 14.** Les contrôles ciblés ont utilisé des doublures pour les services externes et l’ordre d’initialisation. La connexion à la base existante et la disponibilité de `pgvector` ont également été vérifiées. L’initialisation sur une base vierge reste à confirmer en conditions réelles.

## 5. Illustrations

Les trois premières captures proviennent de l’application locale sur [localhost:5173](http://localhost:5173). Elles illustrent son comportement après les correctifs et restent distinctes des résultats historiques.

### 1. Français — Plafond de 100 000 DH et sources

![Réponse sur le plafond de 100 000 DH avec le panneau des sources ouvert](screenshots/01-francais.png)

### 2. Darija — Réutilisation du code secret

![Question en darija écrite en caractères arabes et réponse de l’assistant](screenshots/02-darija.png)

### 3. Hors périmètre — Prévision météorologique

![Demande de météo à Casablanca avec la mention Hors documentation](screenshots/03-abstention.png)

### 4. Synthèse des mesures

Le tableau suivant a été rendu dans le navigateur pour ce rapport à partir des deux fichiers JSON sauvegardés. Il présente les mesures agrégées indépendamment de l’interface de discussion.

![Comparaison des huit indicateurs enregistrés les 17 et 19 décembre](screenshots/04-metriques.png)
