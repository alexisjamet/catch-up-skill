# catch-up

Skill Claude Code qui sert à reprendre une session longue dont on a perdu le fil. Il produit un point de reprise **en français** qui couvre :

1. l'objet de la session : la demande initiale, le problème, le périmètre et ses évolutions ;
2. l'état d'avancement, vérifié dans git ;
3. les liens pour tester et relire : artefacts, interface déployée ou locale, PR, branche, fichiers produits, chacun vérifié ;
4. les décisions validées par l'utilisateur ;
5. les décisions prises par Claude sans validation, à valider ou corriger ;
6. les points d'attention : sécurité, actions irréversibles, travail non poussé, etc. ;
7. **ce que l'utilisateur doit faire maintenant** : une liste priorisée d'actions étiquetées [Décider], [Tester], [Relire], [Relancer] ou [Répondre], chacune avec le lien ou la commande exacte.

Le format est court et entièrement numéroté, pour qu'on puisse répondre par numéro (« OK pour 5.2 »).

Le script `scripts/session_timeline.py` relit le transcript brut de la session (`~/.claude/projects/…/<session-id>.jsonl`). La demande initiale reste ainsi exacte même après une compaction du contexte. Le script inventorie aussi les liens et les fichiers produits pendant la session (`--links-only` pour n'afficher que l'inventaire).

## Installation

Le skill est le dossier [`catch-up/`](catch-up/), qui contient `SKILL.md` et `scripts/`. Il suit le format standard des Agent Skills : il faut copier **ce dossier entier**, pas le dépôt. Commencez par récupérer le dépôt :

```bash
git clone https://github.com/alexisjamet/catch-up-skill.git
cd catch-up-skill
```

### Claude Code

```bash
mkdir -p ~/.claude/skills && cp -r catch-up ~/.claude/skills/   # pour tous vos projets
# ou, pour un seul projet (à commiter pour le partager avec l'équipe) :
mkdir -p <projet>/.claude/skills && cp -r catch-up <projet>/.claude/skills/
```

Le skill est pris en compte dans la session en cours, sans redémarrage. S'il n'apparaît pas, lancez `/reload-skills`. Ensuite, tapez `/catch-up` ou dites « on en est où ? ».

### Claude Desktop et claude.ai

1. Créez une archive dont le dossier `catch-up/` est le premier niveau :
   ```bash
   zip -r catch-up.zip catch-up/
   ```
   L'archive ZIP de GitHub (« Download ZIP ») ne convient pas : elle ajoute un dossier `catch-up-skill-main/` au-dessus.
2. Vérifiez que l'exécution de code est activée dans les paramètres, rubrique Capacités : les skills en ont besoin. Sur un forfait Team ou Enterprise, c'est un administrateur qui l'active pour l'organisation.
3. Dans Personnaliser, puis Skills (selon les versions, Plugins), choisissez Ajouter, puis Importer, et sélectionnez `catch-up.zip`.

### OpenCode

OpenCode lit aussi `~/.claude/skills/`, donc l'installation pour Claude Code suffit. Sinon :

```bash
mkdir -p ~/.config/opencode/skills && cp -r catch-up ~/.config/opencode/skills/
```

### Codex (OpenAI)

Dans Codex, demandez à l'installeur de skills intégré :

```text
$skill-installer installe https://github.com/alexisjamet/catch-up-skill/tree/main/catch-up
```

Ou, pour un seul projet, copiez le dossier dans `.agents/skills/` à la racine du projet. Le skill est disponible au tour suivant ; invoquez-le avec `$catch-up` ou dites « on en est où ? ».

## Compatibilité

| | Claude Code | OpenCode, Codex | Claude Desktop, claude.ai |
|---|---|---|---|
| Point de reprise en français | ✅ | ✅ | ✅ |
| Relecture du transcript complet, même après compaction | ✅ | ❌ (contexte de la conversation seulement) | ❌ |
| Vérification git et des liens | ✅ | ✅ | ❌ (pas d'accès au dépôt local) |

Le script `session_timeline.py` ne lit que les transcripts de Claude Code. Dans les autres outils, le skill s'appuie sur ce qui reste dans le contexte de la conversation et le signale dans le point de reprise.
