#!/usr/bin/env python3
"""
ContextKeep V1.2 - MCP Server
Exposes memory tools to IDEs (VS Code, Cursor, etc.)
"""

import asyncio
import sys
import json
import os
import argparse
from fastmcp import FastMCP
from core.memory_manager import memory_manager

# Initialize FastMCP
mcp = FastMCP("context-keep")


@mcp.tool()
async def store_memory(key: str, content: str, tags: str = "", title: str = "") -> str:
    """
    Store a new memory or update an existing one.

    Args:
        key: Unique identifier for the memory (e.g., "project_notes", "meeting_2023-10-27")
        content: The actual content of the memory.
        tags: Comma-separated list of tags (optional).
        title: Human-readable title (optional).
    """
    print(f"DEBUG: store_memory called for key='{key}'")
    try:
        tag_list = [t.strip() for t in tags.split(",")] if tags else []

        # Add edit history for updates
        existing = memory_manager.retrieve_memory(key)
        
        # Create timestamp
        from datetime import datetime
        timestamp = datetime.now().astimezone().strftime('%Y-%m-%d %H:%M:%S %Z')
        
        # Append log to content
        # This matches the WebUI's logging format for consistency
        if existing:
            content = f"{content}\n\n---\n**{timestamp} | AI Update via MCP**"
        else:
            content = f"{content}\n\n---\n**{timestamp} | Created via MCP**"

        result = memory_manager.store_memory(key, content, tag_list, title)
        print(f"DEBUG: store_memory success for key='{key}'")
        return f"✅ Memory stored: '{result['title']}' (Key: {key}) ({result['chars']} chars)"
    except Exception as e:
        print(f"DEBUG: store_memory failed: {e}")
        raise


@mcp.tool()
async def retrieve_memory(key: str) -> str:
    """
    Retrieve a memory by its key.

    Args:
        key: The unique identifier of the memory.
    """
    print(f"DEBUG: retrieve_memory called for key='{key}'")
    try:
        result = memory_manager.retrieve_memory(key)
        if result:
            print(f"DEBUG: retrieve_memory found key='{key}'")
            return f"📦 Memory: {result.get('title', key)}\n🔑 Key: {result['key']}\n📅 Updated: {result['updated_at']}\n\n{result['content']}"
        print(f"DEBUG: retrieve_memory NOT found key='{key}'")
        return f"❌ Memory not found: '{key}'"
    except Exception as e:
        print(f"DEBUG: retrieve_memory failed: {e}")
        raise


@mcp.tool()
async def search_memories(query: str) -> str:
    """
    Search for memories by key, title, or content.

    Args:
        query: The search term.
    """
    print(f"DEBUG: search_memories called for query='{query}'")
    try:
        results = memory_manager.search_memories(query)
        if not results:
            print(f"DEBUG: search_memories found 0 results")
            return f"🔍 No memories found for '{query}'"

        print(f"DEBUG: search_memories found {len(results)} results")
        output = f"🔍 Found {len(results)} memories for '{query}':\n\n"
        for mem in results:
            title = mem.get("title", mem["key"])
            output += f"- **{title}** (Key: {mem['key']}) ({mem['updated_at'][:16]}): {mem['snippet']}\n"
        return output
    except Exception as e:
        print(f"DEBUG: search_memories failed: {e}")
        raise


@mcp.tool()
async def list_recent_memories() -> str:
    """List the 10 most recently updated memories."""
    print("DEBUG: list_recent_memories called")
    try:
        memories = memory_manager.list_memories()[:10]
        if not memories:
            print("DEBUG: list_recent_memories found 0 memories")
            return "📭 No memories found."

        print(f"DEBUG: list_recent_memories found {len(memories)} memories")
        output = "📚 Recent Memories:\n"
        for mem in memories:
            title = mem.get("title", mem["key"])
            output += f"- {title} (Key: {mem['key']}) - {mem['updated_at'][:16]}\n"
        return output
    except Exception as e:
        print(f"DEBUG: list_recent_memories failed: {e}")
        raise


@mcp.tool()
async def list_all_memories() -> str:
    """
    List ALL stored memories as a complete directory — keys, titles, tags, and last-updated timestamps.

    Use this as your FIRST step when you need to find a specific memory but are unsure of the
    exact key. Pick the correct key from this list, then call retrieve_memory(key) directly.
    This avoids unreliable fuzzy search and ensures accurate retrieval in one extra call.
    """
    print("DEBUG: list_all_memories called")
    try:
        memories = memory_manager.list_memories()
        if not memories:
            print("DEBUG: list_all_memories found 0 memories")
            return "📭 No memories stored yet."

        print(f"DEBUG: list_all_memories found {len(memories)} memories")
        output = f"📚 Memory Directory — {len(memories)} total memories:\n"
        output += "=" * 50 + "\n\n"
        for mem in memories:
            title = mem.get("title", mem["key"])
            tags = ", ".join(mem.get("tags", [])) if mem.get("tags") else "none"
            updated = mem.get("updated_at", "")[:16]
            output += f"🔑 Key:     {mem['key']}\n"
            output += f"   Title:   {title}\n"
            output += f"   Tags:    {tags}\n"
            output += f"   Updated: {updated}\n\n"
        return output
    except Exception as e:
        print(f"DEBUG: list_all_memories failed: {e}")
        raise


