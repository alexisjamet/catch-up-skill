---
name: catch-up
description: Remet l'utilisateur dans le contexte d'une session longue (plusieurs heures ou jours) quand il ne se souvient plus de quoi elle parle. Il obtient un point de reprise rapide, exclusivement en français, qui couvre la demande initiale et le périmètre, l'avancement, les décisions validées, les décisions prises implicitement par Claude, les points de vigilance, les liens pour tester ou relire ce qui a été produit (artefacts, interface, PR, déploiement, fichiers), et pour finir une liste numérotée et priorisée des actions à mener (décider, tester, relire, relancer). À utiliser dès que l'utilisateur tape /catch-up ou dit « catch-up », « on en est où ? », « rappelle-moi le contexte », « résume la session », « je reprends après une pause », « fais-moi un point », « où en était-on », « recap », « where were we », ou revient sur une session ancienne sans savoir où il en est, même sans nommer le skill.
---

# Catch-up : point de reprise de session

L'utilisateur revient sur une session qui tourne depuis longtemps et en a perdu le fil. Il lui faut une lecture **rapide** qui lui permette de reprendre la main : comprendre ce qu'on fait, où on en est, et **surtout** voir les choix que Claude a faits sans lui demander, pour pouvoir les valider ou les corriger.

## Langue : français uniquement

Rédige toute la réponse en français, même si la session s'est déroulée dans une autre langue ou si le code et les messages sont en anglais. C'est la langue dans laquelle l'utilisateur veut relire et décider. Laisse tels quels les identifiants techniques : noms de fichiers, de fonctions et de branches, commandes, messages d'erreur cités. Traduis ou reformule tout le reste.

## Étape 1 : reconstituer l'historique fidèlement

Ta mémoire de la conversation n'est pas fiable sur une session longue. Après une compaction automatique, le début de l'échange n'existe plus dans ton contexte que sous la forme d'un résumé, souvent approximatif. Or la demande initiale est justement ce que l'utilisateur veut retrouver.

Dans Claude Code, relis donc la source brute : le transcript JSONL de la session, dans `~/.claude/projects/<dossier-du-projet>/<id-de-session>.jsonl`. Les commandes ci-dessous sont en lecture seule.

```bash
# Transcript de la session en cours (à défaut, le plus récent)
T=$(ls ~/.claude/projects/*/"${CLAUDE_CODE_SESSION_ID:-none}".jsonl 2>/dev/null || ls -t ~/.claude/projects/*/*.jsonl | head -1)

# 1. Messages de l'utilisateur, en entier et dans l'ordre, avec les résumés de compaction
jq -r 'select(.type=="user" and (.isMeta|not) and (.isSidechain|not))
  | (.message.content | if type=="string" then . else (map(select(.type=="text").text) | join("\n")) end) as $c
  | select($c != "" and ($c | startswith("<") | not))
  | "\n## \(.timestamp[0:16]) \(if .isCompactSummary then "RÉSUMÉ DE COMPACTION" else "UTILISATEUR" end)\n\($c)"' "$T"

# 2. Réponses de Claude (tronquées) et fichiers qu'il a écrits ou modifiés
jq -r 'select(.type=="assistant" and (.isSidechain|not)) | .timestamp[0:16] as $t | .message.content[]?
  | if .type=="text" then "\($t) CLAUDE : \(.text[0:400])"
    elif .type=="tool_use" and (.name|test("^(Write|Edit|MultiEdit|NotebookEdit)$")) then "\($t) FICHIER \(.name) : \(.input.file_path)"
    else empty end' "$T"

# 3. Liens que Claude a donnés à l'utilisateur
jq -r 'select(.type=="assistant" and (.isSidechain|not)) | .timestamp[0:16] as $t
  | .message.content[]? | select(.type=="text") | .text | scan("https?://[^\\s)>\\]`\"]+") | "\($t) \(.)"' "$T" | sort -k2 -u
