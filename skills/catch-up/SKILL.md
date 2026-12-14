---
name: catch-up
description: Remet l'utilisateur dans le contexte d'une session longue (plusieurs heures ou jours) quand il ne se souvient plus de quoi elle parle. Il obtient, sous forme d'artefact attaché à la session et mis à jour à chaque nouvel appel, un point de reprise rapide, exclusivement en français, qui couvre la demande initiale et le périmètre, l'avancement, les décisions validées, les décisions prises implicitement par Claude, les points de vigilance, les liens pour tester ou relire ce qui a été produit (artefacts, interface, PR, déploiement, fichiers), et pour finir une liste numérotée et priorisée des actions à mener (décider, tester, relire, relancer). À utiliser dès que l'utilisateur tape /catch-up ou dit « catch-up », « on en est où ? », « rappelle-moi le contexte », « résume la session », « je reprends après une pause », « fais-moi un point », « où en était-on », « recap », « where were we », ou revient sur une session ancienne sans savoir où il en est, même sans nommer le skill.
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
4. **Pas d'outils d'artefacts** (autre outil que Claude, connecteur absent) : rédige le point de reprise dans la conversation, en Markdown, avec les mêmes sections que l'artefact décrit à l'étape 5.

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

En mise à jour, ces commandes ne montrent que ce qui s'est passé depuis le dernier point. La demande initiale est déjà dans l'artefact : ne la recalcule pas. Les liens et l'état git, eux, se vérifient de nouveau en entier (étapes 2 et 3), car ils changent sans que la conversation le dise.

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

## Étape 5 : écrire l'artefact

L'utilisateur doit pouvoir le lire en deux minutes et savoir aussitôt quoi faire. Pour cela :

1. Utilise des **listes numérotées** (`<ol>`) partout, jamais de puces. Les numéros permettent de répondre vite (« OK pour 5.2, non pour 5.3 »).
2. Écris **une ligne par élément**, sans paragraphe. Coupe tout ce qui ne sert ni à comprendre ni à agir.
3. Ne répète pas une information d'une section à l'autre. Renvoie plutôt à son numéro (« voir 5.2 »).
4. Supprime une section vide, sauf les sections 5 et 6, où l'absence est elle-même une information (« Aucune »).
5. Rends les liens cliquables (`<a href>`) et échappe `& < > "` dans les textes repris du transcript.

**En mise à jour**, pars de la page lue à l'étape 0 :

1. Recopie **telle quelle** la section 1, en n'ajoutant à « Évolutions » que les nouveaux changements de cap. Recopie de même les décisions de la section 4 qui sont toujours valables.
2. Récris les sections 2, 3, 5, 6 et 7 d'après l'état vérifié. Une décision implicite que l'utilisateur a validée ou corrigée depuis quitte la section 5 pour la section 4.
3. Remplis « Depuis le dernier point » : ce qui a changé depuis la date de couverture précédente, en 3 à 5 lignes.
4. Incrémente `catch-up-n` et remplace `catch-up-maj` par la nouvelle date de couverture.

Gabarit (garde le style et la structure, remplace les `…`) :

