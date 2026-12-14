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

```bash
cp -r catch-up ~/.claude/skills/        # pour tous vos projets
# ou
cp -r catch-up <projet>/.claude/skills/ # pour un seul projet
```

Puis, dans la session à reprendre, lancez `/catch-up` ou dites « on en est où ? ».
