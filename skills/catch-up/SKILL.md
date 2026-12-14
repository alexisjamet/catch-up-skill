---
name: catch-up
description: "Point de reprise en français d'une session longue, publié dans un artefact mis à jour à chaque appel : objet, avancement vérifié, liens à tester, décisions validées ou prises par Claude, points d'attention, actions à mener. À utiliser quand l'utilisateur tape /catch-up, demande où en est la session ou un récapitulatif, ou revient sur une session dont il a perdu le fil."
---

# Catch-up : point de reprise de session

L'utilisateur revient sur une session qui tourne depuis longtemps et en a perdu le fil. Il lui faut une lecture **rapide** qui lui permette de reprendre la main : comprendre ce qu'on fait, où on en est, et **surtout** voir les choix que Claude a faits sans lui demander, pour pouvoir les valider ou les corriger.

## Langue : français uniquement

Rédige toute la réponse en français, même si la session s'est déroulée dans une autre langue ou si le code et les messages sont en anglais. C'est la langue dans laquelle l'utilisateur veut relire et décider. Laisse tels quels les identifiants techniques : noms de fichiers, de fonctions et de branches, commandes, messages d'erreur cités. Traduis ou reformule tout le reste.

## Étape 0 : retrouver l'artefact de cette session

Le point de reprise vit dans un **artefact** propre à la session, pas dans la conversation. Au premier appel, tu le crées ; aux appels suivants, tu le **mets à jour**. L'utilisateur garde ainsi un seul lien, et ce qui ne bouge plus (la demande initiale, les décisions déjà validées) n'est pas recalculé.

```bash
T=$(ls ~/.claude/projects/*/"${CLAUDE_CODE_SESSION_ID:-none}".jsonl 2>/dev/null || ls -t ~/.claude/projects/*/*.jsonl | head -1)
SID=$(basename "$T" .jsonl); echo "session ${SID:0:8}"

# Artefacts catch-up déjà publiés dans cette session (slug dans le résultat de la publication)
jq -rs '[.[] | select(.type=="assistant") | .message.content[]? | select(.type=="tool_use" and (.name|test("publish_(version|files)$")) and ((.input.title // "") | startswith("Catch-up"))) | .id] as $ids
  | .[] | select(.type=="user") | .message.content[]? | select(.type=="tool_result" and (.tool_use_id as $i | $ids | index($i)))
  | (.content | if type=="string" then . else map(.text? // "") | join(" ") end) | scan("\"slug\"\\s*:\\s*\"([^\"]+)\"")[0]' "$T" | tail -1
```

1. **Slug trouvé** : appelle `read_artifact` avec ce slug. Tu obtiens la page actuelle et sa version (`base_version`), ainsi que la date de couverture, dans `<meta name="catch-up-maj">`. C'est une **mise à jour**.
2. **Rien trouvé dans le transcript**, par exemple après une compaction qui aurait perdu la trace : cherche avec `list_artifacts` et `query` égal aux 8 premiers caractères de `SID`. Le titre de l'artefact les contient. Vérifie que `<meta name="catch-up-session">` vaut bien `SID`.
3. **Toujours rien** : c'est une **création**.
4. **Pas d'outils d'artefacts** (autre outil que Claude, connecteur absent) : le point de reprise sera rédigé dans la conversation, en Markdown, avec les sections 1 à 7 de l'étape 5.

Étape terminée quand tu sais si c'est une création, une mise à jour (avec `slug` et `base_version`) ou un point de reprise dans la conversation.

## Étape 1 : reconstituer l'historique fidèlement

Ta mémoire de la conversation n'est pas fiable sur une session longue. Après une compaction automatique, le début de l'échange n'existe plus dans ton contexte que sous la forme d'un résumé, souvent approximatif. Or la demande initiale est justement ce que l'utilisateur veut retrouver.

Dans Claude Code, relis donc la source brute : le transcript JSONL de la session, dans `~/.claude/projects/<dossier-du-projet>/<id-de-session>.jsonl`. Les commandes ci-dessous sont en lecture seule.

