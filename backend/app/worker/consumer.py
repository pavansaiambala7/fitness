"""RabbitMQ consumer that turns activity.created events into coaching recommendations.

Run with:  python -m app.worker.consumer
"""

import asyncio
import json
import logging
import uuid
from enum import Enum
from typing import Any

import aio_pika
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal, init_db
from app.models.activity import Activity
from app.models.recommendation import Recommendation, RecommendationStatus
from app.models.user import User
from app.services.coaching_graph import ADVICE_LIST_FIELDS, ADVICE_TEXT_FIELDS, get_coaching_graph
from app.services.rag_service import rag_service

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s [worker] %(name)s: %(message)s")
logger = logging.getLogger("app.worker")

MAX_RETRIES = 3
REQUIRED_FIELDS = ("activity_id", "user_id", "activity_type", "duration_minutes", "calories_burned", "start_time")


class Outcome(str, Enum):
    ACK = "ack"  # done (success, duplicate, or permanently failed and recorded)
    REQUEUE = "requeue"  # transient failure, try again
    REJECT = "reject"  # unprocessable message -> dead-letter queue


def _find_or_create_pending(db: Session, activity: Activity) -> Recommendation:
    rec = db.scalar(select(Recommendation).where(Recommendation.activity_id == activity.id))
    if rec is not None:
        return rec
    rec = Recommendation(activity_id=activity.id, user_id=activity.user_id, status=RecommendationStatus.PENDING)
    db.add(rec)
    try:
        db.commit()
    except IntegrityError:  # another consumer created it concurrently
        db.rollback()
        rec = db.scalar(select(Recommendation).where(Recommendation.activity_id == activity.id))
        if rec is None:
            raise
    return rec


def _mark_failed(db: Session, activity: Activity, message: str) -> None:
    """Record a FAILED recommendation for an activity whose event can't be processed."""
    try:
        rec = _find_or_create_pending(db, activity)
        if rec.status != RecommendationStatus.READY:
            rec.status = RecommendationStatus.FAILED
            rec.error_message = message
            db.commit()
    except Exception:
        db.rollback()
        logger.exception("Could not record FAILED recommendation for activity %s", activity.id)


def _profile_dict(user: User | None) -> dict[str, Any]:
    if user is None:
        return {}
    return {
        "age": user.age,
        "weight_kg": user.weight_kg,
        "height_cm": user.height_cm,
        "daily_calorie_goal": user.daily_calorie_goal,
        "fitness_goal": user.fitness_goal,
    }


def _record_failure(activity_id: uuid.UUID, error: Exception) -> Outcome:
    """Increment the attempt counter in a fresh transaction and decide retry vs. give up."""
    message = f"{type(error).__name__}: {error}"[:2000]
    try:
        with SessionLocal() as db:
            rec = db.scalar(select(Recommendation).where(Recommendation.activity_id == activity_id))
            if rec is None:
                logger.error("No recommendation row to record failure for %s: %s", activity_id, message)
                return Outcome.REQUEUE
            rec.attempt_count += 1
            rec.error_message = message
            if rec.attempt_count >= MAX_RETRIES:
                rec.status = RecommendationStatus.FAILED
                db.commit()
                logger.error("Recommendation for %s FAILED after %d attempts: %s", activity_id, rec.attempt_count, message)
                return Outcome.ACK
            db.commit()
            logger.warning("Attempt %d/%d for %s failed: %s", rec.attempt_count, MAX_RETRIES, activity_id, message)
            return Outcome.REQUEUE
    except Exception:
        logger.exception("Could not record failure for activity %s", activity_id)
        return Outcome.REQUEUE


