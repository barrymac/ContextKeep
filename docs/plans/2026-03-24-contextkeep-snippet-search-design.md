# ContextKeep Snippet Search — Design Document

**Date:** 2026-03-24
**Author:** Claude Code (Sonnet)
**Status:** Approved
**Priority:** HIGH

---

## Executive Summary

Add a new `search_snippets()` MCP tool to ContextKeep that returns key + title + 150-char preview instead of full document content. This reduces context usage by 90-97% while maintaining search quality, enabling the three-tier retrieval architecture approved by the multi-agent board.

**Problem:** `search_memories()` returns 5,000-40,000 chars per search, causing massive context window bloat.

**Solution:** Snippet-first search returns ~500 chars per search. Agents retrieve full content only when needed.

**Impact:** 6+ agents can efficiently search shared Second Brain without exhausting context windows.

---

## Architecture

### Current Flow (Problem)

```
Agent → search_memories("memory distillation")
  → SQLite FTS5
  → 8 results × ~3,000 chars each
  → ~24,000 chars loaded into context
```

### New Flow (Solution)

```
Agent → search_snippets("memory distillation")
  → SQLite FTS5 + snippet extraction
  → 8 results × ~200 chars each
  → ~1,600 chars loaded into context

Agent scans snippets → identifies 2 relevant memories
  → retrieve_memory(key1)
  → retrieve_memory(key2)
  → Only full content for selected items
```

### Three-Tier Retrieval Architecture

| Tier | Method | Context Cost | Use Case |
|------|--------|-------------|----------|
| 1 — Discovery | `list_all_memories()` | ~100 chars | Pipeline coordination, "what exists" |
| 2 — Snippet | `search_snippets()` | ~500-1,000 chars | Topic research, finding relevant memories |
| 3 — Full | `retrieve_memory(key)` | Actual content | When you know exactly what you need |

---

## Components

### 1. New MCP Tool: `search_snippets()`

**Location:** ContextKeep MCP server tools definition

**Interface:**
```typescript
{
  name: "search_snippets",
  description: "Search memories with 150-char snippet previews instead of full content. Use for discovery and topic research. Returns key, title, snippet, score, tags, and timestamp.",
  parameters: {
    query: {
      type: "string",
      description: "Search query for FTS5 full-text search",
      required: true
    },
    limit: {
      type: "number",
      description: "Maximum number of results (default: 10, max: 50)",
      default: 10
    },
    minScore: {
      type: "number",
      description: "Minimum BM25 score threshold (default: 0.0)",
      default: 0.0
    }
  }
}
```

**Response Format:**
```json
{
  "results": [
    {
      "key": "claude_code_qmd_eval_20260323",
      "title": "Claude Code: Evaluate QMD Integration — Full Briefing",
      "snippet": "...Board decision converged on Three-Tier Retrieval Architecture... QMD snippet search → 150-char snippets, scored...",
      "score": 0.89,
      "tags": ["#qmd", "#evaluation", "#for-sonnet", "#urgent"],
      "updated": "2026-03-23T23:10:56Z"
    }
  ],
  "total": 8,
  "query": "memory distillation"
}
```

### 2. Snippet Extraction Logic

**SQLite FTS5 Snippet API:**
```sql
SELECT
  key,
  title,
  tags,
  updated,
  snippet(documents_fts5, 0, '<b>', '</b>', '...', 70) as snippet,
  bm25(documents_fts5) as score
FROM documents_fts5
WHERE documents_fts5 MATCH ?
  AND score >= ?
ORDER BY score
LIMIT ?
```

**Parameters:**
- `table`: FTS5 virtual table name
- `column_idx`: Column index for snippet extraction (0 = content)
- `start_tag`: Optional highlight markup (e.g., `<b>`)
- `end_tag`: Optional highlight markup (e.g., `</b>`)
- `ellipsis`: Text for truncation (`...`)
- `token_count`: Tokens per side (~70 tokens ≈ 150 chars)

**Fallback Handling:**
- If no matches: Return empty array (not error)
- If snippet extraction fails: Return first 150 chars of content
- If query is empty string: Return error with suggestion

### 3. Backward Compatibility

**Existing tools remain unchanged:**
- `search_memories()` — Full content search (keep working)
- `retrieve_memory(key)` — Full document fetch
- `list_all_memories()` — Key directory
- `store_memory()` — Create/update

**No breaking changes.** Additive only.

---

## Data Flow

