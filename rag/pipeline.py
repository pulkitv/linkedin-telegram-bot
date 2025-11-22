"""Main RAG pipeline orchestrating the research and content generation."""
import asyncio
from typing import Optional

from app.models import get_session, Idea, SourceDoc, ResearchNote, IdeaStatus
from app.telemetry import get_logger
from .loaders import ContentFetcher
from .embedder import EmbeddingManager
from .writers import QueryGenerator, Researcher, Synthesizer, PostWriter

logger = get_logger(__name__)


async def run_pipeline(idea_id: int) -> bool:
    """Run the complete RAG pipeline for an idea."""
    try:
        logger.info("Starting RAG pipeline", idea_id=idea_id)
        
        # Get the idea from database
        with get_session() as session:
            idea = session.get(Idea, idea_id)
            if not idea:
                logger.error("Idea not found", idea_id=idea_id)
                return False
            
            idea_text = idea.text
        
        # Initialize components
        query_generator = QueryGenerator()
        content_fetcher = ContentFetcher()
        embedding_manager = EmbeddingManager()
        researcher = Researcher()
        synthesizer = Synthesizer()
        post_writer = PostWriter()
        
        # Step 1: Generate research queries
        logger.info("Generating research queries", idea_id=idea_id)
        queries = query_generator.generate_queries(idea_text)
        
        if not queries:
            logger.error("No queries generated", idea_id=idea_id)
            return False
        
        logger.info("Research queries generated", idea_id=idea_id, query_count=len(queries))
        
        # Step 2: Research each query
        all_sources = []
        
        for i, query_obj in enumerate(queries):
            logger.info("Processing query", 
                       idea_id=idea_id, 
                       query_index=i+1, 
                       query=query_obj.get("query", "")[:50])
            
            # Fetch sources for this query
            sources = content_fetcher.fetch_research_sources(
                query_obj.get("query", ""),
                max_sources=3  # 3 sources per query = 12 total max
            )
            
            if sources:
                all_sources.extend(sources)
                
                # Store source documents in database
                with get_session() as session:
                    for source in sources:
                        source_doc = SourceDoc(
                            idea_id=idea_id,
                            url=source["url"],
                            title=source["title"],
                            snippet=source["snippet"]
                        )
                        session.add(source_doc)
                    session.commit()
                
                # Analyze sources using AI
                analysis = researcher.analyze_sources(query_obj, sources)
                
                if analysis:
                    # Store research note
                    with get_session() as session:
                        research_note = ResearchNote(
                            idea_id=idea_id,
                            query=query_obj.get("query", ""),
                            answer=analysis,
                            confidence=0.8,
                            citations=[]  # Citations are embedded in the analysis text
                        )
                        session.add(research_note)
                        session.commit()
                        
                        logger.info("Research note created", 
                                   idea_id=idea_id, 
                                   query=query_obj.get("query", "")[:50])
            
            # Small delay between queries to be respectful to APIs
            await asyncio.sleep(1)
        
        # Step 3: Add all sources to vector index
        if all_sources:
            logger.info("Adding sources to vector index", 
                       idea_id=idea_id, 
                       total_sources=len(all_sources))
            embedding_manager.add_sources_to_index(all_sources, idea_id)
        
        # Step 4: Synthesize research into content brief
        logger.info("Creating content brief", idea_id=idea_id)
        brief = synthesizer.create_brief(idea_id)
        
        if not brief:
            logger.error("Failed to create content brief", idea_id=idea_id)
            return False
        
        # Step 5: Write LinkedIn post
        logger.info("Writing LinkedIn post", idea_id=idea_id)
        draft = post_writer.write_post(brief, idea_id)
        
        if not draft:
            logger.error("Failed to write LinkedIn post", idea_id=idea_id)
            return False
        
        # Mark idea as completed
        with get_session() as session:
            idea = session.get(Idea, idea_id)
            if idea:
                idea.status = IdeaStatus.COMPLETED
                session.add(idea)
                session.commit()
        
        logger.info("RAG pipeline completed successfully", 
                   idea_id=idea_id, 
                   draft_id=draft.id,
                   total_sources=len(all_sources))
        
        return True
        
    except Exception as e:
        logger.error("RAG pipeline failed", idea_id=idea_id, error=str(e))
        
        # Mark idea as failed
        with get_session() as session:
            idea = session.get(Idea, idea_id)
            if idea:
                idea.status = IdeaStatus.FAILED
                session.add(idea)
                session.commit()
        
        return False


async def get_research_context(idea_id: int) -> str:
    """Get formatted research context for an idea."""
    try:
        with get_session() as session:
            notes = session.query(ResearchNote).filter(
                ResearchNote.idea_id == idea_id
            ).all()
            
            if not notes:
                return ""
            
            context = "Research Context:\n\n"
            for note in notes:
                context += f"Query: {note.query}\n"
                context += f"Findings: {note.answer}\n\n"
            
            return context
            
    except Exception as e:
        logger.error("Failed to get research context", idea_id=idea_id, error=str(e))
        return ""