def process_activity_event(message_body: bytes | str) -> Outcome:
    # 1. Parse and validate the payload.
    try:
        payload = json.loads(message_body)
        missing = [f for f in REQUIRED_FIELDS if f not in payload]
        if missing:
            raise ValueError(f"missing fields {missing}")
        activity_id = uuid.UUID(payload["activity_id"])
    except (ValueError, TypeError) as exc:
        logger.error("Rejecting malformed event: %s", exc)
        return Outcome.REJECT

    try:
        with SessionLocal() as db:
            activity = db.get(Activity, activity_id)
            if activity is None:
                # The workout was deleted after it was logged: nothing to coach, nothing to show.
                logger.info("Activity %s no longer exists; dropping event", activity_id)
                return Outcome.ACK
            if activity.user_id != payload["user_id"]:
                logger.error("Event user does not own activity %s; rejecting event", activity_id)
                # Record the failure on the real owner's row so the workout doesn't show
                # "pending" forever; the owner can retry from the UI.
                _mark_failed(db, activity, "Rejected event: user does not own this activity")
                return Outcome.REJECT

            # 2. Idempotency: a finished recommendation is never regenerated.
            existing = db.scalar(select(Recommendation).where(Recommendation.activity_id == activity_id))
            if existing is not None and existing.status in (RecommendationStatus.READY, RecommendationStatus.FAILED):
                logger.info("Recommendation for %s already %s; skipping", activity_id, existing.status.value)
                return Outcome.ACK

            # 3. Find or create the PENDING row.
            rec = existing or _find_or_create_pending(db, activity)

            # 4. Load the owner's profile.
            user = db.scalar(select(User).where(User.keycloak_id == activity.user_id))

            # 5. Run the coaching pipeline. The stored activity row is the source of truth.
            state = {
                "activity": {
                    "activity_id": str(activity.id),
                    "activity_type": activity.type.value,
                    "duration_minutes": activity.duration_minutes,
                    "calories_burned": activity.calories_burned,
                    "start_time": activity.start_time.isoformat(),
                    "additional_metrics": activity.additional_metrics,
                },
                "user_profile": _profile_dict(user),
            }
            result = get_coaching_graph().invoke(state)
            advice = result["advice"]

            # 6. Persist and mark READY.
            for field in ADVICE_TEXT_FIELDS + ADVICE_LIST_FIELDS:
                setattr(rec, field, advice.get(field))
            rec.advice_source = result.get("advice_source")
            rec.profile_snapshot = state["user_profile"]
            rec.status = RecommendationStatus.READY
            rec.error_message = None
            db.commit()
            logger.info(
                "Recommendation for %s READY (source=%s, grounded=%s)",
                activity_id,
                result.get("advice_source"),
                result.get("grounding_ok"),
            )
            return Outcome.ACK
    except Exception as exc:
        # 7. Retry up to MAX_RETRIES, then record FAILED.
        logger.exception("Processing activity %s failed", activity_id)
        return _record_failure(activity_id, exc)


async def _on_message(message: aio_pika.abc.AbstractIncomingMessage) -> None:
    outcome = await asyncio.to_thread(process_activity_event, message.body)
    if outcome is Outcome.ACK:
        await message.ack()
    elif outcome is Outcome.REJECT:
        await message.reject(requeue=False)  # dead-lettered to activity.dlq
    else:
        await asyncio.sleep(2)  # brief back-off before the redelivery
        await message.nack(requeue=True)


async def main() -> None:
    logger.info("Initialising database schema")
    await asyncio.to_thread(init_db)

    logger.info("Preloading embedding model")
    await asyncio.to_thread(rag_service.embed, ["warmup"])
    get_coaching_graph()

    connection = await aio_pika.connect_robust(settings.rabbitmq_url)
    async with connection:
        channel = await connection.channel()
        await channel.set_qos(prefetch_count=1)

        exchange = await channel.declare_exchange(settings.rabbitmq_exchange, aio_pika.ExchangeType.TOPIC, durable=True)
        dlx = await channel.declare_exchange(settings.rabbitmq_dlx, aio_pika.ExchangeType.DIRECT, durable=True)

        dlq = await channel.declare_queue(settings.rabbitmq_dlq, durable=True)
        await dlq.bind(dlx, routing_key=settings.rabbitmq_dlq)

        queue = await channel.declare_queue(
            settings.rabbitmq_queue,
            durable=True,
            arguments={
                "x-dead-letter-exchange": settings.rabbitmq_dlx,
                "x-dead-letter-routing-key": settings.rabbitmq_dlq,
            },
        )
        await queue.bind(exchange, routing_key=settings.rabbitmq_routing_key)

        await queue.consume(_on_message)
        logger.info("Worker consuming from %s (routing key %s)", settings.rabbitmq_queue, settings.rabbitmq_routing_key)
        await asyncio.Future()  # run until the process is stopped


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Worker stopped")
