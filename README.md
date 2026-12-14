# catch-up

Plugin Claude Code et skill Claude qui servent à reprendre une session longue dont on a perdu le fil. Le point de reprise est publié **en français** dans un artefact attaché à la session. À chaque nouvel appel, le même artefact est mis à jour, sans recalculer ce qui ne bouge plus, comme la demande initiale.

Le point de reprise couvre :

1. l'objet de la session : la demande initiale, le problème, le périmètre et ses évolutions ;
2. l'état d'avancement, vérifié dans git ;
3. les liens pour tester et relire : artefacts, interface déployée ou locale, PR, branche, fichiers produits, chacun vérifié ;
4. les décisions validées par l'utilisateur ;
5. les décisions prises par Claude sans validation, à valider ou corriger ;
6. les points d'attention : sécurité, actions irréversibles, travail non poussé, etc. ;
7. **ce que l'utilisateur doit faire maintenant** : une liste priorisée d'actions étiquetées [Décider], [Tester], [Relire], [Relancer] ou [Répondre], chacune avec le lien ou la commande exacte.

Le format est court et entièrement numéroté, pour qu'on puisse répondre par numéro (« OK pour 5.2 »). Dans la conversation, Claude ne donne que le lien de l'artefact, une phrase de synthèse et la première action à mener.

Le skill tient en un seul fichier, [`skills/catch-up/SKILL.md`](skills/catch-up/SKILL.md), sans script. Dans Claude Code, il relit le transcript brut de la session (`~/.claude/projects/…/<session-id>.jsonl`) avec `jq`. La demande initiale reste ainsi exacte même après une compaction du contexte.

## Installation

### Claude Code : plugin (recommandé)

Le dépôt est une marketplace de plugins Claude Code. Dans Claude Code :

```text
/plugin install catch-up --marketplace alexisjamet/catch-up-skill
```

Sur une version de Claude Code antérieure à 2.1.275 (vérifiez avec `claude --version`), faites-le en deux temps, **une commande à la fois** : si vous collez les deux lignes ensemble, la seconde se retrouve dans le champ de la première et l'ajout échoue.

1. Ajoutez la marketplace, puis validez avec Entrée :
   ```text
   /plugin marketplace add alexisjamet/catch-up-skill
   ```
2. Une fois la marketplace ajoutée, installez le plugin :
   ```text
   /plugin install catch-up@catch-up-skill
   ```

Lancez ensuite `/catch-up:catch-up` (les skills d'un plugin portent le nom du plugin en préfixe), ou dites simplement « on en est où ? ». Les mises à jour arrivent avec `/plugin marketplace update catch-up-skill`.

### Claude Code : skill seul

Pour la commande courte `/catch-up`, sans passer par un plugin :

```bash
# pour tous vos projets
mkdir -p ~/.claude/skills/catch-up && curl -fsSL -o ~/.claude/skills/catch-up/SKILL.md \
  https://raw.githubusercontent.com/alexisjamet/catch-up-skill/main/skills/catch-up/SKILL.md
# ou, pour un seul projet (à commiter pour le partager avec l'équipe) :
mkdir -p <projet>/.claude/skills/catch-up && curl -fsSL -o <projet>/.claude/skills/catch-up/SKILL.md \
  https://raw.githubusercontent.com/alexisjamet/catch-up-skill/main/skills/catch-up/SKILL.md
```

Le skill est pris en compte dans la session en cours, sans redémarrage. S'il n'apparaît pas, lancez `/reload-skills`.

### Claude Desktop et claude.ai

1. Téléchargez **[catch-up.zip](https://github.com/alexisjamet/catch-up-skill/releases/latest/download/catch-up.zip)**, joint à chaque [release](https://github.com/alexisjamet/catch-up-skill/releases/latest). L'archive contient le dossier `catch-up/` au premier niveau. N'utilisez pas le bouton « Download ZIP » de GitHub : il ajoute un dossier au-dessus, et l'archive n'est alors pas reconnue comme un skill.
2. Vérifiez que l'exécution de code est activée dans les paramètres, rubrique Capacités : les skills en ont besoin. Sur un forfait Team ou Enterprise, c'est un administrateur qui l'active pour l'organisation.
3. Dans Personnaliser, puis Skills (selon les versions, Plugins), choisissez Ajouter, puis Importer, et sélectionnez `catch-up.zip`.

## Compatibilité

| | Claude Code | Claude Desktop, claude.ai |
|---|---|---|
| Point de reprise en français, dans un artefact mis à jour | ✅ | ✅ |
| Relecture du transcript complet, même après compaction | ✅ | ❌ (contexte de la conversation seulement) |
| Vérification git et des liens | ✅ | ❌ (pas d'accès au dépôt local) |

La relecture du transcript utilise `jq` ; sans `jq`, Claude se rabat sur une recherche avec `grep`. L'artefact nécessite les outils d'artefacts de Claude : s'ils ne sont pas disponibles, le point de reprise est rédigé dans la conversation.

## Publier une version

1. Mettez à jour `version` dans [`.claude-plugin/plugin.json`](.claude-plugin/plugin.json) et [`.claude-plugin/marketplace.json`](.claude-plugin/marketplace.json) : c'est ce numéro qui déclenche la mise à jour du plugin chez les utilisateurs.
2. Créez et publiez une release GitHub (tag `vX.Y.Z`, branche `main`). Pas besoin d'y joindre de fichier : l'action [`release-zip.yml`](.github/workflows/release-zip.yml) construit `catch-up.zip` depuis le tag et le joint à la release en une à deux minutes. Pour compléter une release déjà publiée, lancez l'action à la main depuis l'onglet Actions en indiquant son tag.
