"""Recommendation and knowledge-base (RAG) endpoints."""

import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import get_current_user, get_current_user_id, require_admin
from app.config import settings
from app.database import get_db
from app.models.activity import Activity
from app.models.knowledge import KnowledgeChunk
from app.models.recommendation import Recommendation, RecommendationStatus
from app.schemas.recommendation import (
    ChunkResponse,
    RagQueryRequest,
    RagQueryResponse,
    RagStatsResponse,
    RecommendationResponse,
    ReindexResponse,
)
from app.services.coaching_queue import queue_regeneration
from app.services.rag_service import rag_service

router = APIRouter(prefix="/api/recommendations", tags=["recommendations"])


# A PENDING recommendation updated more recently than this is still being worked on.
REGENERATE_COOLDOWN = timedelta(minutes=2)


def _to_response(rec: Recommendation, activity: Activity) -> RecommendationResponse:
    response = RecommendationResponse.model_validate(rec)
    response.activity_type = getattr(activity.type, "value", activity.type)
    response.activity_duration_minutes = activity.duration_minutes
    response.activity_calories_burned = activity.calories_burned
    response.activity_start_time = activity.start_time
    return response


def _get_owned_activity(db: Session, activity_id: uuid.UUID, user_id: str) -> Activity:
    activity = db.get(Activity, activity_id)
    if activity is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Activity not found")
    if activity.user_id != user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only access your own activities")
    return activity


@router.get("/user/{user_id}", response_model=list[RecommendationResponse])
def get_user_recommendations(
    user_id: str,
    current_user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> list[RecommendationResponse]:
    if user_id != current_user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only access your own recommendations")
    stmt = (
        select(Recommendation, Activity)
        .join(Activity, Activity.id == Recommendation.activity_id)
        .where(Recommendation.user_id == current_user_id, Activity.user_id == current_user_id)
        .order_by(Recommendation.created_at.desc())
    )
    return [_to_response(rec, activity) for rec, activity in db.execute(stmt)]


@router.get("/activity/{activity_id}", response_model=RecommendationResponse)
def get_activity_recommendation(
    activity_id: uuid.UUID,
    current_user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> RecommendationResponse:
    activity = _get_owned_activity(db, activity_id, current_user_id)
    rec = db.scalar(
        select(Recommendation).where(
            Recommendation.activity_id == activity_id,
            Recommendation.user_id == current_user_id,
        )
    )
    if rec is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recommendation not generated yet")
    return _to_response(rec, activity)


@router.post("/activity/{activity_id}/regenerate", response_model=RecommendationResponse)
def regenerate_activity_recommendation(
    activity_id: uuid.UUID,
    current_user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> RecommendationResponse:
    """Retry failed coaching, or regenerate stale/generic advice, for one owned activity.

    Also recovers a workout that never got a recommendation row (e.g. its event was dead-lettered).
    """
    activity = _get_owned_activity(db, activity_id, current_user_id)
    rec = db.scalar(select(Recommendation).where(Recommendation.activity_id == activity_id))
    if rec is not None and rec.status == RecommendationStatus.PENDING:
        updated = rec.updated_at or rec.created_at
        if updated and datetime.now(timezone.utc) - updated < REGENERATE_COOLDOWN:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Coaching for this workout is already being generated",
            )
    rec = queue_regeneration(db, activity, reason="manual")
    db.commit()
    db.refresh(rec)
    return _to_response(rec, activity)


# ---------------------------------------------------------------------------
# Knowledge base (shared, non-personal content; requires an authenticated user)
# ---------------------------------------------------------------------------


@router.get("/rag/chunks", response_model=list[ChunkResponse])
def list_chunks(
    _claims: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ChunkResponse]:
    stmt = select(KnowledgeChunk).order_by(KnowledgeChunk.source, KnowledgeChunk.chunk_index)
    return [ChunkResponse.model_validate(chunk) for chunk in db.scalars(stmt)]


@router.post("/rag/query", response_model=RagQueryResponse)
async def query_knowledge(
    body: RagQueryRequest,
    _claims: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RagQueryResponse:
    results = await run_in_threadpool(rag_service.query, db, body.query, body.max_results, body.min_score)
    return RagQueryResponse(query=body.query, results=results, total_results=len(results))


@router.post("/rag/reindex", response_model=ReindexResponse)
async def reindex_knowledge(
    _claims: dict = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ReindexResponse:
    files, chunks = await run_in_threadpool(rag_service.reindex, db, settings.knowledge_base_path)
    return ReindexResponse(chunks_indexed=chunks, files_indexed=files)


@router.get("/rag/stats", response_model=RagStatsResponse)
def knowledge_stats(
    _claims: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RagStatsResponse:
    return rag_service.get_stats(db)
