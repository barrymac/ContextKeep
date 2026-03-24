import pytest
import time
import asyncio
from core.memory_manager import MemoryManager

def test_search_latency_under_100ms():
    """Search should complete in under 100ms (warm cache)"""
    manager = MemoryManager()
    # Warm up by doing one search to load directory cache
    manager.search_snippets("warmup")

    start = time.time()
    results = manager.search_snippets("memory")
    duration = (time.time() - start) * 1000  # Convert to ms

    assert duration < 100, f"Search took {duration}ms, expected <100ms"

def test_concurrent_searches():
    """Should handle 10 concurrent searches without errors"""
    async def run_searches():
        manager = MemoryManager()
        tasks = []
        for i in range(10):
            task = asyncio.to_thread(manager.search_snippets, f"test query {i}")
            tasks.append(task)

        results = await asyncio.gather(*tasks)
        assert len(results) == 10
        # Verify each result is a list
        for result in results:
            assert isinstance(result, list)

    asyncio.run(run_searches())

def test_snippet_length_consistency():
    """All snippets should respect max_chars parameter"""
    manager = MemoryManager()

    for max_chars in [100, 150, 200]:
        results = manager.search_snippets("test", max_chars=max_chars)

        for result in results:
            snippet_len = len(result.get('snippet', ''))
            # Allow for ellipsis (...) adding 3 chars
            assert snippet_len <= max_chars + 3, f"Snippet length {snippet_len} exceeds {max_chars} (allowing for ellipsis)"

def test_performance_with_high_limit():
    """Performance should be acceptable even with high limit"""
    manager = MemoryManager()

    start = time.time()
    results = manager.search_snippets("memory", limit=50)
    duration = (time.time() - start) * 1000

    # Should still be fast even returning more results
    assert duration < 200, f"High limit search took {duration}ms, expected <200ms"
    assert len(results) <= 50

def test_empty_query_performance():
    """Empty query should fail quickly"""
    manager = MemoryManager()

    start = time.time()
    try:
        manager.search_snippets("")
        assert False, "Should have raised ValueError"
    except ValueError:
        duration = (time.time() - start) * 1000
        # Should fail almost instantly
        assert duration < 10, f"Empty query validation took {duration}ms, expected <10ms"
