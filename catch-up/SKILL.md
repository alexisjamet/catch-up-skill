---
name: catch-up
description: Remet l'utilisateur dans le contexte d'une session longue (plusieurs heures ou jours) quand il ne se souvient plus de quoi elle parle. Il obtient un point de reprise rapide, exclusivement en français, qui couvre la demande initiale et le périmètre, l'avancement, les décisions validées, les décisions prises implicitement par Claude, ce qui reste en suspens et les points de vigilance. À utiliser dès que l'utilisateur tape /catch-up ou dit « catch-up », « on en est où ? », « rappelle-moi le contexte », « résume la session », « je reprends après une pause », « fais-moi un point », « où en était-on », « recap », « where were we », ou revient sur une session ancienne sans savoir où il en est, même sans nommer le skill.
---

# Catch-up : point de reprise de session

L'utilisateur revient sur une session qui tourne depuis longtemps et en a perdu le fil. Il lui faut une lecture **rapide** qui lui permette de reprendre la main : comprendre ce qu'on fait, où on en est, et **surtout** voir les choix que Claude a faits sans lui demander, pour pouvoir les valider ou les corriger.

## Langue : français uniquement

Rédige toute la réponse en français, même si la session s'est déroulée dans une autre langue ou si le code et les messages sont en anglais. C'est la langue dans laquelle l'utilisateur veut relire et décider. Laisse tels quels les identifiants techniques : noms de fichiers, de fonctions et de branches, commandes, messages d'erreur cités. Traduis ou reformule tout le reste.

## Étape 1 : reconstituer l'historique fidèlement

Ta mémoire de la conversation n'est pas fiable sur une session longue. Après une compaction automatique, le début de l'échange n'existe plus dans ton contexte que sous la forme d'un résumé, souvent approximatif. Or la demande initiale est justement ce que l'utilisateur veut retrouver. Relis donc la source brute :

```bash
python3 <chemin-de-ce-skill>/scripts/session_timeline.py
```

Le script lit le transcript JSONL de la session en cours (`~/.claude/projects/…/<session-id>.jsonl`) et affiche dans l'ordre les messages de l'utilisateur en entier, les réponses de Claude tronquées, les appels d'outils sur une ligne chacun et les résumés de compaction, signalés comme tels. Options utiles :

- `--max-assistant 2000` : réponses de Claude moins tronquées.
- `--no-tools` : historique sans les appels d'outils.
- `--file <x.jsonl>` : un autre transcript.

Si la sortie est très longue, lis-la par morceaux plutôt que de la survoler. Si le script ne trouve rien (environnement autre que Claude Code, transcript absent), appuie-toi sur le contexte de la conversation et dis-le dans le point de reprise.

Ignore l'invocation de catch-up elle-même et les tours méta.

## Étape 2 : vérifier l'état réel (s'il y a du code)

Ce qui a été *dit* et ce qui a été *fait* divergent souvent. Vérifie l'état réel avant d'écrire, en lecture seule :

```bash
git status --short; git branch --show-current
git log --oneline --since="<horodatage du premier message>" ; git diff --stat
git log --oneline @{u}..HEAD 2>/dev/null   # commits non poussés
```

Regarde aussi s'il reste des tâches en arrière-plan, une PR ouverte ou des tests au dernier statut connu, si la session en fait mention. Le point de reprise doit refléter l'état réel, pas ce que Claude a annoncé.

## Étape 3 : analyser

Avant d'écrire, distingue les éléments suivants :

- **Demande initiale et ses évolutions.** Le premier message pose le sujet, mais le périmètre a souvent bougé en cours de route : ajouts, abandons, réorientations. Signale chaque évolution avec son origine.
- **Décisions validées par l'utilisateur.** Il les a demandées ou acceptées explicitement.
- **Décisions implicites de Claude.** Ce sont tous les choix que Claude a faits sans les soumettre à l'utilisateur, ou en les annonçant sans attendre de réponse. C'est la partie la plus précieuse du point de reprise, parce que l'utilisateur ne peut pas corriger ce qu'il ne voit pas. Cherche activement :
  - les choix d'architecture, de bibliothèque, de format ou de nommage ;
  - les interprétations d'une consigne ambiguë ;
  - les raccourcis : tests sautés ou désactivés, gestion d'erreur simplifiée, cas limites ignorés, valeurs en dur, TODO laissés ;
  - les contournements d'un blocage ;
  - les fichiers créés, supprimés ou modifiés hors du périmètre demandé ;
  - les actions extérieures : commit, push, PR, appels réseau, installations ;
  - les hypothèses de travail jamais confirmées.
- **En suspens.** Ce sont les questions posées à l'utilisateur et restées sans réponse, les arbitrages à faire, les tâches annoncées mais non réalisées et le travail interrompu.
- **Points de vigilance.** Ce sont les éléments dont l'oubli coûterait cher :
  - la sécurité : secrets en clair, permissions élargies, injection, données sensibles, dépendances douteuses ;
  - les actions irréversibles, faites ou à venir ;
  - les décisions structurantes difficiles à défaire ;
  - le travail non commité ou non poussé, qu'un environnement éphémère ferait perdre ;
  - les tests en échec ou jamais lancés ;
  - les écarts entre ce qui a été annoncé et ce qui a été fait ;
  - la dette introduite volontairement.

Reste factuel. Pour chaque décision implicite, dis ce qui a été choisi, pourquoi (si c'est connu) et quelle était l'alternative. Ne présente pas une supposition comme un fait. Quand une partie de l'historique n'est connue que par un résumé de compaction, dis-le.

## Étape 4 : rédiger le point de reprise

Utilise ce gabarit. Il doit pouvoir se lire en deux minutes : des phrases courtes, une idée par puce, les détails techniques seulement quand ils servent la décision. Supprime une section vide plutôt que d'y écrire « rien à signaler », sauf pour les décisions implicites et les points de vigilance, où l'absence est elle-même une information utile.

```markdown
# Point de reprise : <sujet en quelques mots>

## 1. Objet de la session
- **Demande initiale** : <reformulation fidèle, avec une courte citation si elle éclaire> (<date>)
- **Problème à résoudre** : …
- **Périmètre** : <ce qui est dedans, ce qui est explicitement dehors>
- **Évolutions** : <changements de cap, avec qui les a décidés>

## 2. Où on en est
<2-3 phrases de synthèse : l'état global en une lecture.>
- **Réalisé** : <étapes faites, fichiers clés, commits ; s'appuyer sur l'état git vérifié>
- **En cours** : <ce qui était en train d'être fait au moment de la pause>
- **État technique** : branche `…`, <non commité / non poussé / PR #…>, tests <statut>

## 3. Décisions validées par toi
- <décision> : <quand, en un mot de contexte>

## 4. Décisions prises par Claude sans ta validation
> À valider ou corriger.
- **<décision>** : <ce qui a été choisi> ; *pourquoi* : … ; *alternative* : … ; *impact d'un changement* : <faible / moyen / lourd>

## 5. En suspens
- <question ouverte ou arbitrage attendu de ta part>
- <tâche restante>

## 6. Points d'attention
- ⚠️ <le plus critique d'abord : sécurité, irréversible, perte de travail possible…>

## 7. Pour reprendre
<La prochaine étape logique, en une ou deux phrases, et la ou les questions auxquelles l'utilisateur doit répondre pour débloquer la suite.>
```

## Après le point de reprise

Arrête-toi là. Ne reprends pas le travail, ne modifie aucun fichier et n'exécute aucune action qui change quoi que ce soit : l'utilisateur veut d'abord relire, puis valider ou corriger. Attends sa réponse.
