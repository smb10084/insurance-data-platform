"""Run the data pipeline once, or keep watching the bronze zone (minimal human intervention).

    python manage.py run_pipeline                         # one run (cron / Azure WebJob / Data Factory activity)
    python manage.py run_pipeline --watch 300             # poll every 5 minutes
    python manage.py run_pipeline --force-retrain         # refit even if no input changed (audit / demo)
"""
import time
from django.core.management.base import BaseCommand
from riskengine import pipeline


class Command(BaseCommand):
    help = "Detect new source files, validate, conform, check drift, re-train and register a candidate model."

    def add_arguments(self, p):
        p.add_argument("--trigger", default="SCHEDULE")
        p.add_argument("--user", default="scheduler")
        p.add_argument("--force-retrain", action="store_true")
        p.add_argument("--watch", type=int, default=0, help="poll interval in seconds (0 = run once)")

    def handle(self, *a, **o):
        while True:
            r = pipeline.run(trigger=o["trigger"], user=o["user"], force_retrain=o["force_retrain"])
            self.stdout.write(f"run {r.id}: {r.status} - {r.summary}")
            for s in r.steps:
                self.stdout.write(f"  {s['step']:<28} {s['status']:<8} {s['seconds']:>6}s  {str(s['detail'])[:150]}")
            if not o["watch"]:
                break
            time.sleep(o["watch"])