```bash
T=$(ls ~/.claude/projects/*/"${CLAUDE_CODE_SESSION_ID:-none}".jsonl 2>/dev/null || ls -t ~/.claude/projects/*/*.jsonl | head -1)
S=""   # en mise à jour : la valeur de catch-up-maj lue dans l'artefact (ex. 2026-12-14T09:57:00Z)

# 0. Dernière ligne du transcript : future date de couverture
jq -r 'select(.timestamp) | .timestamp' "$T" | tail -1

# 1. Messages de l'utilisateur, en entier et dans l'ordre, avec les résumés de compaction
jq -r --arg s "$S" 'select(.type=="user" and (.isMeta|not) and (.isSidechain|not) and .timestamp > $s)
  | (.message.content | if type=="string" then . else (map(select(.type=="text").text) | join("\n")) end) as $c
  | select($c != "" and ($c | startswith("<") | not))
  | "\n## \(.timestamp[0:16]) \(if .isCompactSummary then "RÉSUMÉ DE COMPACTION" else "UTILISATEUR" end)\n\($c)"' "$T"

# 2. Réponses de Claude (tronquées) et fichiers qu'il a écrits ou modifiés
jq -r --arg s "$S" 'select(.type=="assistant" and (.isSidechain|not) and .timestamp > $s) | .timestamp[0:16] as $t | .message.content[]?
  | if .type=="text" then "\($t) CLAUDE : \(.text[0:400])"
    elif .type=="tool_use" and (.name|test("^(Write|Edit|MultiEdit|NotebookEdit)$")) then "\($t) FICHIER \(.name) : \(.input.file_path)"
    else empty end' "$T"

# 3. Liens que Claude a donnés à l'utilisateur
jq -r --arg s "$S" 'select(.type=="assistant" and (.isSidechain|not) and .timestamp > $s) | .timestamp[0:16] as $t
  | .message.content[]? | select(.type=="text") | .text | scan("https?://[^\\s)>\\]`\"]+") | "\($t) \(.)"' "$T" | sort -k2 -u
```

En mise à jour, ces commandes ne montrent que ce qui s'est passé depuis le dernier point. La demande initiale est déjà dans l'artefact : reprends-la telle quelle. Les liens et l'état git, eux, se vérifient de nouveau en entier (étapes 2 et 3), car ils changent sans que la conversation le dise.

Lis la sortie en entier, par morceaux si elle est longue. Sans `jq`, cherche dans le fichier avec `grep`. Laisse de côté l'invocation de catch-up elle-même et les tours méta.

Hors de Claude Code (Claude Desktop, claude.ai, autres outils), ou si le transcript est introuvable, appuie-toi sur le contexte de la conversation. Signale alors dans le point de reprise que le début de la session peut n'être connu que par un résumé.

Étape terminée quand tu peux citer la demande initiale et dater chaque changement de cap.

## Étape 2 : vérifier l'état réel (s'il y a du code)

Ce qui a été *dit* et ce qui a été *fait* divergent souvent. Vérifie l'état réel avant d'écrire, en lecture seule :

```bash
git status --short; git branch --show-current
git log --oneline --since="<horodatage du premier message>" ; git diff --stat
git log --oneline @{u}..HEAD 2>/dev/null   # commits non poussés
```

Regarde aussi s'il reste des tâches en arrière-plan, une PR ouverte ou des tests au dernier statut connu, si la session en fait mention. Le point de reprise reflète l'état réel, pas ce que Claude a annoncé.

Étape terminée quand chaque affirmation de la section 2 s'appuie sur une sortie de commande de cette exécution, ou qu'il n'y a pas de code.

## Étape 3 : rassembler les liens pour tester et relire

L'utilisateur veut pouvoir cliquer et voir le travail tout de suite. Pars des liens et fichiers relevés à l'étape 1, complète-les et vérifie chacun. Le transcript contient aussi de vieux liens et du bruit, et un lien mort fait perdre plus de temps qu'il n'en fait gagner.

Garde seulement les **vrais livrables** : artefacts et documents, PR, releases, branche ou dépôt, déploiements et previews, serveurs locaux, fichiers produits. Écarte la documentation consultée, les formulaires (`…/pull/new/…`, `…/releases/new`, `…/edit`), les pages de réglages, les URL d'API et les données de test. Quand un même livrable a plusieurs liens, donne le plus utile et le plus récent.

- **Artefacts et documents Claude.** Si les outils d'artefacts sont disponibles, confirme chaque artefact avec `get_artifact` : URL actuelle, titre, dernière version. Utilise aussi `list_artifacts` pour retrouver ceux que le transcript ne cite pas, en filtrant sur la période de la session. Quand un artefact a été republié, donne seulement le lien actuel.
- **Interface à tester.** Pour une URL de déploiement ou de preview, vérifie qu'elle répond (`curl -sI`). Pour un serveur local (`localhost`), regarde s'il tourne encore (`ss -ltnp` ou `curl -sI`) et donne la commande pour le relancer, trouvée dans le transcript. Si la session tourne dans un conteneur distant, dis clairement que ce `localhost` n'est pas accessible depuis le navigateur de l'utilisateur. Indique alors ce qui permet de voir l'interface : un déploiement, une preview, ou un lancement en local après avoir récupéré la branche.
- **Code.** Construis les liens à partir de `git remote get-url origin` : la branche (`…/tree/<branche>`), la comparaison avec la branche de base (`…/compare/<base>...<branche>`) et la PR si elle existe. Vérifie l'état de la PR (ouverte, fusionnée, fermée) avec `gh api` si c'est possible. Si le code n'est pas poussé, il n'existe pas de lien : dis-le et range-le dans les points d'attention.
- **Fichiers.** Donne le chemin complet des fichiers produits que l'utilisateur voudra ouvrir : rapports, exports, captures. Signale ceux qui n'existent plus.

Donne uniquement des liens que tu as retrouvés et vérifiés. Un livrable mentionné dans la session dont tu ne retrouves pas l'accès figure avec la mention « lien introuvable ».

Étape terminée quand chaque lien retenu a répondu dans cette exécution, ou porte la mention de ce qui l'empêche.

## Étape 4 : analyser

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

Reste factuel. Pour chaque décision implicite, dis ce qui a été choisi, pourquoi (si c'est connu) et quelle était l'alternative. Présente une supposition comme telle (« probablement », « d'après le résumé »). Quand une partie de l'historique n'est connue que par un résumé de compaction, dis-le.

Étape terminée quand chaque choix fait sans validation de l'utilisateur est rangé dans les décisions implicites, avec son alternative.

## Étape 5 : écrire l'artefact

L'utilisateur doit pouvoir le lire en deux minutes et savoir aussitôt quoi faire. Pour cela :

1. Utilise des **listes numérotées** (`<ol>`) partout. Les numéros permettent de répondre vite (« OK pour 5.2, non pour 5.3 »).
2. Écris **une ligne par élément**. Garde seulement ce qui sert à comprendre ou à agir.
3. Donne chaque information une seule fois, et renvoie ailleurs à son numéro (« voir 5.2 »).
4. Supprime une section vide, sauf les sections 5 et 6, où l'absence est elle-même une information (« Aucune »).
5. Rends les liens cliquables (`<a href>`) et échappe `& < > "` dans les textes repris du transcript.

