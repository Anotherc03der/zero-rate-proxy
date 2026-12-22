# Security Policy

## Scope

This repository is security research: analysis of metering-classification
weaknesses plus defensive detection artifacts. It intentionally ships no
live credentials or infrastructure.

## Reporting

If you find a flaw in the detection logic (bypasses of the published
rules are especially interesting — they refine the model), please open
an issue marked `[detection-bypass]` or contact the maintainer via the
GitHub profile. Detection-evasion reports are treated as research
contributions and credited in the changelog unless you prefer anonymity.

## What is *not* a vulnerability here

- The classification weakness itself — it is the subject of the research,
  not a defect in this code.
- Missing sanitization in reference configs that are explicitly labeled
  non-deployable.