```

Lis la sortie en entier, par morceaux si elle est longue, plutôt que de la survoler. Sans `jq`, cherche dans le fichier avec `grep`. Ignore l'invocation de catch-up elle-même et les tours méta.

Hors de Claude Code (Claude Desktop, claude.ai, autres outils), ou si le transcript est introuvable, appuie-toi sur le contexte de la conversation. Signale alors dans le point de reprise que le début de la session peut n'être connu que par un résumé.

## Étape 2 : vérifier l'état réel (s'il y a du code)

Ce qui a été *dit* et ce qui a été *fait* divergent souvent. Vérifie l'état réel avant d'écrire, en lecture seule :

```bash
git status --short; git branch --show-current
git log --oneline --since="<horodatage du premier message>" ; git diff --stat
git log --oneline @{u}..HEAD 2>/dev/null   # commits non poussés
```

Regarde aussi s'il reste des tâches en arrière-plan, une PR ouverte ou des tests au dernier statut connu, si la session en fait mention. Le point de reprise doit refléter l'état réel, pas ce que Claude a annoncé.

## Étape 3 : rassembler les liens pour tester et relire

L'utilisateur veut pouvoir cliquer et voir le travail tout de suite. Pars des liens et fichiers relevés à l'étape 1, complète-les et vérifie chacun. Le transcript contient aussi de vieux liens et du bruit, et un lien mort fait perdre plus de temps qu'il n'en fait gagner.

Ne garde que de **vrais livrables** : artefacts et documents, PR, releases, branche ou dépôt, déploiements et previews, serveurs locaux, fichiers produits. Écarte la documentation consultée, les formulaires (`…/pull/new/…`, `…/releases/new`, `…/edit`), les pages de réglages, les URL d'API et les données de test. Quand un même livrable a plusieurs liens, ne donne que le plus utile et le plus récent.

- **Artefacts et documents Claude.** Si les outils d'artefacts sont disponibles, confirme chaque artefact avec `get_artifact` : URL actuelle, titre, dernière version. Utilise aussi `list_artifacts` pour retrouver ceux que le transcript ne cite pas, en filtrant sur la période de la session. Quand un artefact a été republié, donne seulement le lien actuel.
- **Interface à tester.** Pour une URL de déploiement ou de preview, vérifie qu'elle répond (`curl -sI`). Pour un serveur local (`localhost`), regarde s'il tourne encore (`ss -ltnp` ou `curl -sI`) et donne la commande pour le relancer, trouvée dans le transcript. Si la session tourne dans un conteneur distant, dis clairement que ce `localhost` n'est pas accessible depuis le navigateur de l'utilisateur. Indique alors ce qui permet de voir l'interface : un déploiement, une preview, ou un lancement en local après avoir récupéré la branche.
- **Code.** Construis les liens à partir de `git remote get-url origin` : la branche (`…/tree/<branche>`), la comparaison avec la branche de base (`…/compare/<base>...<branche>`) et la PR si elle existe. Vérifie l'état de la PR (ouverte, fusionnée, fermée) avec `gh api` si c'est possible. Si le code n'est pas poussé, il n'existe pas de lien : dis-le et range-le dans les points d'attention.
- **Fichiers.** Donne le chemin complet des fichiers produits que l'utilisateur voudra ouvrir : rapports, exports, captures. Signale ceux qui n'existent plus.

N'invente jamais un lien. Si tu ne retrouves pas l'accès à un livrable mentionné dans la session, dis-le explicitement.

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

Reste factuel. Pour chaque décision implicite, dis ce qui a été choisi, pourquoi (si c'est connu) et quelle était l'alternative. Ne présente pas une supposition comme un fait. Quand une partie de l'historique n'est connue que par un résumé de compaction, dis-le.

## Étape 5 : rédiger le point de reprise

L'utilisateur doit pouvoir le lire en deux minutes et savoir aussitôt quoi faire. Pour cela :

1. Utilise des **listes numérotées** (1., 2., 3.) partout, jamais de puces. Les numéros permettent de répondre vite (« OK pour 5.2, non pour 5.3 »).
2. Écris **une ligne par élément**, sans paragraphe. Coupe tout ce qui ne sert ni à comprendre ni à agir.
3. Ne répète pas une information d'une section à l'autre. Renvoie plutôt à son numéro (« voir 5.2 »).
4. Supprime une section vide, sauf les sections 5 et 6, où l'absence est elle-même une information (« Aucune »).
5. Vise un écran : une quarantaine de lignes au plus, hors liens.

```markdown
# Point de reprise : <sujet en quelques mots>

**En bref** : <une phrase : ce qu'on fait et où on en est.>

## 1. Objet de la session
1. **Demande initiale** (<date>) : <reformulation fidèle, courte citation si utile>
2. **Problème à résoudre** : …
3. **Périmètre** : <dedans / explicitement dehors>
4. **Évolutions** : <changement de cap, décidé par qui>

## 2. Où on en est
1. **Fait** : <étapes clés, d'après l'état git vérifié>
2. **En cours** : <ce qui était en train d'être fait à la pause>
3. **État technique** : branche `…`, <non commité / non poussé / PR n°…>, tests <statut>

## 3. Liens pour tester et relire
1. **<Livrable>** (<artefact / interface / PR / document / fichier>) : <URL ou chemin> ; <état : à jour, en ligne, serveur arrêté…>

## 4. Décisions validées par toi
1. <décision> (<quand>)

## 5. Décisions prises par Claude sans ta validation
1. **<décision>** : <choix> ; pourquoi : … ; alternative : … ; changer coûterait : <peu / moyen / beaucoup>

## 6. Points d'attention
1. ⚠️ <le plus critique d'abord : sécurité, action irréversible, travail non poussé…>

## 7. Ce que tu dois faire maintenant
1. **[Décider]** <question précise> : A) … / B) … ; ma recommandation : … (voir 5.1)
2. **[Tester]** <quoi> sur <lien ou commande> : vérifier que <résultat attendu>
3. **[Relire]** <fichier, PR ou artefact> : surtout <le point à regarder>
4. **[Relancer]** `<commande>` : <pourquoi : serveur arrêté, tests jamais lancés…>
5. **[Répondre]** <question laissée sans réponse dans la session>
```

La section 7 est la plus importante : c'est elle qui permet à l'utilisateur de reprendre la main. Elle intègre tout ce qui est en suspens : questions sans réponse, arbitrages attendus, tâches restantes, décisions implicites à confirmer, tests à faire, livrables à relire, processus à relancer. Pour la rédiger :

1. Classe les actions par priorité : d'abord ce qui bloque la suite ou présente un risque (voir section 6), puis le reste.
2. Commence chaque action par son étiquette et un verbe à l'infinitif. Garde seulement les étiquettes utiles.
3. Rends chaque action exécutable telle quelle : le lien, la commande ou le fichier exact, et ce qu'il faut vérifier.
4. Formule chaque décision comme une question fermée, avec les options et ta recommandation.
5. Garde au plus 7 actions. S'il y en a davantage, regroupe-les.

## Après le point de reprise

Arrête-toi là. Ne commence aucune des actions de la section 7 et ne reprends pas le travail, ne modifie aucun fichier et n'exécute aucune action qui change quoi que ce soit : l'utilisateur veut d'abord relire, puis valider ou corriger. Attends sa réponse.
