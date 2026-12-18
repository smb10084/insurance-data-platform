from django.urls import path
from workflow import views as v

urlpatterns = [
    path("", v.home, name="home"),
    path("quote/new/", v.quote_new, name="quote_new"),
    path("quote/<int:quote_id>/", v.quote_detail, name="quote_detail"),
    path("quote/<int:quote_id>/accept/", v.quote_accept, name="quote_accept"),
    path("quote/<int:quote_id>/apply/", v.apply, name="apply"),
    path("underwriting/", v.uw_queue, name="uw_queue"),
    path("underwriting/<int:app_id>/", v.uw_review, name="uw_review"),
    path("underwriting/text-model/<int:model_id>/", v.text_model, name="text_model"),
    path("ops/run-pipeline/", v.ops_run_pipeline, name="ops_run_pipeline"),
    path("binder/<str:number>/", v.binder, name="binder"),
    path("policy/<str:number>/", v.policy_detail, name="policy_detail"),
    path("actuary/", v.actuary, name="actuary"),
    path("actuary/model/<int:model_id>/", v.actuary_model, name="actuary_model"),
    path("steward/", v.steward, name="steward"),
    path("steward/run/", v.steward_run, name="steward_run"),
    path("steward/run/<int:run_id>/", v.steward_run_detail, name="steward_run_detail"),
    path("tasks/", v.tasks, name="tasks"),
    path("process/<int:inst_id>/", v.process, name="process"),
]
