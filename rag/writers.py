"""Content writers and generators using OpenAI."""
from langchain_openai import ChatOpenAI
from langchain.schema import HumanMessage, SystemMessage
from typing import List, Dict, Optional
import json

from app.config import settings
from app.models import get_session, Draft, ResearchNote
from app.telemetry import get_logger
from .prompts import QUERY_GENERATOR, RESEARCHER, SYNTHESIS, POST_WRITER, POST_EDITOR

logger = get_logger(__name__)


class QueryGenerator:
    """Generates research queries from user ideas."""
    
    def __init__(self):
        self.llm = ChatOpenAI(
            openai_api_key=settings.openai_api_key,
            model_name=settings.generation_model,
            temperature=settings.temperature,
            max_tokens=settings.max_tokens
        )
    
    def generate_queries(self, idea: str) -> List[Dict]:
        """Generate 4 research queries from an idea."""
        try:
            messages = [
                SystemMessage(content="""You are an expert deep researcher. Generate exactly 4 research queries.

CRITICAL: Return ONLY a valid JSON array. No markdown, no code blocks, no explanations.

Format:
[
  {"purpose": "Understanding X", "query": "search terms", "must_cover": ["point1", "point2"], "ideal_sources": ["source1", "source2"]},
  {"purpose": "Examples of X", "query": "search terms", "must_cover": ["point1", "point2"], "ideal_sources": ["source1", "source2"]},
  {"purpose": "Challenges with X", "query": "search terms", "must_cover": ["point1", "point2"], "ideal_sources": ["source1", "source2"]},
  {"purpose": "Trends in X", "query": "search terms", "must_cover": ["point1", "point2"], "ideal_sources": ["source1", "source2"]}
]"""),
                HumanMessage(content=QUERY_GENERATOR.format(idea=idea))
            ]
            
            # Call OpenAI and log the full response
            logger.info("Calling OpenAI for query generation", idea=idea[:50])
            response = self.llm.invoke(messages)
            
            # Log the complete response object
            logger.info("OpenAI response received", 
                       response_type=type(response).__name__,
                       has_content=hasattr(response, 'content'))
            
            # Handle response content - it should be a string from ChatOpenAI
            content = response.content if isinstance(response.content, str) else str(response.content)
            content = content.strip()
            
            # Log the FULL content (not just first 200 chars)
            logger.info("Full OpenAI response content", 
                       content=content,
                       content_length=len(content))
            
            # Log first and last 100 chars for debugging
            logger.info("Response preview",
                       first_100=content[:100],
                       last_100=content[-100:] if len(content) > 100 else content)
            
            # Try multiple parsing approaches
            queries = []
            
            # Method 1: Parse line by line for JSON objects
            logger.info("Attempting Method 1: Line-by-line parsing")
            for line in content.split('\n'):
                line = line.strip()
                if line.startswith('{') and line.endswith('}'):
                    try:
                        query_obj = json.loads(line)
                        if isinstance(query_obj, dict) and 'query' in query_obj:
                            queries.append(query_obj)
                            logger.info("Successfully parsed line", query=query_obj.get('purpose', 'unknown'))
                    except json.JSONDecodeError as e:
                        logger.warning("Failed to parse line", line=line[:100], error=str(e))
                        continue
            
            logger.info("Method 1 result", queries_found=len(queries))
            
            # Method 2: If no queries found, try parsing as complete JSON array
            if not queries:
                logger.info("Attempting Method 2: JSON array parsing")
                try:
                    # Look for JSON array in the response
                    import re
                    json_match = re.search(r'\[.*\]', content, re.DOTALL)
                    if json_match:
                        array_content = json_match.group()
                        logger.info("Found JSON array", array_preview=array_content[:200])
                        queries = json.loads(array_content)
                        logger.info("Successfully parsed JSON array", queries_found=len(queries))
                    else:
                        logger.warning("No JSON array pattern found in content")
                except json.JSONDecodeError as e:
                    logger.error("Failed to parse JSON array", error=str(e))
                    pass
            
            # Method 3: Fallback - create simple queries from the idea
            if not queries:
                logger.warning("Falling back to simple query generation", idea=idea[:50])
                queries = [
                    {
                        "purpose": "Understanding the concept",
                        "query": f"Give an elaborate view on the following : {idea}",
                        "must_cover": ["elaborate the idea", "explain benefits", "current state"],
                        "ideal_sources": ["business articles", "research papers"]
                    },
                    {
                        "purpose": "Finding real examples",
                        "query": f"Give some real examples on the following : {idea}",
                        "must_cover": ["success stories", "implementations techniques", "impact or results"],
                        "ideal_sources": ["case studies", "company reports"]
                    },
                    {
                        "purpose": "Identifying challenges",
                        "query": f"Identify any challenges, risks, problems in the following : {idea} ",
                        "must_cover": ["challenges or limitations", "risks and mitigation measures", "failures stories"],
                        "ideal_sources": ["online articles", "expert opinions", "blogs"]
                    },
                    {
                        "purpose": "Market insights",
                        "query": f"Any trends, insights, new ideas on the following : {idea}",
                        "must_cover": ["trends", "statistics", "growth"],
                        "ideal_sources": ["market research", "industry reports","online articles"]
                    }
                ]
            
            logger.info("Queries generated", idea=idea[:50], queries_count=len(queries))
            return queries[:4]  # Ensure we only return 4 queries
            
        except Exception as e:
            # Log the full exception details
            import traceback
            logger.error("Query generation failed", 
                        idea=idea[:50], 
                        error=str(e),
                        error_type=type(e).__name__,
                        traceback=traceback.format_exc())
            # Emergency fallback
            return [
                {
                    "purpose": "Research the concept",
                    "query": f"Elaborate the following : {idea} ",
                    "must_cover": ["explain in details", "benefits"],
                    "ideal_sources": ["articles", "blogs", "research papers"]
                }
            ]


