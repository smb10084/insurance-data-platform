"""Nightly housekeeping: expire quotes and binders past their validity (timer events in the BPMN model)."""
from datetime import date
from django.core.management.base import BaseCommand
from workflow.models import Binder
from workflow.services import quoting, engine


class Command(BaseCommand):
    def handle(self, *a, **k):
        n = quoting.expire_quotes()
        b = 0
        for x in Binder.objects.filter(status="ISSUED", valid_until__lt=date.today()).select_related("application__quote__request__workflow"):
            x.status = "EXPIRED"; x.save(update_fields=["status"])
            engine.move(x.application.quote.request.workflow, "EXPIRED", "scheduler", reason="binder not signed in time")
            b += 1
        self.stdout.write(f"expired {n} quotes and {b} binders")