@mcp.tool()
async def search_snippets(
    query: str,
    max_chars: int = 150,
    limit: int = 10
) -> dict:
    """
    Search memories with 150-char snippet previews instead of full content.

    Returns key, title, snippet, score, tags, and timestamp.
    Use for discovery and topic research to reduce context usage by 90%+.

    Args:
        query: Search query (case-insensitive substring search)
        max_chars: Maximum snippet length (default: 150)
        limit: Maximum number of results (default: 10, max: 50)

    Returns:
        Dict with results array, total count, and query used

    Raises:
        ValueError: If query is empty

    Example:
        >>> search_snippets("board decision", max_chars=150, limit=5)
        {
            "results": [
                {
                    "key": "...",
                    "title": "...",
                    "snippet": "...Board decision converged on...",
                    "score": 3.0,
                    "tags": ["#board", "#decision"],
                    "updated": "2026-03-23T20:00:00Z"
                }
            ],
            "total": 5,
            "query": "board decision"
        }
    """
    print(f"DEBUG: search_snippets called for query='{query}', max_chars={max_chars}, limit={limit}")
    try:
        # Validate inputs
        if not query or not query.strip():
            raise ValueError("Query cannot be empty")

        if limit > 50:
            limit = 50
        if limit < 1:
            limit = 10
        if max_chars < 50:
            max_chars = 50
        if max_chars > 500:
            max_chars = 500

        # Search using MemoryManager
        results = memory_manager.search_snippets(
            query=query,
            max_chars=max_chars,
            limit=limit
        )

        print(f"DEBUG: search_snippets found {len(results)} results")
        return {
            "results": results,
            "total": len(results),
            "query": query
        }
    except Exception as e:
        print(f"DEBUG: search_snippets failed: {e}")
        # Return error in structured format
        return {
            "error": str(e),
            "query": query,
            "results": [],
            "total": 0
        }


@mcp.tool()
async def list_boards() -> str:
    """List all Kanban boards."""
    from core.task_manager import task_manager as tm
    boards = tm.list_boards()
    if not boards:
        return "No boards found."
    lines = [f"📋 {b['board_id']} — {b['name']} ({b['description']})" for b in boards]
    return "\n".join(lines)


@mcp.tool()
async def create_board(board_id: str, name: str, description: str = "") -> str:
    """Create a new Kanban board.

    Args:
        board_id: Unique slug for the board (e.g. 'freebeer', 'legalease').
        name: Human-readable board name.
        description: Optional description.
    """
    from core.task_manager import task_manager as tm
    board_id = board_id.strip().replace(" ", "_").lower()
    if tm.get_board(board_id):
        return f"❌ Board '{board_id}' already exists."
    board = tm.create_board(board_id=board_id, name=name, description=description)
    return f"✅ Board created: '{board['name']}' (ID: {board['board_id']})"


@mcp.tool()
async def list_tasks(board_id: str = "default") -> str:
    """List all tasks on a Kanban board.

    Args:
        board_id: Board to query (default: 'default').
    """
    from core.task_manager import task_manager as tm
    tasks = tm.get_all_tasks(board_id=board_id)
    if not tasks:
        return f"No tasks on board '{board_id}'."
    lines = [f"[{t['column'].upper()}] {t['title']} (id: {t['task_id']})" for t in tasks]
    return f"📋 {len(tasks)} tasks on '{board_id}':\n" + "\n".join(lines)


@mcp.tool()
async def create_kanban_task(
    title: str,
    board_id: str = "default",
    column: str = "ready",
    description: str = "",
) -> str:
    """Create a task on a Kanban board.

    Args:
        title: Task title.
        board_id: Target board ID (default: 'default').
        column: Initial column (default: 'ready').
        description: Optional task description.
    """
    from core.task_manager import task_manager as tm
    import uuid
    task_id = f"job_task_{board_id}_{uuid.uuid4().hex[:8]}"
    task = tm.create_task(task_id=task_id, title=title, column=column,
                          description=description, board_id=board_id)
    memory_manager.store_memory(task_id, description or title, [], title)
    return f"✅ Task created: '{task['title']}' in [{task['column']}] on board '{board_id}' (id: {task_id})"


@mcp.tool()
async def move_kanban_task(task_id: str, column: str) -> str:
    """Move a Kanban task to a different column.

    Args:
        task_id: The task's full ID (e.g. 'job_task_default_abc123').
        column: Target column ID (e.g. 'in_progress', 'done').
    """
    from core.task_manager import task_manager as tm
    task = tm.move_task(task_id, column)
    if task is None:
        return f"❌ Task '{task_id}' not found."
    return f"✅ Task '{task['title']}' moved to [{task['column']}]"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="ContextKeep V1.2 - MCP Server")
    parser.add_argument(
        "--transport",
        choices=["stdio", "sse"],
        default="stdio",
        help="Transport protocol (default: stdio)",
    )
    parser.add_argument(
        "--host", default="0.0.0.0", help="Host for SSE transport (default: 0.0.0.0)"
    )
    parser.add_argument(
        "--port", type=int, default=5100, help="Port for SSE transport (default: 5100)"
    )
    parser.add_argument(
        "--generate-config", action="store_true", help="Generate MCP configuration JSON"
    )

    args = parser.parse_args()

    if args.generate_config:
        config = {
            "mcpServers": {
                "context-keep": {
                    "command": "python",
                    "args": [os.path.abspath(__file__)],
                }
            }
        }
        print(json.dumps(config, indent=2))
    else:
        if args.transport == "sse":
            print(
                f"🚀 Starting MCP server with SSE transport on {args.host}:{args.port}"
            )
            mcp.run(transport="sse", host=args.host, port=args.port)
        else:
            print("🚀 Starting MCP server with stdio transport")
            mcp.run(transport="stdio")
