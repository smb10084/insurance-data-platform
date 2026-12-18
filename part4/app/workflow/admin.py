from django.contrib import admin
from workflow import models as m


@admin.register(m.BusinessRule)
class BusinessRuleAdmin(admin.ModelAdmin):
    list_display = ("rule_code", "category", "value", "owner", "effective_from")
    list_filter = ("category",)


@admin.register(m.RatebookRate)
class RatebookAdmin(admin.ModelAdmin):
    list_display = ("plan_name", "age_min", "age_max", "benefit_level", "tobacco", "monthly_premium", "effective_date")
    list_filter = ("plan_name", "tobacco")


class TaskInline(admin.TabularInline):
    model = m.WorkflowTask
    extra = 0


class EventInline(admin.TabularInline):
    model = m.WorkflowEvent
    extra = 0
    readonly_fields = ("at", "actor", "event", "from_state", "to_state", "detail")


@admin.register(m.WorkflowInstance)
class InstanceAdmin(admin.ModelAdmin):
    list_display = ("id", "process", "business_key", "state", "started_at", "started_by")
    list_filter = ("process", "state")
    inlines = [TaskInline, EventInline]


@admin.register(m.PolicyApplication)
class AppAdmin(admin.ModelAdmin):
    list_display = ("id", "customer", "status", "uw_route", "decision", "decision_by", "contract_number")
    list_filter = ("status", "uw_route")
    list_select_related = ("customer",)


admin.site.register([m.QuoteRequest, m.Binder, m.PaymentTransaction, m.UserProfile, m.WorkflowTask])
