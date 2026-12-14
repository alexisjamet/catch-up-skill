# Changelog

Chaque version est taguée `vX.Y.Z` ; le même numéro est la `version` de `.claude-plugin/plugin.json`, et c'est lui qui fait recevoir la mise à jour aux utilisateurs du plugin. Les versions suivent le [versionnage sémantique](https://semver.org/lang/fr/) : majeure pour une rupture, mineure pour un ajout, correctif sinon.

## 1.2.0 — 2026-12-14

### Modifié

- Le point de reprise est publié dans un artefact propre à la session, mis à jour à chaque nouvel appel : ce qui ne bouge plus (demande initiale, décisions validées) n'est pas recalculé, et l'utilisateur garde un seul lien. Dans la conversation, Claude ne donne que le lien, une phrase de synthèse et la première action.
- Le skill tient en un seul `SKILL.md`, sans script Python : le transcript est relu avec `jq`, et le tri des liens suit des critères écrits.

### Ajouté

- Le dépôt est un plugin et une marketplace Claude Code : `claude plugin install catch-up --marketplace alexisjamet/catch-up-skill`.

## 1.1.0 — 2026-12-14

### Corrigé

- Le filtre des liens est plus strict : l'inventaire des livrables ne contient plus de faux liens (données de test, documentation, formulaires GitHub). Des tests de régression l'accompagnent.

### Ajouté

- `catch-up.zip` est joint à chaque release, pour Claude Desktop et claude.ai.

## 1.0.0 — 2026-12-14

- Première version : un point de reprise court, numéroté et en français pour une session longue (objet, avancement vérifié dans git, liens pour tester et relire, décisions validées, décisions prises par Claude sans validation, points d'attention), terminé par la liste des actions à mener.
