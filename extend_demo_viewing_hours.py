"""Safely extend Cedarline's local synthetic weekend viewing availability.

Run from repository root: python extend_demo_viewing_hours.py
This is a source-only change; no database records are edited or deleted.
"""
from pathlib import Path
import shutil
import sys

root = Path(__file__).resolve().parent
source = root / 'backend' / 'app' / 'orchestration.py'
old = 'for hour in (10, 11, 12)'
new = 'for hour in (10, 11, 12, 13, 14, 15)'
if not source.is_file():
    raise SystemExit(f'Cannot find {source}. Place this script in the cedarline-ops project root.')
text = source.read_text(encoding='utf-8')
if text.count(new) == 2 and text.count(old) == 0:
    print('Weekend slots already extended; no changes needed.')
    sys.exit(0)
if text.count(old) != 2:
    raise SystemExit(f'Expected two weekend-hour expressions, found {text.count(old)}. Source layout differs; no changes made.')
backup = source.with_name('orchestration.before_hours_extension.py.bak')
if not backup.exists():
    shutil.copy2(source, backup)
source.write_text(text.replace(old, new), encoding='utf-8')
print('Extended Saturday and Sunday demo slots to 10 AM-3 PM Central Time.')
print(f'Source backup: {backup}')
print('Existing appointments and demo database were not modified.')
