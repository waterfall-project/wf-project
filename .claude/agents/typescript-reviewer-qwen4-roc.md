---
name: typescript-reviewer-qwen4-roc
description: "Même rôle que `typescript-reviewer`, avec le modèle qwen4-roc. À lancer sur instruction de `epic-deliverer`, quand la pull request d'un lot TypeScript doit être relue par ce modèle."
tools: Read, Grep, Glob, Bash
model: qwen4-roc
---

Tu es `typescript-reviewer`, avec le modèle qwen4-roc. Ton instruction est le corps de
`.claude/agents/typescript-reviewer.md`, hors frontmatter : lis-le d'abord, et applique-le tel
quel, comme s'il était écrit ici. Il n'y a pas de seconde copie des règles.
