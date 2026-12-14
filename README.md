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

Le skill est le dossier [`catch-up/`](catch-up/), qui contient `SKILL.md` et `scripts/`, au format standard des Agent Skills. Il est publié tout prêt dans chaque [release](https://github.com/alexisjamet/catch-up-skill/releases/latest) :

**[⬇️ Télécharger catch-up.zip (dernière version)](https://github.com/alexisjamet/catch-up-skill/releases/latest/download/catch-up.zip)**

L'archive contient le dossier `catch-up/` au premier niveau. N'utilisez pas le bouton « Download ZIP » de GitHub : il ajoute un dossier `catch-up-skill-main/` au-dessus, et l'archive n'est alors pas reconnue comme un skill.

### Claude Desktop et claude.ai

1. Téléchargez [catch-up.zip](https://github.com/alexisjamet/catch-up-skill/releases/latest/download/catch-up.zip).
2. Vérifiez que l'exécution de code est activée dans les paramètres, rubrique Capacités : les skills en ont besoin. Sur un forfait Team ou Enterprise, c'est un administrateur qui l'active pour l'organisation.
3. Dans Personnaliser, puis Skills (selon les versions, Plugins), choisissez Ajouter, puis Importer, et sélectionnez `catch-up.zip`.

### Claude Code

```bash
curl -fsSL -o /tmp/catch-up.zip https://github.com/alexisjamet/catch-up-skill/releases/latest/download/catch-up.zip
mkdir -p ~/.claude/skills && unzip -o /tmp/catch-up.zip -d ~/.claude/skills/              # pour tous vos projets
# ou, pour un seul projet (à commiter pour le partager avec l'équipe) :
mkdir -p <projet>/.claude/skills && unzip -o /tmp/catch-up.zip -d <projet>/.claude/skills/
```

Le skill est pris en compte dans la session en cours, sans redémarrage. S'il n'apparaît pas, lancez `/reload-skills`. Ensuite, tapez `/catch-up` ou dites « on en est où ? ».

### OpenCode

OpenCode lit aussi `~/.claude/skills/`, donc l'installation pour Claude Code suffit. Sinon, après avoir téléchargé l'archive avec la commande `curl` ci-dessus :

```bash
mkdir -p ~/.config/opencode/skills && unzip -o /tmp/catch-up.zip -d ~/.config/opencode/skills/
```

### Codex (OpenAI)

Dans Codex, demandez à l'installeur de skills intégré :

```text
$skill-installer installe https://github.com/alexisjamet/catch-up-skill/tree/main/catch-up
```

Ou, pour un seul projet, décompressez l'archive dans `.agents/skills/` à la racine du projet. Le skill est disponible au tour suivant ; invoquez-le avec `$catch-up` ou dites « on en est où ? ».

## Compatibilité

| | Claude Code | OpenCode, Codex | Claude Desktop, claude.ai |
|---|---|---|---|
| Point de reprise en français | ✅ | ✅ | ✅ |
| Relecture du transcript complet, même après compaction | ✅ | ❌ (contexte de la conversation seulement) | ❌ |
| Vérification git et des liens | ✅ | ✅ | ❌ (pas d'accès au dépôt local) |

Le script `session_timeline.py` ne lit que les transcripts de Claude Code. Dans les autres outils, le skill s'appuie sur ce qui reste dans le contexte de la conversation et le signale dans le point de reprise.

## Développement

Les tests de l'inventaire des liens se lancent depuis la racine du dépôt :

```bash
python3 -m unittest discover -s tests
```

### Publier une version

Créez et publiez une release GitHub (tag `vX.Y.Z`, branche `main`). Pas besoin d'y joindre de fichier : l'action [`release-zip.yml`](.github/workflows/release-zip.yml) lance les tests, construit `catch-up.zip` depuis le tag et le joint à la release en une à deux minutes. Pour compléter une release déjà publiée, lancez l'action à la main depuis l'onglet Actions en indiquant son tag.
