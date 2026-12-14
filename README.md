# catch-up

Skill Claude Code qui sert à reprendre une session longue dont on a perdu le fil. Il produit un point de reprise **en français** qui couvre :

1. l'objet de la session : la demande initiale, le problème, le périmètre et ses évolutions ;
2. l'état d'avancement, vérifié dans git ;
3. les décisions validées par l'utilisateur ;
4. les décisions prises par Claude sans validation, à valider ou corriger ;
5. ce qui reste en suspens ;
6. les points d'attention : sécurité, actions irréversibles, travail non poussé, etc. ;
7. la prochaine étape.

Le script `scripts/session_timeline.py` relit le transcript brut de la session (`~/.claude/projects/…/<session-id>.jsonl`). La demande initiale reste ainsi exacte même après une compaction du contexte.

## Installation

```bash
cp -r catch-up ~/.claude/skills/        # pour tous vos projets
# ou
cp -r catch-up <projet>/.claude/skills/ # pour un seul projet
```

Puis, dans la session à reprendre, lancez `/catch-up` ou dites « on en est où ? ».
