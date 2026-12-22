#!/usr/bin/env python3
"""Validate repo artifacts: JSON configs parse, Sigma rules carry the
mandatory schema fields, no live-secret-shaped strings are committed."""
import json, re, sys, glob

fail = []

# 1. JSON configs parse and carry no live-looking hosts/uuids
for f in glob.glob('**/*.json', recursive=True):
    try:
        json.load(open(f))
    except Exception as e:
        fail.append(f'{f}: invalid JSON: {e}')
for pat, why in [
    (r'[a-z0-9-]{20,}\.run\.app', 'live Cloud Run hostname'),
    (r'\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b', 'real UUID'),
    (r'-----BEGIN [A-Z ]*PRIVATE KEY-----', 'private key material'),
]:
    for f in glob.glob('**/*.*', recursive=True) + glob.glob('04-sys/*', recursive=True):
        if '.git' in f: continue
        try: t = open(f, errors='ignore').read()
        except Exception: continue
        # Sigma rule `id:` fields are spec-required UUIDs, not secrets —
        # exempt the declaration line so the invariant still catches real
        # live UUIDs (e.g. a committed VLESS uuid) anywhere else.
        if f.startswith('detection/sigma/') and f.endswith('.yml'):
            t = re.sub(r'^id:\s*\S+\s*$', '', t, flags=re.M)
        if re.search(pat, t):
            fail.append(f'{f}: contains {why}')

# 2. Sigma rules carry mandatory fields
REQ = {'title','id','status','description','references','author','date',
       'logsource','detection','falsepositives','level','tags'}
try:
    import yaml
    for f in glob.glob('detection/sigma/*.yml'):
        d = yaml.safe_load(open(f))
        missing = REQ - set(d)
        if missing: fail.append(f'{f}: missing fields {missing}')
except ImportError:
    print('note: pyyaml absent, sigma schema check skipped')

print('\n'.join(fail) if fail else 'all artifacts valid')
sys.exit(1 if fail else 0)
