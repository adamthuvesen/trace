# Trace

Trace owns source capture, index generations and retrieval through the CLI and MCP adapters. Human entrypoint: [README.md](README.md). Compose application behavior in `TraceOperations`; keep CLI and MCP adapters thin.

## Run and prove

- `just bootstrap` installs the locked development environment; `just check` runs fast checks; `just test-file tests/test_eval_contracts.py` runs a focused test file. `just fix` applies lint/format fixers.
- `just eval` checks the core fixture and `just stress` its separate population; `just integration` adds transport, package and both battle suites. `just slow` runs all locally reproducible checks.
- Prove changes with `just verify` ([verify-trace skill](.agents/skills/verify-trace/SKILL.md)); see [development prerequisites](docs/development.md).
- Use a scratch `INDEX_PATH` for manual experiments. Evaluation CLIs create scratch indexes. Keep private query text and local home paths out of committed artifacts.

## Where to look

| Change | Guide and owner |
| --- | --- |
| Application behavior, CLI, MCP | [Architecture](docs/architecture.md), `collections/operations.py`, then adapter |
| Ranking, hit identity, formatting | [Retrieval modes](docs/retrieval-modes.md), `retrieval/search.py`, `search_types.py`, `formatting.py` |
| Source capture, builds, generations | [Index lifecycle](docs/architecture.md#index-lifecycle), `indexing/index_builder.py`, `index_reader.py`, `index_store.py` |
| Query sets, metrics, baselines | [Evaluation](docs/evaluation.md), `tools/eval/` |

Read [index compatibility](docs/architecture.md#index-compatibility) before editing persisted schemas or backend identity. Bump `INDEX_METADATA_VERSION` when chunk text or metadata changes. Preserve stable MCP names and output, `KB_COLLECTIONS` format, filesystem ownership and the last complete generation after failed publication.

MCP entrypoints: `KB_PATH=/path/to/docs uv run --locked trace` (without a subcommand starts MCP), and `KB_PATH=/path/to/docs uv run --locked fastmcp dev inspector src/trace_search/server/trace_server.py:create_mcp` (use the pinned factory).

Keep process calls, network clients and paid SDKs in the declared owners; follow the import contracts. The [complete enforcement matrix](docs/architecture.md#enforced-rules) identifies owner boundaries and exact checks.

## Enforced Rules

| Rule | Enforced by |
| --- | --- |
| Chunk text or metadata changes bump `INDEX_METADATA_VERSION` | `tests/test_chunk_transform_golden.py::test_chunk_transform_changes_bump_index_metadata_version` |
| MCP tool names stay stable | `tests/test_transports.py::test_fastmcp_inspector_loads_noarg_factory` |
| Filesystem ownership and failed publication keep the last complete index | `tests/test_runtime_boundaries.py::test_unreadable_visible_subtree_aborts_build_and_retry_retains_documents`, `tests/test_runtime_boundaries.py::test_writer_lock_cannot_truncate_linked_source` |
| `just verify control` must observe FAIL before a verify pass counts | `.agents/skills/verify-trace/drives.py::control` |
