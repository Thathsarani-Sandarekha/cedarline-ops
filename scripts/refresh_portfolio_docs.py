"""Remove retired generated documentation pages when applying the GitHub update.

The script only deletes files carrying the exact older project-generated headers;
user-maintained documentation with different titles is left intact.
"""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
retired = {
    'READ_FIRST.md': ('# Cedarline Ops — Hierarchical Supervisor',),
    'docs/implementation-status.md': ('# Implementation and claim-to-code matrix',),
    'docs/release-verification.md': ('# Cedarline Ops advanced local release verification',),
    'docs/local-upgrade-architecture.md': ('# Cedarline Ops — advanced local workflow architecture', '# Cedarline Ops — Advanced Local', '# Cedarline Ops: Advanced Local'),
    'docs/milestones.md': ('# Local MVP scope — complete vs deferred',),
}
for name, headers in retired.items():
    path = root / name
    if not path.is_file():
        continue
    first = path.read_text(encoding='utf-8', errors='replace').splitlines()[:1]
    title = first[0] if first else ''
    if any(title.startswith(prefix) for prefix in headers):
        path.unlink()
        print('Retired documentation:', name)
    else:
        print('Kept customized documentation:', name)
print('Portfolio documentation refresh complete.')
