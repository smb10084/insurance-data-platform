"""Operational tables of the data-driven module (pipeline runs, drift, explanations)."""
from django.db import models
from core import models as core

DO = models.DO_NOTHING


class PipelineRun(models.Model):
    """One execution of the ingest -> validate -> conform -> features -> drift -> retrain -> register pipeline."""
    trigger = models.CharField(max_length=12)                 # SCHEDULE / FILE_ARRIVAL / MANUAL
    started_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=12, default="RUNNING")   # RUNNING / NO_CHANGE / BLOCKED / CANDIDATE / REJECTED / FAILED
    started_by = models.CharField(max_length=40)
    steps = models.JSONField(default=list)                    # [{step, status, seconds, detail}]
    new_assets = models.JSONField(default=list)
    candidate = models.ForeignKey(core.ModelVersion, DO, db_column="CandidateModelID", null=True, blank=True)
    summary = models.TextField(blank=True)

    class Meta:
        db_table = "PipelineRun"
        ordering = ["-id"]


class DriftResult(models.Model):
    """Population Stability Index of each model input: training snapshot vs the newly arrived data."""
    run = models.ForeignKey(PipelineRun, models.CASCADE, related_name="drift")
    measure = models.ForeignKey(core.Measure, DO, db_column="MeasureCode")
    baseline_mean = models.DecimalField(max_digits=12, decimal_places=4)
    current_mean = models.DecimalField(max_digits=12, decimal_places=4)
    changed_counties = models.IntegerField()
    psi = models.DecimalField(max_digits=8, decimal_places=4)
    status = models.CharField(max_length=8)                    # STABLE / SHIFT / DRIFT

    class Meta:
        db_table = "DriftResult"
        constraints = [models.UniqueConstraint(fields=["run", "measure"], name="ak_drift_run_measure")]


class CountyFactorDriver(models.Model):
    """Explanation of a county rate factor: contribution of each input (linear decomposition of the ridge models)."""
    model = models.ForeignKey(core.ModelVersion, DO, db_column="ModelID")
    county = models.ForeignKey(core.GeoCounty, DO, db_column="CountyFIPS")
    measure = models.ForeignKey(core.Measure, DO, db_column="MeasureCode")
    contribution = models.DecimalField(max_digits=8, decimal_places=5)    # share of the factor, in factor units
    county_value = models.DecimalField(max_digits=12, decimal_places=4)
    peer_mean = models.DecimalField(max_digits=12, decimal_places=4)
    rank = models.PositiveSmallIntegerField()

    class Meta:
        db_table = "CountyFactorDriver"
        constraints = [models.UniqueConstraint(fields=["model", "county", "measure"], name="ak_driver")]
        indexes = [models.Index(fields=["model", "county", "rank"], name="ix_driver_lookup")]
