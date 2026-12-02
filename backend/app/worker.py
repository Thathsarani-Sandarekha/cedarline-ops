"""Opt-in foreground local agent worker. No cloud, SMS, or background promises.

Use `python -m app.worker --once` or `python -m app.worker --loop`.
Keep the terminal open for continuous monitoring.
"""
import argparse
import json
import time
from app.database import SessionLocal
from app.operations import run_due_jobs, schedule_local_operations


def tick():
    with SessionLocal() as db:
        schedule_local_operations(db)
        result = run_due_jobs(db)
    return result


def main():
    p = argparse.ArgumentParser(description='Local-only Cedarline operations worker')
    p.add_argument('--once', action='store_true', help='Schedule and process due work once, then exit')
    p.add_argument('--loop', action='store_true', help='Repeat locally while this terminal remains open')
    p.add_argument('--interval', type=int, default=60, help='Worker interval in seconds')
    args = p.parse_args()
    if not args.once and not args.loop:
        p.error('Choose --once or --loop')
    while True:
        results = tick()
        print(json.dumps({'executed': results, 'external_delivery': False}, default=str), flush=True)
        if args.once:
            return
        time.sleep(max(5, args.interval))


if __name__ == '__main__':
    main()
