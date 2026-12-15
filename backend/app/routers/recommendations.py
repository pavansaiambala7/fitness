"""Recommendation and knowledge-base (RAG) endpoints."""

import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import get_current_user, get_current_user_id, require_admin
from app.config import settings
from app.database import get_db
from app.models.activity import Activity
from app.models.knowledge import KnowledgeChunk
from app.models.recommendation import Recommendation
from app.schemas.recommendation import (
    ChunkResponse,
    RagQueryRequest,
    RagQueryResponse,
    RagStatsResponse,
    RecommendationResponse,
    ReindexResponse,
)
from app.services.rag_service import rag_service

router = APIRouter(prefix="/api/recommendations", tags=["recommendations"])


def _to_response(rec: Recommendation, activity_type: Any) -> RecommendationResponse:
    response = RecommendationResponse.model_validate(rec)
    response.activity_type = getattr(activity_type, "value", activity_type)
    return response


@router.get("/user/{user_id}", response_model=list[RecommendationResponse])
def get_user_recommendations(
    user_id: str,
    current_user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> list[RecommendationResponse]:
    if user_id != current_user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only access your own recommendations")
    stmt = (
        select(Recommendation, Activity.type)
        .join(Activity, Activity.id == Recommendation.activity_id)
        .where(Recommendation.user_id == current_user_id, Activity.user_id == current_user_id)
        .order_by(Recommendation.created_at.desc())
    )
    return [_to_response(rec, activity_type) for rec, activity_type in db.execute(stmt)]


@router.get("/activity/{activity_id}", response_model=RecommendationResponse)
def get_activity_recommendation(
    activity_id: uuid.UUID,
    current_user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> RecommendationResponse:
    activity = db.get(Activity, activity_id)
    if activity is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Activity not found")
    if activity.user_id != current_user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only access your own activities")

    rec = db.scalar(
        select(Recommendation).where(
            Recommendation.activity_id == activity_id,
            Recommendation.user_id == current_user_id,
        )
    )
    if rec is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recommendation not generated yet")
    return _to_response(rec, activity.type)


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
