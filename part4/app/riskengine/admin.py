from django.contrib import admin
from riskengine.models import PipelineRun, DriftResult


@admin.register(PipelineRun)
class RunAdmin(admin.ModelAdmin):
    list_display = ("id", "trigger", "started_at", "status", "summary")


admin.site.register(DriftResult)