```
┌─────────────────────────────────────────────────────────────────┐
│                        AGENT REQUEST                             │
│  search_snippets({ query: "memory distillation", limit: 10 })  │
└────────────────────────────┬────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                    CONTEXTKEEP MCP SERVER                        │
└────────────────────────────┬────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                      SQL QUERY EXECUTION                         │
│  SELECT key, title, snippet(content), score, tags, updated      │
│  FROM documents_fts5 WHERE documents_fts5 MATCH 'query'         │
└────────────────────────────┬────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                    SNIPPET EXTRACTION                            │
│  • FTS5 snippet() API extracts ~150 chars around match         │
│  • Adds ellipsis (...) for truncation                           │
│  • Calculates BM25 score                                        │
└────────────────────────────┬────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                      RESPONSE ASSEMBLY                           │
│  • Build JSON array with results                                │
│  • Include metadata (tags, timestamp)                           │
│  • Return to agent                                              │
└────────────────────────────┬────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                       AGENT RECEIVES                              │
│  8 results × ~200 chars = ~1,600 chars (vs 24,000 chars)       │
│  Agent scans snippets, identifies 2 relevant memories            │
└────────────────────────────┬────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                  SELECTIVE FULL RETRIEVAL                        │
│  retrieve_memory("key1") → Full content                         │
│  retrieve_memory("key2") → Full content                         │
│  Total: ~1,600 + 6,000 = ~7,600 chars (vs 24,000 chars)        │
└─────────────────────────────────────────────────────────────────┘
```

---

## Implementation Details

### File Structure

**ContextKeep MCP Server:**
```
/Users/fabiofurlano/Documents/ContextKeep/
├── src/
│   ├── index.ts           # MCP server entry point
│   ├── tools/
│   │   ├── search.ts      # Existing search_memories()
│   │   ├── snippets.ts    # NEW: search_snippets()
│   │   └── ...
│   └── db/
│       └── fts5.ts        # FTS5 queries
└── tests/
    └── snippets.test.ts   # NEW: Snippet search tests
```

### Code Changes

**New file: `src/tools/snippets.ts`**
```typescript
import { database } from '../db';

export interface SnippetResult {
  key: string;
  title: string;
  snippet: string;
  score: number;
  tags: string[];
  updated: string;
}

export interface SnippetSearchOptions {
  query: string;
  limit?: number;
  minScore?: number;
}

export async function searchSnippets(
  options: SnippetSearchOptions
): Promise<SnippetResult[]> {
  const { query, limit = 10, minScore = 0.0 } = options;

  if (!query || query.trim().length === 0) {
    throw new Error('Query cannot be empty');
  }

  const db = database.get();
  const stmt = db.prepare(`
    SELECT
      key,
      title,
      tags,
      updated,
      snippet(documents_fts5, 0, '', '', '...', 70) as snippet,
      bm25(documents_fts5) as score
    FROM documents_fts5
    WHERE documents_fts5 MATCH ?
      AND bm25(documents_fts5) >= ?
    ORDER BY score
    LIMIT ?
  `);

  const results = stmt.all(query, minScore, limit) as any[];

  return results.map(row => ({
    key: row.key,
    title: row.title,
    snippet: row.snippet || '',
    score: row.score,
    tags: row.tags ? row.tags.split(',').map(t => t.trim()) : [],
    updated: row.updated
  }));
}
```

**Modify: `src/index.ts`**
```typescript
import { searchSnippets } from './tools/snippets';

// Add to MCP tools definition
server.tool(
  'search_snippets',
  'Search memories with 150-char snippet previews. Returns key, title, snippet, score, tags, timestamp.',
  {
    query: z.string().describe('Search query for FTS5 full-text search'),
    limit: z.number().optional().default(10).describe('Max results (default: 10)'),
    minScore: z.number().optional().default(0.0).describe('Minimum BM25 score')
  },
  async ({ query, limit, minScore }) => {
    const results = await searchSnippets({ query, limit, minScore });
    return {
      content: [{
        type: 'text',
        text: JSON.stringify({ results, total: results.length, query }, null, 2)
      }]
    };
  }
);
```

---

## Testing Strategy

### Unit Tests

**`tests/snippets.test.ts`:**
```typescript
describe('searchSnippets', () => {
  it('should extract snippets around matches', async () => {
    const results = await searchSnippets({
      query: 'memory distillation',
      limit: 5
    });
    expect(results.length).toBeGreaterThan(0);
    expect(results[0].snippet.length).toBeLessThan(200);
  });

  it('should return empty array for no matches', async () => {
    const results = await searchSnippets({
      query: 'xyzabc123nonexistent',
      limit: 10
    });
    expect(results).toEqual([]);
  });

  it('should respect minScore threshold', async () => {
    const results = await searchSnippets({
      query: 'test',
      limit: 50,
      minScore: 5.0  // High threshold
    });
    results.forEach(r => expect(r.score).toBeGreaterThanOrEqual(5.0));
  });

  it('should handle special characters', async () => {
    const results = await searchSnippets({
      query: '"exact phrase" -excluded',
      limit: 5
    });
    expect(Array.isArray(results)).toBe(true);
  });
});
```

### Integration Tests

