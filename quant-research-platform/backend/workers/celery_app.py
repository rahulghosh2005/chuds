"""
Celery application configuration and setup.
"""
import logging
from celery import Celery
from app.config import settings

logger = logging.getLogger(__name__)

# Create Celery instance
celery_app = Celery(
    'quant_research_platform',
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=[
        'workers.data_tasks',
        'workers.training_tasks',
        'workers.backtest_tasks'
    ]
)

# Celery configuration
celery_app.conf.update(
    # Serialization
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    
    # Timezone
    timezone='UTC',
    enable_utc=True,
    
    # Task tracking
    task_track_started=True,
    task_send_sent_event=True,
    
    # Task routing
    task_default_queue='default',
    task_default_exchange='default',
    task_default_routing_key='default',
    
    # Task time limits
    task_time_limit=3600 * 24,  # 24 hours max per task
    task_soft_time_limit=3600 * 23,  # Soft limit: 23 hours
    
    # Result expiration
    result_expires=3600 * 24 * 7,  # Results expire after 7 days
    
    # Worker settings
    worker_prefetch_multiplier=1,
    worker_max_tasks_per_child=1000,
    
    # Retry settings
    task_acks_late=True,
    worker_disable_rate_limits=False,
    
    # Auto-discover tasks from these modules
    imports=(
        'workers.data_tasks',
        'workers.training_tasks',
        'workers.backtest_tasks'
    )
)

logger.info("Celery app configured")
logger.info(f"Broker: {settings.celery_broker_url}")
logger.info(f"Backend: {settings.celery_result_backend}")
