"""Synchronisation en tâche de fond (django-tasks) : la requête HTTP rend la main tout de suite."""

from __future__ import annotations

from django.tasks import task

from .models import SyncRun
from .scodoc.sync import execute_run


@task()
def run_sync(run_uuid: str) -> str:
    run = SyncRun.objects.select_related("connector__department").get(uuid=run_uuid)
    if run.status != SyncRun.Status.RUNNING:
        return run.status  # déjà terminée ou marquée interrompue
    return execute_run(run).status
