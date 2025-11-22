"""Database models using SQLModel."""
from sqlmodel import SQLModel, Field, create_engine, Session
from typing import Optional, Dict, Any
from datetime import datetime
from enum import Enum
import json

from .config import settings


class IdeaStatus(str, Enum):
    """Status of an idea in the pipeline."""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class DraftStatus(str, Enum):
    """Status of a draft."""
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    SCHEDULED = "scheduled"
    PUBLISHED = "published"


class JobStatus(str, Enum):
    """Status of a scheduled job."""
    PENDING = "pending"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class Idea(SQLModel, table=True):
    """User ideas to be processed."""
    id: Optional[int] = Field(default=None, primary_key=True)
    chat_id: int = Field(index=True)
    text: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    status: IdeaStatus = Field(default=IdeaStatus.PENDING)


class SourceDoc(SQLModel, table=True):
    """Source documents fetched during research."""
    id: Optional[int] = Field(default=None, primary_key=True)
    idea_id: int = Field(foreign_key="idea.id", index=True)
    url: str
    title: Optional[str] = None
    snippet: Optional[str] = None
    content_path: Optional[str] = None
    fetched_at: datetime = Field(default_factory=datetime.utcnow)


class ResearchNote(SQLModel, table=True):
    """Research findings for each query."""
    id: Optional[int] = Field(default=None, primary_key=True)
    idea_id: int = Field(foreign_key="idea.id", index=True)
    query: str
    answer: str
    confidence: float = Field(default=0.8)
    citations_json: str = Field(default="[]")
    
    @property
    def citations(self) -> list:
        """Get citations as a list."""
        return json.loads(self.citations_json)
    
    @citations.setter
    def citations(self, value: list) -> None:
        """Set citations from a list."""
        self.citations_json = json.dumps(value)


class Draft(SQLModel, table=True):
    """Generated drafts of LinkedIn posts."""
    id: Optional[int] = Field(default=None, primary_key=True)
    idea_id: int = Field(foreign_key="idea.id", index=True)
    version: int = Field(default=1)
    text: str
    meta_json: str = Field(default="{}")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    status: DraftStatus = Field(default=DraftStatus.PENDING)
    
    @property
    def meta(self) -> Dict[str, Any]:
        """Get metadata as a dict."""
        return json.loads(self.meta_json)
    
    @meta.setter
    def meta(self, value: Dict[str, Any]) -> None:
        """Set metadata from a dict."""
        self.meta_json = json.dumps(value)


class Feedback(SQLModel, table=True):
    """User feedback on drafts."""
    id: Optional[int] = Field(default=None, primary_key=True)
    draft_id: int = Field(foreign_key="draft.id", index=True)
    text: str
    applied_at: Optional[datetime] = None
    diff: Optional[str] = None


class ScheduleJob(SQLModel, table=True):
    """Scheduled posting jobs."""
    id: Optional[int] = Field(default=None, primary_key=True)
    draft_id: int = Field(foreign_key="draft.id", index=True)
    run_at: datetime  # UTC
    tz: str = Field(default="Asia/Kolkata")
    status: JobStatus = Field(default=JobStatus.PENDING)
    external_post_id: Optional[str] = None


# Database setup
engine = create_engine(settings.database_url, connect_args={"check_same_thread": False})


def create_db_and_tables() -> None:
    """Create database tables."""
    SQLModel.metadata.create_all(engine)


def get_session() -> Session:
    """Get database session."""
    return Session(engine)