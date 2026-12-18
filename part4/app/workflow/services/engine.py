"""A small workflow engine: process instances, human tasks routed to role queues, and an audit trail.

The BPMN models in docs/ define the processes; this module executes them. Each transition is checked against the
allowed transitions of its process, so the database can never hold an instance in an impossible state.
"""
from datetime import datetime, timedelta
from django.db import transaction
from workflow.models import WorkflowInstance, WorkflowTask, WorkflowEvent

TRANSITIONS = {
    "QUOTE_TO_POLICY": {
        "QUOTED": {"ACCEPTED", "EXPIRED", "DECLINED"},
        "ACCEPTED": {"APPLIED", "EXPIRED", "WITHDRAWN"},
        "APPLIED": {"UW_REVIEW", "APPROVED"},
        "UW_REVIEW": {"APPROVED", "DECLINED"},
        "APPROVED": {"BINDER_ISSUED"},
        "BINDER_ISSUED": {"BINDER_SIGNED", "EXPIRED"},
        "BINDER_SIGNED": {"PAID"},
        "PAID": {"ISSUED"},
    },
    "RATE_REVISION": {
        "PROPOSED": {"APPROVED", "REJECTED"},
        "APPROVED": {"IN_FORCE"},
    },
    "DATA_REFRESH": {"BLOCKED": {"RESOLVED"}},
    "TEXT_MODEL": {"PROPOSED": {"APPROVED", "REJECTED"}},
}
FINAL = {"ISSUED", "EXPIRED", "DECLINED", "WITHDRAWN", "REJECTED", "IN_FORCE", "RESOLVED"}
FINAL_BY_PROCESS = {"TEXT_MODEL": {"APPROVED"}}


class WorkflowError(Exception):
    pass


def start(process, business_key, state, actor, **context):
    inst = WorkflowInstance.objects.create(process=process, business_key=business_key, state=state, started_by=actor, context=context)
    WorkflowEvent.objects.create(instance=inst, actor=actor, event="START", to_state=state, detail=context)
    return inst


def move(inst, to_state, actor, event=None, **detail):
    allowed = TRANSITIONS[inst.process].get(inst.state, set())
    if to_state not in allowed:
        raise WorkflowError(f"{inst.process} {inst.business_key}: {inst.state} -> {to_state} is not an allowed transition")
    WorkflowEvent.objects.create(instance=inst, actor=actor, event=event or to_state, from_state=inst.state, to_state=to_state, detail=detail)
    inst.state = to_state
    if to_state in FINAL or to_state in FINAL_BY_PROCESS.get(inst.process, ()):
        inst.ended_at = datetime.now()
    inst.save(update_fields=["state", "ended_at"])
    return inst


def log(inst, actor, event, **detail):
    WorkflowEvent.objects.create(instance=inst, actor=actor, event=event, from_state=inst.state, to_state=inst.state, detail=detail)


def add_task(inst, activity, role, link="", note="", due_days=2):
    return WorkflowTask.objects.create(instance=inst, activity=activity, role=role, link=link, note=note,
                                       due_at=datetime.now() + timedelta(days=due_days))


def complete_tasks(inst, activity, user, outcome, note=""):
    n = (WorkflowTask.objects.filter(instance=inst, activity=activity, status="OPEN")
         .update(status="DONE", assignee=user, completed_at=datetime.now(), outcome=outcome, note=note))
    return n


def cancel_open_tasks(inst, reason):
    WorkflowTask.objects.filter(instance=inst, status="OPEN").update(status="CANCELLED", completed_at=datetime.now(), note=reason)


atomic = transaction.atomic