**En mise à jour**, pars de la page lue à l'étape 0 :

1. Recopie **telle quelle** la section 1, en n'ajoutant à « Évolutions » que les nouveaux changements de cap. Recopie de même les décisions de la section 4 qui sont toujours valables.
2. Récris les sections 2, 3, 5, 6 et 7 d'après l'état vérifié. Une décision implicite que l'utilisateur a validée ou corrigée depuis quitte la section 5 pour la section 4.
3. Remplis « Depuis le dernier point » : ce qui a changé depuis la date de couverture précédente, en 3 à 5 lignes.
4. Incrémente `catch-up-n` et remplace `catch-up-maj` par la nouvelle date de couverture.

**En création, ou hors artefact**, lis [`references/gabarit.html`](references/gabarit.html), dans le dossier de ce skill (`${CLAUDE_SKILL_DIR}`) : garde son style et sa structure, et remplace les `…`. Hors artefact, reprends ses sections en Markdown.

La section 7 est la plus importante : c'est elle qui permet à l'utilisateur de reprendre la main. Elle intègre tout ce qui est en suspens : questions sans réponse, arbitrages attendus, tâches restantes, décisions implicites à confirmer, tests à faire, livrables à relire, processus à relancer. Pour la rédiger :

1. Classe les actions par priorité : d'abord ce qui bloque la suite ou présente un risque (voir section 6), puis le reste.
2. Commence chaque action par son étiquette et un verbe à l'infinitif. Garde seulement les étiquettes utiles.
3. Rends chaque action exécutable telle quelle : le lien, la commande ou le fichier exact, et ce qu'il faut vérifier.
4. Formule chaque décision comme une question fermée, avec les options et ta recommandation.
5. Garde au plus 7 actions. S'il y en a davantage, regroupe-les.

Étape terminée quand chaque section reflète les étapes 1 à 4, que chaque action de la section 7 se fait telle quelle, et que la page tient en deux minutes de lecture.

## Étape 6 : publier et répondre

1. **Création** : `publish_version` avec `title` « Catch-up · <sujet> · <8 premiers caractères de SID> », `icon` « notes » et la page en `content`. Le préfixe « Catch-up » et l'identifiant de session dans le titre permettent de retrouver l'artefact au prochain appel : garde-les tels quels.
2. **Mise à jour** : `publish_version` avec `slug`, `base_version` lu à l'étape 0 et la page complète, sans `title` ni `icon`. Si l'artefact est partagé, passe aussi `shared_live`. En cas de conflit de version, relis l'artefact et refais la mise à jour.
3. **Dans la conversation**, le point de reprise reste dans l'artefact. Réponds en quatre lignes au plus :
   1. le lien de l'artefact, en précisant s'il est créé ou mis à jour ;
   2. la phrase « En bref » ;
   3. le nombre d'actions qui attendent l'utilisateur et la première d'entre elles ;
   4. une alerte de la section 6, seulement s'il y en a une critique.

## Après le point de reprise

Termine ton tour sur cette réponse. L'utilisateur relit d'abord, puis valide ou corrige : les actions de la section 7 attendent sa réponse, et l'artefact est la seule chose que ce skill écrit.