class Researcher:
    """Analyzes sources and extracts insights."""
    
    def __init__(self):
        self.llm = ChatOpenAI(
            openai_api_key=settings.openai_api_key,
            model_name=settings.generation_model,
            temperature=settings.temperature,
            max_tokens=settings.max_tokens
        )
    
    def analyze_sources(self, query_obj: Dict, sources: List[Dict]) -> Optional[str]:
        """Analyze sources for a research query."""
        if not sources:
            return None
        
        try:
            # Format sources for the prompt
            sources_text = ""
            for i, source in enumerate(sources, 1):
                sources_text += f"\n--- Source {i}: {source['title']} ---\n"
                sources_text += f"URL: {source['url']}\n"
                sources_text += f"Content: {source['content']}\n"
            
            messages = [
                SystemMessage(content="You are a meticulous research analyst."),
                HumanMessage(content=RESEARCHER.format(
                    query=query_obj.get("query", ""),
                    purpose=query_obj.get("purpose", ""),
                    must_cover=", ".join(query_obj.get("must_cover", [])),
                    sources=sources_text
                ))
            ]
            
            response = self.llm.invoke(messages)
            analysis = response.content.strip()
            
            logger.info("Sources analyzed", 
                       query=query_obj.get("query", "")[:50], 
                       sources_count=len(sources))
            return analysis
            
        except Exception as e:
            logger.error("Source analysis failed", 
                        query=query_obj.get("query", "")[:50], 
                        error=str(e))
            return None


class Synthesizer:
    """Synthesizes research into a content brief."""
    
    def __init__(self):
        self.llm = ChatOpenAI(
            openai_api_key=settings.openai_api_key,
            model_name=settings.generation_model,
            temperature=settings.temperature,
            max_tokens=settings.max_tokens
        )
    
    def create_brief(self, idea_id: int) -> Optional[str]:
        """Create a content brief from all research notes."""
        try:
            with get_session() as session:
                # Get all research notes for this idea
                notes = session.query(ResearchNote).filter(
                    ResearchNote.idea_id == idea_id
                ).all()
                
                if not notes:
                    logger.warning("No research notes found", idea_id=idea_id)
                    return None
                
                # Format research findings
                research_text = ""
                for note in notes:
                    research_text += f"\n--- {note.query} ---\n"
                    research_text += f"{note.answer}\n"
                
                messages = [
                    SystemMessage(content="You are a content strategist."),
                    HumanMessage(content=SYNTHESIS.format(research_notes=research_text))
                ]
                
                response = self.llm.invoke(messages)
                brief = response.content.strip()
                
                logger.info("Content brief created", idea_id=idea_id)
                return brief
                
        except Exception as e:
            logger.error("Brief creation failed", idea_id=idea_id, error=str(e))
            return None


