# catch-up

Plugin Claude Code et skill Claude qui servent à reprendre une session longue dont on a perdu le fil. Le point de reprise est publié **en français** dans un artefact attaché à la session. À chaque nouvel appel, le même artefact est mis à jour, sans recalculer ce qui ne bouge plus, comme la demande initiale.

```text
/catch-up
```

Ou, sans nommer le skill : « on en est où ? », « rappelle-moi le contexte », « fais-moi un point ».

## Ce que fait le skill

Le point de reprise couvre :

1. l'objet de la session : la demande initiale, le problème, le périmètre et ses évolutions ;
2. l'état d'avancement, vérifié dans git ;
3. les liens pour tester et relire : artefacts, interface déployée ou locale, PR, branche, fichiers produits, chacun vérifié ;
4. les décisions validées par l'utilisateur ;
5. les décisions prises par Claude sans validation, à valider ou corriger ;
6. les points d'attention : sécurité, actions irréversibles, travail non poussé, etc. ;
7. **ce que l'utilisateur doit faire maintenant** : une liste priorisée d'actions étiquetées [Décider], [Tester], [Relire], [Relancer] ou [Répondre], chacune avec le lien ou la commande exacte.

Le format est court et entièrement numéroté, pour qu'on puisse répondre par numéro (« OK pour 5.2 »). Dans la conversation, Claude ne donne que le lien de l'artefact, une phrase de synthèse et la première action à mener.

Le skill tient dans [`skills/catch-up/SKILL.md`](skills/catch-up/SKILL.md), sans script ; le gabarit de la page, qui ne sert qu'à la création, est dans [`references/gabarit.html`](skills/catch-up/references/gabarit.html). Dans Claude Code, il relit le transcript brut de la session (`~/.claude/projects/…/<session-id>.jsonl`) avec `jq`. La demande initiale reste ainsi exacte même après une compaction du contexte.

<!-- skill-kit:install fr -->
## Installation

### Claude Code : plugin (recommandé)

Dans un terminal :

```bash
claude plugin install catch-up --marketplace alexisjamet/catch-up-skill
```

Ou depuis une session Claude Code, **une commande à la fois** (validez la première avec Entrée avant de coller la seconde, sinon elles se retrouvent dans le même champ) :

```text
/plugin marketplace add alexisjamet/catch-up-skill
```

```text
/plugin install catch-up@catch-up-skill
```

Lancez ensuite `/reload-plugins`, ou redémarrez Claude Code. Le skill s'appelle `/catch-up:catch-up` ; `/catch-up` fonctionne aussi tant qu'aucune autre commande ne porte ce nom.

### Autres agents, ou skill seul dans Claude Code : skills.sh

Pour Cursor, Codex, OpenCode et les autres agents compatibles avec les skills, ou pour la commande courte `/catch-up` dans Claude Code sans plugin :

```bash
npx skills@latest add alexisjamet/catch-up-skill
```

L'installeur demande pour quels agents installer ; `-a claude-code` (ou `cursor`, `codex`, `opencode`…) les choisit d'avance, et `-g` installe pour tous vos projets plutôt que pour le dossier courant. Choisissez une seule voie, plugin ou skills.sh : avec les deux, le skill est installé deux fois.

### Claude Desktop et claude.ai

1. Téléchargez **[catch-up.zip](https://github.com/alexisjamet/catch-up-skill/releases/latest/download/catch-up.zip)**, joint à chaque [release](https://github.com/alexisjamet/catch-up-skill/releases/latest). N'utilisez pas le bouton « Download ZIP » de GitHub : son archive ajoute un dossier au-dessus du skill et n'est pas reconnue.
2. Vérifiez que l'exécution de code est activée (Paramètres, Capacités) : les skills en ont besoin. Sur un forfait Team ou Enterprise, un administrateur l'active pour l'organisation.
3. Dans Personnaliser, Skills, choisissez Ajouter, puis Importer, et sélectionnez `catch-up.zip`.

## Mettre à jour

| Installé comme | Pour passer à la dernière version |
| --- | --- |
| plugin | `claude plugin marketplace update catch-up-skill && claude plugin update catch-up@catch-up-skill`, puis redémarrez Claude Code |
| skills.sh | `npx skills@latest update catch-up` |
| Claude Desktop, claude.ai | supprimez le skill, puis importez le nouveau `catch-up.zip` |

Les nouveautés de chaque version sont dans le [CHANGELOG](CHANGELOG.md).
<!-- /skill-kit:install -->

## Compatibilité

| | Claude Code | Claude Desktop, claude.ai |
|---|---|---|
| Point de reprise en français, dans un artefact mis à jour | ✅ | ✅ |
| Relecture du transcript complet, même après compaction | ✅ | ❌ (contexte de la conversation seulement) |
| Vérification git et des liens | ✅ | ❌ (pas d'accès au dépôt local) |

La relecture du transcript utilise `jq` ; sans `jq`, Claude se rabat sur une recherche avec `grep`. L'artefact nécessite les outils d'artefacts de Claude : s'ils ne sont pas disponibles, le point de reprise est rédigé dans la conversation.

<!-- skill-kit:release fr -->
## Publier une version

1. Modifiez le skill dans [`skills/catch-up/`](skills/catch-up/).
2. Augmentez `version` dans [`.claude-plugin/plugin.json`](.claude-plugin/plugin.json) : correctif `X.Y.Z+1`, ajout `X.Y+1.0`, rupture `X+1.0.0`. C'est ce seul numéro qui fait recevoir la mise à jour aux utilisateurs du plugin ; `marketplace.json` n'en porte pas.
3. Ajoutez en tête de [`CHANGELOG.md`](CHANGELOG.md) une entrée `## X.Y.Z — AAAA-MM-JJ`.
4. Fusionnez sur `main`. L'action [Release](.github/workflows/release.yml) vérifie le dépôt, crée le tag `vX.Y.Z` et la release GitHub avec les notes du changelog, et y joint `catch-up.zip`.

Sur une pull request, la même action refuse une modification de `skills/` sans nouvelle version. Pour vérifier en local : `python3 .github/scripts/check.py --base main`, et `python3 .github/scripts/check.py --build dist` pour construire le zip.
<!-- /skill-kit:release -->

## Licence

[MIT](LICENSE)
