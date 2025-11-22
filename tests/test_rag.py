"""Test RAG pipeline components."""
import pytest
from unittest.mock import Mock, patch
from rag.writers import QueryGenerator, Researcher, Synthesizer


class TestQueryGenerator:
    """Test query generation."""
    
    @patch('rag.writers.ChatOpenAI')
    def test_generate_queries(self, mock_llm):
        """Test query generation from idea."""
        # Mock LLM response
        mock_response = Mock()
        mock_response.content = '''{"purpose": "Understanding", "query": "AI startup trends", "must_cover": ["market size"], "ideal_sources": ["reports"]}
{"purpose": "Examples", "query": "successful AI startups", "must_cover": ["case studies"], "ideal_sources": ["news"]}'''
        
        mock_llm_instance = Mock()
        mock_llm_instance.invoke.return_value = mock_response
        mock_llm.return_value = mock_llm_instance
        
        generator = QueryGenerator()
        queries = generator.generate_queries("AI startup trends")
        
        assert len(queries) == 2
        assert queries[0]["purpose"] == "Understanding"
        assert queries[1]["purpose"] == "Examples"


class TestResearcher:
    """Test research analysis."""
    
    @patch('rag.writers.ChatOpenAI')
    def test_analyze_sources(self, mock_llm):
        """Test source analysis."""
        # Mock LLM response
        mock_response = Mock()
        mock_response.content = "• AI startups raised $50B in 2024 [Source 1]\n• 70% focus on enterprise [Source 2]"
        
        mock_llm_instance = Mock()
        mock_llm_instance.invoke.return_value = mock_response
        mock_llm.return_value = mock_llm_instance
        
        researcher = Researcher()
        query_obj = {
            "query": "AI startup trends",
            "purpose": "Understanding current market",
            "must_cover": ["funding", "sectors"]
        }
        sources = [
            {"title": "AI Report 2024", "url": "https://example.com", "content": "AI funding reached record highs..."}
        ]
        
        analysis = researcher.analyze_sources(query_obj, sources)
        
        assert analysis is not None
        assert "AI startups raised $50B" in analysis


def test_content_fetcher():
    """Test content fetching (mock external APIs)."""
    from rag.loaders import ContentFetcher
    
    fetcher = ContentFetcher()
    
    # Test domain deduplication
    results = [
        {"url": "https://example.com/page1", "title": "Page 1"},
        {"url": "https://example.com/page2", "title": "Page 2"},
        {"url": "https://other.com/page1", "title": "Other Page"},
    ]
    
    filtered = fetcher.dedupe_domains(results, max_per_domain=1)
    
    assert len(filtered) == 2  # One from each domain
    domains = {result["url"].split("/")[2] for result in filtered}
    assert len(domains) == 2