class PostWriter:
    """Writes LinkedIn posts from content briefs."""
    
    def __init__(self):
        self.llm = ChatOpenAI(
            openai_api_key=settings.openai_api_key,
            model_name=settings.generation_model,
            temperature=settings.temperature,
            max_tokens=settings.max_tokens
        )
    
    def write_post(self, brief: str, idea_id: int) -> Optional[Draft]:
        """Write a LinkedIn post from a content brief."""
        try:
            messages = [
                SystemMessage(content="You are a LinkedIn content creator. Write engaging, concise posts that provide value to professionals. Use short sentences, bullet points, and a friendly tone. Ensure the post is easy to read and encourages interaction. Keep it under 2000 characters."),
                HumanMessage(content=POST_WRITER.format(brief=brief))
            ]
            
            response = self.llm.invoke(messages)
            post_text = response.content.strip()
            
            # Ensure character limit
            if len(post_text) > settings.max_post_chars:
                post_text = post_text[:settings.max_post_chars-3] + "..."
            
            # Save draft to database
            with get_session() as session:
                draft = Draft(
                    idea_id=idea_id,
                    text=post_text,
                    version=1
                )
                session.add(draft)
                session.commit()
                session.refresh(draft)
                
                logger.info("LinkedIn post written", 
                           idea_id=idea_id, 
                           draft_id=draft.id,
                           char_count=len(post_text))
                return draft
                
        except Exception as e:
            logger.error("Post writing failed", idea_id=idea_id, error=str(e))
            return None


class PostEditor:
    """Edits posts based on user feedback."""
    
    def __init__(self):
        self.llm = ChatOpenAI(
            openai_api_key=settings.openai_api_key,
            model_name=settings.generation_model,
            temperature=settings.temperature,
            max_tokens=settings.max_tokens
        )
    
    def edit_post(self, draft_id: int, feedback: str) -> Optional[Draft]:
        """Edit a post based on feedback."""
        try:
            with get_session() as session:
                # Get the current draft
                draft = session.get(Draft, draft_id)
                if not draft:
                    logger.error("Draft not found", draft_id=draft_id)
                    return None
                
                # Get research context for fact-checking
                notes = session.query(ResearchNote).filter(
                    ResearchNote.idea_id == draft.idea_id
                ).all()
                
                research_context = ""
                for note in notes:
                    research_context += f"- {note.answer}\n"
                
                messages = [
                    SystemMessage(content="You are an expert editor."),
                    HumanMessage(content=POST_EDITOR.format(
                        original_post=draft.text,
                        feedback=feedback,
                        research_context=research_context
                    ))
                ]
                
                response = self.llm.invoke(messages)
                revised_text = response.content.strip()
                
                # Ensure character limit
                if len(revised_text) > settings.max_post_chars:
                    revised_text = revised_text[:settings.max_post_chars-3] + "..."
                
                # Create new draft version
                new_version = draft.version + 1
                new_draft = Draft(
                    idea_id=draft.idea_id,
                    text=revised_text,
                    version=new_version
                )
                session.add(new_draft)
                session.commit()
                session.refresh(new_draft)
                
                logger.info("Post revised", 
                           original_draft_id=draft_id,
                           new_draft_id=new_draft.id,
                           version=new_version)
                return new_draft
                
        except Exception as e:
            logger.error("Post editing failed", draft_id=draft_id, error=str(e))
            return None


# Convenience function for applying revisions
async def apply_revision(draft_id: int, feedback: str) -> Optional[Draft]:
    """Apply revision feedback to a draft."""
    editor = PostEditor()
    return editor.edit_post(draft_id, feedback)