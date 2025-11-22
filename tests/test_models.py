"""Test configuration and models."""
import pytest
from sqlmodel import Session, create_engine
from app.models import SQLModel, Idea, Draft, ResearchNote
from app.config import Settings


@pytest.fixture
def test_settings():
    """Test configuration."""
    return Settings(
        telegram_bot_token="test_token",
        openai_api_key="test_key",
        serpapi_api_key="test_key",
        database_url="sqlite:///:memory:",
        storage_path="./test_storage",
        index_path="./test_storage/index"
    )


@pytest.fixture
def test_engine(test_settings):
    """Test database engine."""
    engine = create_engine(test_settings.database_url)
    SQLModel.metadata.create_all(engine)
    return engine


@pytest.fixture
def test_session(test_engine):
    """Test database session."""
    with Session(test_engine) as session:
        yield session


def test_idea_creation(test_session):
    """Test creating an idea."""
    idea = Idea(chat_id=123, text="Test AI startup idea")
    test_session.add(idea)
    test_session.commit()
    
    assert idea.id is not None
    assert idea.text == "Test AI startup idea"
    assert idea.chat_id == 123


def test_draft_creation(test_session):
    """Test creating a draft."""
    # Create idea first
    idea = Idea(chat_id=123, text="Test idea")
    test_session.add(idea)
    test_session.commit()
    
    # Create draft
    draft = Draft(
        idea_id=idea.id,
        text="This is a test LinkedIn post about AI.",
        version=1
    )
    test_session.add(draft)
    test_session.commit()
    
    assert draft.id is not None
    assert draft.text == "This is a test LinkedIn post about AI."
    assert draft.version == 1


def test_research_note_creation(test_session):
    """Test creating a research note."""
    # Create idea first
    idea = Idea(chat_id=123, text="Test idea")
    test_session.add(idea)
    test_session.commit()
    
    # Create research note
    note = ResearchNote(
        idea_id=idea.id,
        query="AI startup trends 2024",
        answer="AI startups are focusing on enterprise solutions...",
        confidence=0.8,
        citations=["https://example.com/ai-trends"]
    )
    test_session.add(note)
    test_session.commit()
    
    assert note.id is not None
    assert note.query == "AI startup trends 2024"
    assert note.confidence == 0.8
    assert len(note.citations) == 1