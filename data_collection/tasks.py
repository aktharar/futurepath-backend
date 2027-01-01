import logging
from datetime import timedelta

from celery import shared_task
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from kombu.exceptions import OperationalError

from .collectors import CollectionError, PolicyBlocked, collect_source
from .models import DataSource, MonitoringJob
from .services import enqueue_source_monitoring


logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, name="data_collection.monitor_source")
def monitor_source(self, job_id):
    with transaction.atomic():
        job = (
            MonitoringJob.objects.select_for_update()
            .select_related("source")
            .get(pk=job_id)
        )
        if job.status not in {MonitoringJob.Status.QUEUED, MonitoringJob.Status.RUNNING}:
            return {"status": job.status, "job_id": job.pk}
        if not job.source.is_active or not job.source.permitted:
            job.status = MonitoringJob.Status.BLOCKED
            job.error_summary = "Source is inactive or lacks confirmed permission."
            job.finished_at = timezone.now()
            job.save(update_fields=("status", "error_summary", "finished_at"))
            return {"status": job.status, "job_id": job.pk}
        job.status = MonitoringJob.Status.RUNNING
        job.started_at = job.started_at or timezone.now()
        job.save(update_fields=("status", "started_at"))

    try:
        metrics = collect_source(job)
    except PolicyBlocked as exc:
        job.status = MonitoringJob.Status.BLOCKED
        job.error_summary = str(exc)
        job.finished_at = timezone.now()
        job.save(update_fields=("status", "error_summary", "finished_at"))
        logger.warning("Education monitoring job %s blocked: %s", job.pk, exc)
    except CollectionError as exc:
        job.error_summary = str(exc)
        if self.request.retries < self.max_retries:
            job.status = MonitoringJob.Status.QUEUED
            job.finished_at = None
            job.save(update_fields=("status", "error_summary", "finished_at"))
            raise self.retry(exc=exc, countdown=min(300 * (2 ** self.request.retries), 3600))
        job.status = MonitoringJob.Status.FAILED
        job.finished_at = timezone.now()
        job.save(update_fields=("status", "error_summary", "finished_at"))
        logger.exception("Education monitoring job %s failed after retries", job.pk)
        raise
    else:
        job.status = MonitoringJob.Status.SUCCEEDED
        job.pages_visited = metrics["pages_visited"]
        job.documents_collected = metrics["documents_collected"]
        job.candidates_created = metrics["candidates_created"]
        job.error_summary = ""
        job.finished_at = timezone.now()
        job.save(update_fields=(
            "status",
            "pages_visited",
            "documents_collected",
            "candidates_created",
            "error_summary",
            "finished_at",
        ))
    finally:
        if job.status == MonitoringJob.Status.RUNNING:
            job.status = MonitoringJob.Status.FAILED
            job.error_summary = "Unexpected worker error; see the Celery worker log."
            job.finished_at = timezone.now()
            job.save(update_fields=("status", "error_summary", "finished_at"))
            logger.error("Education monitoring job %s left running unexpectedly", job.pk)
        update_fields = {"last_checked_at": timezone.now()}
        if job.status == MonitoringJob.Status.SUCCEEDED:
            update_fields["last_success_at"] = timezone.now()
        DataSource.objects.filter(pk=job.source_id).update(**update_fields)

    return {"status": job.status, "job_id": job.pk}


@shared_task(name="data_collection.dispatch_due_sources")
def dispatch_due_sources():
    now = timezone.now()
    queued = failed = 0
    sources = DataSource.objects.filter(
        is_active=True,
        permitted=True,
        permission_confirmed_at__isnull=False,
    )
    for source in sources.iterator():
        due_at = now - timedelta(hours=source.interval_hours)
        if source.last_checked_at and source.last_checked_at > due_at:
            continue
        try:
            job = enqueue_source_monitoring(source.pk)
        except OperationalError:
            failed += 1
            logger.exception("Could not queue monitoring for data source %s", source.pk)
        except ValidationError:
            failed += 1
            logger.exception("Data source %s was not eligible for monitoring", source.pk)
        else:
            if job.status == MonitoringJob.Status.QUEUED:
                queued += 1
    return {"queued": queued, "failed": failed}
