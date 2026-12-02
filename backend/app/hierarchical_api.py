"""Local-only, opt-in supervisor lab endpoints. No production authentication."""
import uuid
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.config import get_settings
from app.hierarchical_supervisor import (HIERARCHICAL_AVAILABLE, start_supervisor,
                                          read_supervisor, resume_supervisor, retry_supervisor)

router = APIRouter(prefix='/api/v1/supervisor', tags=['Hierarchical supervisor (local demo)'])


class SupervisorRequest(BaseModel):
    prompt: str = Field(min_length=8, max_length=2500)
    requested_task: Literal['auto', 'buyer', 'seller_campaign', 'business_ops'] = 'auto'
    full_name: str = Field(default='Synthetic Buyer', min_length=2, max_length=100)
    email: str = Field(default='synthetic-buyer@example.test', min_length=5, max_length=255)
    listing_ref: str = Field(default='', max_length=30)
    audience: Literal['buyer', 'seller'] = 'seller'
    channel: Literal['social', 'campaign', 'video_script', 'email', 'listing'] = 'campaign'
    thread_id: uuid.UUID | None = None


class SupervisorReview(BaseModel):
    decision: Literal['approve', 'reject']


@router.get('/capabilities')
def capabilities():
    return {'hierarchical_langgraph_available': HIERARCHICAL_AVAILABLE,
            'checkpointing': 'local_sqlite_file' if HIERARCHICAL_AVAILABLE else 'unavailable',
            'human_approval': 'durable_interrupt', 'external_delivery': False,
            'production_user_auth': False,
            'react_specialists_enabled': get_settings().react_specialists_enabled,
            'react_agents': ['Property Research', 'Executive Assistant']}


@router.post('/run')
def run_supervisor(body: SupervisorRequest, db: Session = Depends(get_db)):
    return start_supervisor(db, body.model_dump())


@router.get('/threads/{thread_id}')
def supervisor_thread(thread_id: uuid.UUID, db: Session = Depends(get_db)):
    return read_supervisor(db, thread_id)


@router.post('/threads/{thread_id}/review')
def review_supervisor(thread_id: uuid.UUID, body: SupervisorReview,
                      db: Session = Depends(get_db)):
    return resume_supervisor(db, thread_id, body.decision)


@router.post('/threads/{thread_id}/retry')
def retry_supervisor_thread(thread_id: uuid.UUID, db: Session = Depends(get_db)):
    return retry_supervisor(db, thread_id)
