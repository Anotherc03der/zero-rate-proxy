# Contributing

## Configs

Run `python3 scripts/validate.py` before committing (CI runs it on every
push). Placeholder values are intentional — never commit live
credentials, relay hostnames, keys, or phone formats.

## Detection artifacts

Follow the Sigma field conventions — every rule in `detection/sigma/`
requires: `title, id (UUID), status, description, references, author,
date, logsource, detection, falsepositives, level, tags`.

- Status ladder: `experimental` → `test` → `stable`
- Tags: MITRE ATT&CK (`attack.tNNNN`) — proxy techniques live under
  T1090.002 / T1572
- Filenames: `lowercase_snake_case.yml`
- Every rule ships a `falsepositives:` list — if you can't name its
  false positives, it isn't finished

Detection-evasion reports are welcome contributions (see SECURITY.md).
