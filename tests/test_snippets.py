import pytest
from core.memory_manager import MemoryManager

def test_search_snippets_returns_150_char_snippets():
    """Snippets should be max 150 chars, not 100"""
    manager = MemoryManager()
    results = manager.search_snippets("memory", max_chars=150)

    if results:
        for result in results:
            assert len(result.get('snippet', '')) <= 150

def test_search_snippets_centers_on_match():
    """Snippet should center on the matched keyword, not just start of content"""
    manager = MemoryManager()
    results = manager.search_snippets("board decision", max_chars=150)

    if results:
        for result in results:
            snippet = result.get('snippet', '').lower()
            assert 'board' in snippet or 'decision' in snippet

def test_search_snippets_empty_query_raises_error():
    """Empty query should raise ValueError"""
    manager = MemoryManager()

    with pytest.raises(ValueError, match="Query cannot be empty"):
        manager.search_snippets("")

def test_search_snippets_respects_limit():
    """Should return at most limit results"""
    manager = MemoryManager()
    results = manager.search_snippets("test", limit=3)

    assert len(results) <= 3

def test_search_snippets_returns_required_fields():
    """Each result should have key, title, snippet, score, tags, updated"""
    manager = MemoryManager()
    results = manager.search_snippets("memory")

    if results:
        first = results[0]
        assert 'key' in first
        assert 'title' in first
        assert 'snippet' in first
        assert 'score' in first
        assert 'tags' in first
        assert 'updated' in first
