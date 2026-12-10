---
name: cymbal-compliance-redline-loop
version: 1.0.0
description: Run Cymbal Coffee Roasters' human-in-the-loop SOP redline workflow ("Who gets the answers vs. Who has to sign it off") for packaging, compostable pods, and equipment standards.
---

# Cymbal Compliance Redline & Sign-Off Loop

Use this skill in the Compliance Workbench MCP App (`Default Assistant`) when triaging flagged SOP clauses (`CSOP-3510`, `CSOP-3030`, `CSOP-3010`, `CSOP-3549`, `CGMP-2135`).

## Governance Rules
1. **Triage First:** Call `list_review_queue` or `analyze_regulatory_impact` to surface cross-document conflicts (such as `CSOP-3510-4.4` EU+ compostable pod rules vs. `CSOP-0000-2.2`).
2. **Propose Before Committing:** Always call `propose_clause_edit` to stage a deterministic rewrite and display it in the Workbench Editor.
3. **Human Sign-Off Required:** Never call `commit_clause_revision` without explicit human confirmation in the session.
