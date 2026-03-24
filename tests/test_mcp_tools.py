import pytest
import inspect
from server import mcp, search_snippets

def test_search_snippets_tool_registered():
    """search_snippets should be registered as MCP tool"""
    # The tool should be importable from server module
    assert search_snippets is not None
    # It should have a name attribute (FastMCP FunctionTool)
    assert hasattr(search_snippets, 'name')
    assert search_snippets.name == 'search_snippets'

def test_search_snippets_tool_has_correct_signature():
    """Tool should accept query, max_chars, limit parameters"""
    # FastMCP wraps functions in FunctionTool objects
    # We can check the underlying function is callable
    assert hasattr(search_snippets, 'fn')
    assert callable(search_snippets.fn)

    # Check function signature
    sig = inspect.signature(search_snippets.fn)
    params = list(sig.parameters.keys())
    assert 'query' in params
    assert 'max_chars' in params
    assert 'limit' in params
