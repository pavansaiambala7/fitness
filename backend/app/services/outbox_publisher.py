"""Transactional-outbox relay: publishes committed OutboxEvents to RabbitMQ.

Delivery is at-least-once (an event can be re-sent if the process dies between publishing
and marking it published); the worker is idempotent per activity_id to absorb duplicates.
"""

import asyncio
import logging
import uuid

import aio_pika
from sqlalchemy import select, update

from app.config import Settings
from app.database import SessionLocal
from app.models.outbox import OutboxEvent

logger = logging.getLogger(__name__)

BATCH_SIZE = 100


def _fetch_unpublished(limit: int) -> list[tuple[uuid.UUID, str, str]]:
    with SessionLocal() as db:
        rows = db.execute(
            select(OutboxEvent.id, OutboxEvent.event_type, OutboxEvent.payload)
            .where(OutboxEvent.published.is_(False))
            .order_by(OutboxEvent.created_at)
            .limit(limit)
        ).all()
    return [tuple(row) for row in rows]


def _mark_published(event_id: uuid.UUID) -> None:
    with SessionLocal() as db:
        db.execute(update(OutboxEvent).where(OutboxEvent.id == event_id).values(published=True))
        db.commit()


async def outbox_relay_loop(settings: Settings) -> None:
    connection: aio_pika.abc.AbstractRobustConnection | None = None
    exchange: aio_pika.abc.AbstractExchange | None = None

    while True:
        try:
            if connection is None or connection.is_closed:
                connection = await aio_pika.connect_robust(settings.rabbitmq_url)
                channel = await connection.channel(publisher_confirms=True)
                exchange = await channel.declare_exchange(
                    settings.rabbitmq_exchange, aio_pika.ExchangeType.TOPIC, durable=True
                )
                logger.info("Outbox relay connected to RabbitMQ")

            events = await asyncio.to_thread(_fetch_unpublished, BATCH_SIZE)
            for event_id, event_type, payload in events:
                await exchange.publish(
                    aio_pika.Message(
                        body=payload.encode("utf-8"),
                        content_type="application/json",
                        delivery_mode=aio_pika.DeliveryMode.PERSISTENT,  # == 2
                        message_id=str(event_id),
                        type=event_type,
                    ),
                    routing_key=settings.rabbitmq_routing_key,
                )
                await asyncio.to_thread(_mark_published, event_id)
                logger.info("Published outbox event %s (%s)", event_id, event_type)
        except asyncio.CancelledError:
            break
        except Exception as exc:  # keep relaying across broker/database outages
            logger.error("Outbox relay error: %s: %s", type(exc).__name__, exc)
            if connection is not None and not connection.is_closed:
                try:
                    await connection.close()
                except Exception:
                    pass
            connection, exchange = None, None

        try:
            await asyncio.sleep(settings.outbox_poll_interval_seconds)
        except asyncio.CancelledError:
            break

    if connection is not None and not connection.is_closed:
        await connection.close()
    logger.info("Outbox relay stopped")
