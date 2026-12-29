# CLI and MCP reference

Both interfaces use the same search and document operations. Start with the [fixture example](../README.md#try-it-on-the-sample-documents) to see how a search result maps to a source file.

## CLI

Use `uv run trace ...` in this checkout, or `trace ...` after package installation.
With no subcommand, `trace` starts the MCP server.

```bash
KB_PATH=/path/to/docs uv run --locked trace search "sample query"
KB_PATH=/path/to/docs uv run --locked trace doctor
KB_PATH=/path/to/docs uv run --locked trace reindex
KB_PATH=/path/to/docs uv run --locked trace serve
```

| Command | Behavior |
| --- | --- |
| `search "query"` | Adaptive BM25 and semantic retrieval |
| `semantic-search "query"` | Vector similarity with lexical ranking evidence |
| `keyword-search "term"` | Direct BM25 retrieval |
| `hybrid-search "query"` | BM25 and semantic fusion per document |
| `get-document path/to/doc.md` | Read a current source document |
| `list-documents` | Scan visible current files |
| `index-stats` | Show index status |
| `doctor "sample query"` | Diagnose configuration, visibility, and existing indexes |
| `reindex` | Incremental update, or complete rebuild with `--force` |
| `serve` | MCP over stdio, or HTTP with `--transport http` |

Adaptive, semantic, and hybrid search accept `--top-k` (default 10).
`keyword-search` uses `--max-results` (default 20).
Search commands and `list-documents` accept repeated `--path-prefix`, comma-separated `--extensions`, and ISO 8601 `--since`.
Repeated prefixes allow any matching prefix. A document must satisfy every supplied filter type.
`list-documents` also accepts `--folder` and `--limit`.

For named collections, replace `KB_PATH` with `KB_COLLECTIONS`.
Use `--collection` to select one collection.

```bash
KB_COLLECTIONS="docs:/path/to/docs,team:/path/to/team" \
  uv run --locked trace search "sample query" --collection docs
```

Failures return a nonzero exit status.
CLI errors appear on stderr.
MCP failures use the tool error flag.
A search with no matches is a successful empty result.

## MCP

The default transport is stdio.
The server exposes `search`, `semantic_search`, `keyword_search`, `search_hybrid`, `get_document`, `list_documents`, `index_stats`, `doctor`, and `reindex`.
Search and listing tools accept the same scope filters as the CLI.
Multi-collection tools also accept `collection`.

To register Trace with Claude Code, substitute absolute paths for both directories.

```bash
claude mcp add trace --transport stdio \
  --env KB_PATH=/path/to/docs \
  -- uv run --locked --directory /path/to/trace trace serve
```

For clients on the same machine, start a shared loopback server.

```bash
KB_PATH=/path/to/docs uv run --locked trace serve \
  --transport http --host 127.0.0.1 --port 7421
```

Clients connect to `http://127.0.0.1:7421/mcp`.
The server is stateless and unauthenticated.
It restricts the listener to loopback and protects requests through host and origin checks.
The [development guide](development.md#mcp-inspector) documents the FastMCP inspector factory.

## Configuration

Set the knowledge base in the environment or a local `.env` file. Use absolute paths when an MCP client chooses the working directory.

| Variable | Default | Purpose |
| --- | --- | --- |
| `KB_PATH` | unset | One knowledge base |
| `KB_COLLECTIONS` | unset | Comma-separated `name:path` collections |
| `INDEX_PATH` | KB-local `.mcp-search/indexes/` | Index storage root |
| `EMBEDDING_MODEL` | `all-MiniLM-L6-v2` | Default model, or `BAAI/bge-base-en-v1.5` |
| `TRACE_MODEL_CACHE` | XDG cache or `~/.cache/trace/models` | Durable model storage |
| `LOG_LEVEL` | `INFO` | Python logging level |

`KB_PATH` and `KB_COLLECTIONS` are mutually exclusive.
Invalid paths, duplicate collection names, and invalid settings fail during configuration.
In multi-collection mode, `INDEX_PATH` contains one directory per collection.

## Source files

Frontmatter `title`, `aliases`, and `summary` contribute to retrieval.
Other YAML keys stay outside ranking text.
`status: superseded` and `status: deprecated` demote replaced pages.
A KB-root `.traceignore` supports gitignore patterns and negation.
Trace also skips hidden paths and configured excluded directories within the KB.

Run `list-documents` to check which source files are visible and `doctor` to diagnose a stale index.
After editing files, run `reindex` to bring search results up to date.
A search uses one index generation per collection, including neighboring passages.
The [index lifecycle](architecture.md#index-lifecycle) explains how readers pick up a new generation and the [compatibility rules](architecture.md#index-compatibility) cover rebuilds after upgrades.