**Test agent workflow:**
```typescript
describe('Agent Workflow Integration', () => {
  it('should support discovery → snippet → full retrieval', async () => {
    // Tier 1: Discovery
    const allKeys = await listAllMemories();
    expect(allKeys.length).toBeGreaterThan(100);

    // Tier 2: Snippet search
    const snippets = await searchSnippets({ query: 'board decision' });
    expect(snippets.length).toBeGreaterThan(0);
    expect(snippets[0].snippet.length).toBeLessThan(200);

    // Tier 3: Full retrieval
    const full = await retrieveMemory({ key: snippets[0].key });
    expect(full.content.length).toBeGreaterThan(1000);
  });
});
```

### Performance Tests

**Concurrent load:**
```typescript
describe('Concurrent Access', () => {
  it('should handle 100 concurrent searches', async () => {
    const promises = Array.from({ length: 100 }, (_, i) =>
      searchSnippets({ query: `test query ${i}` })
    );
    const results = await Promise.all(promises);
    expect(results).toHaveLength(100);
  });

  it('should complete search in <100ms', async () => {
    const start = Date.now();
    await searchSnippets({ query: 'test' });
    const duration = Date.now() - start;
    expect(duration).toBeLessThan(100);
  });
});
```

---

## Success Criteria

### Functional Requirements
- ✅ Returns snippets ≤150 chars per result
- ✅ Includes metadata (key, title, tags, score, timestamp)
- ✅ Supports FTS5 query syntax (quotes, negation, boolean)
- ✅ Handles empty results gracefully
- ✅ Respects limit and minScore parameters

### Performance Requirements
- ✅ Search latency: <100ms (p95)
- ✅ Context reduction: >90% vs full content search
- ✅ Concurrent capacity: 100+ simultaneous searches
- ✅ Zero regression in existing `search_memories()` performance

### Quality Requirements
- ✅ Snippet includes matched keywords (when possible)
- ✅ Snippet is readable (not truncated mid-word)
- ✅ Recall quality: No regression vs `search_memories()`
- ✅ Backward compatibility: Existing agents unaffected

---

## Migration Path

### Phase 1: Implementation (Week 1)
- [ ] Add `search_snippets()` tool to ContextKeep MCP
- [ ] Write unit tests
- [ ] Write integration tests
- [ ] Performance benchmark
- [ ] Deploy to staging server

### Phase 2: Agent Adoption (Week 2)
- [ ] Update Claude Code to use `search_snippets()` by default
- [ ] Update Scout agent workflow
- [ ] Update Steve agent workflow
- [ ] Update Hermes agent workflow
- [ ] Keep `search_memories()` as fallback

### Phase 3: Monitoring (Week 3-4)
- [ ] Track context usage per agent
- [ ] Monitor search latency
- [ ] Measure token reduction
- [ ] Gather feedback on search quality
- [ ] Adjust snippet length if needed

### Phase 4: Deprecation (Optional, Future)
- [ ] Mark `search_memories()` as legacy
- [ ] Add warning: "Consider using search_snippets() for lower context usage"
- [ ] Never remove fully (backward compatibility)

---

## Rollback Plan

**If issues arise:**
1. Disable `search_snippets()` via feature flag
2. Agents automatically fall back to `search_memories()`
3. Zero data loss (no schema changes)
4. Zero downtime (additive change only)

**Rollback command:**
```bash
# Revert commit
git revert <commit-hash>

# Or disable via config
export CONTEXTKEEP_SNIPPETS_ENABLED=false
```

---

## Risks & Mitigations

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| Snippet quality poor | Low | Medium | Use FTS5 snippet API (proven) |
| FTS5 query syntax confusion | Medium | Low | Add examples to tool description |
| Agents don't adopt | Low | Medium | Update agent workflows directly |
| Performance regression | Low | High | Benchmark before/after, optimize queries |
| SQLite locking under load | Low | Medium | Use WAL mode, connection pooling |

---

## Future Enhancements (Out of Scope)

- [ ] Semantic search with vector embeddings (QMD integration)
- [ ] Query expansion with LLM
- [ ] Re-ranking with cross-encoder
- [ ] Caching layer for frequent queries
- [ ] Distributed search for multi-server deployments

---

## References

- Multi-agent board decision: `multi_agent_board_second_brain_retrieval_optimization_status`
- Sonnet's briefing: `sonnet_note_for_claude_code_qmd_eval_20260323`
- Scout's analysis: `multi_agent_board_second_brain_retrieval_optimization_scout`
- Hermes' proposal: `multi_agent_board_second_brain_retrieval_optimization_hermes`
- ContextKeep docs: `QUICK-CONNECT.md`

---

**Approval:** Fabio (user) — 2026-03-24
**Next Step:** Create detailed implementation plan using `/superpowers:writing-plans`