```html
<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Catch-up · … sujet … · SID8</title>
<meta name="claude:search" content="Point de reprise d'une session de travail avec Claude : objet, avancement, liens, décisions, points d'attention et actions à mener. Page de lecture en une colonne, listes numérotées.">
<meta name="catch-up-session" content="… SID complet …"><meta name="catch-up-maj" content="… horodatage ISO de la dernière ligne couverte …"><meta name="catch-up-n" content="1">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;600&family=Spectral:wght@500&display=swap">
<style>
:root{color-scheme:light dark;--bg:light-dark(#fff,#0d0e18);--ink:light-dark(#14110f,#ecebf2);--mut:light-dark(#5d5a66,#a3a1b3);--acc:light-dark(#1d2bd8,#8f99ff);--line:light-dark(#e3e2ea,#262838);--warn:light-dark(#b3261e,#ff8a80)}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 Inter,system-ui,sans-serif;overflow-x:clip}
main{max-width:760px;margin:0 auto;padding:32px 20px 64px}
h1{font:500 clamp(30px,5vw,44px)/1.08 Spectral,Georgia,serif;margin:0 0 8px}
h2{font:600 19px/1.3 Inter,sans-serif;margin:36px 0 8px;padding-top:16px;border-top:1px solid var(--line)}
.meta{color:var(--mut);font-size:14px;margin:0 0 20px}
.bref{font-size:19px;margin:0;padding:16px 18px;background:light-dark(#eef0ff,#161a3a);border-radius:10px}
ol{margin:0;padding-inline-start:1.6em}li{margin:6px 0}li ol{margin-top:4px}
a{color:var(--acc);overflow-wrap:anywhere}code{font-size:14px;overflow-wrap:anywhere}
.warn::marker,.warn strong{color:var(--warn)}
#s7{background:light-dark(#f6f6fb,#14162a);border-radius:12px;padding:4px 20px 16px;border:0;margin-top:40px}
.tag{font-weight:600;color:var(--acc)}
</style></head><body><main>
<h1>Point de reprise : … sujet …</h1>
<p class="meta">Mis à jour le … · point n°1 · session <code>SID8</code> … lien de la session s'il est connu …</p>
<p class="bref"><strong>En bref :</strong> … une phrase : ce qu'on fait et où on en est …</p>
<section id="s0"><h2>Depuis le dernier point</h2><ol><li>…</li></ol></section>  <!-- seulement en mise à jour -->
<section id="s1"><h2>1. Objet de la session</h2><ol>
<li><strong>Demande initiale</strong> (… date …) : … reformulation fidèle, courte citation si utile …</li>
<li><strong>Problème à résoudre</strong> : …</li><li><strong>Périmètre</strong> : … dedans / explicitement dehors …</li>
<li><strong>Évolutions</strong> :<ol><li>… changement de cap, décidé par qui, quand …</li></ol></li></ol></section>
<section id="s2"><h2>2. Où on en est</h2><ol>
<li><strong>Fait</strong> : … d'après l'état git vérifié …</li><li><strong>En cours</strong> : …</li>
<li><strong>État technique</strong> : branche <code>…</code>, … non commité / non poussé / PR n°…, tests …</li></ol></section>
<section id="s3"><h2>3. Liens pour tester et relire</h2><ol>
<li><strong>… livrable …</strong> (… type …) : <a href="…">…</a> ; … état vérifié …</li></ol></section>
<section id="s4"><h2>4. Décisions validées par toi</h2><ol><li>… décision (quand) …</li></ol></section>
<section id="s5"><h2>5. Décisions prises par Claude sans ta validation</h2><ol>
<li><strong>… décision …</strong> : … choix ; pourquoi : … ; alternative : … ; changer coûterait : peu / moyen / beaucoup</li></ol></section>
<section id="s6"><h2>6. Points d'attention</h2><ol><li class="warn"><strong>…</strong> … le plus critique d'abord …</li></ol></section>
<section id="s7"><h2>7. Ce que tu dois faire maintenant</h2><ol>
<li><span class="tag">[Décider]</span> … question fermée : A) … / B) … ; ma recommandation : … (voir 5.1)</li>
<li><span class="tag">[Tester]</span> … quoi, sur quel lien ou avec quelle commande, et ce qu'il faut vérifier …</li>
<li><span class="tag">[Relire]</span> … fichier, PR ou artefact, et le point à regarder …</li>
<li><span class="tag">[Relancer]</span> <code>…</code> : … pourquoi …</li>
<li><span class="tag">[Répondre]</span> … question restée sans réponse …</li></ol></section>
</main></body></html>
```

La section 7 est la plus importante : c'est elle qui permet à l'utilisateur de reprendre la main. Elle intègre tout ce qui est en suspens : questions sans réponse, arbitrages attendus, tâches restantes, décisions implicites à confirmer, tests à faire, livrables à relire, processus à relancer. Pour la rédiger :

1. Classe les actions par priorité : d'abord ce qui bloque la suite ou présente un risque (voir section 6), puis le reste.
2. Commence chaque action par son étiquette et un verbe à l'infinitif. Garde seulement les étiquettes utiles.
3. Rends chaque action exécutable telle quelle : le lien, la commande ou le fichier exact, et ce qu'il faut vérifier.
4. Formule chaque décision comme une question fermée, avec les options et ta recommandation.
5. Garde au plus 7 actions. S'il y en a davantage, regroupe-les.

## Étape 6 : publier et répondre

1. **Création** : `publish_version` avec `title` « Catch-up · <sujet> · <8 premiers caractères de SID> », `icon` « notes » et la page en `content`. Le préfixe « Catch-up » et l'identifiant de session dans le titre permettent de retrouver l'artefact au prochain appel : ne les change pas.
2. **Mise à jour** : `publish_version` avec `slug`, `base_version` lu à l'étape 0 et la page complète, sans `title` ni `icon`. Si l'artefact est partagé, passe aussi `shared_live`. En cas de conflit de version, relis l'artefact et refais la mise à jour.
3. **Dans la conversation**, ne recopie pas le point de reprise. Réponds en quatre lignes au plus :
   1. le lien de l'artefact, en précisant s'il est créé ou mis à jour ;
   2. la phrase « En bref » ;
   3. le nombre d'actions qui attendent l'utilisateur et la première d'entre elles ;
   4. une alerte de la section 6, seulement s'il y en a une critique.

## Après le point de reprise

Arrête-toi là. Ne commence aucune des actions de la section 7 et ne reprends pas le travail, ne modifie aucun autre fichier et n'exécute aucune autre action qui change quoi que ce soit : l'utilisateur veut d'abord relire, puis valider ou corriger. Attends sa réponse.
