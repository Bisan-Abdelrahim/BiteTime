from celery import shared_task


@shared_task
def diagnostic_task():
    return "BiteTime background task executed successfully."