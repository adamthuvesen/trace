# Architecture

Trace captures local documents, publishes search indexes, and exposes shared operations through CLI and MCP adapters.
The [development guide](development.md) lists commands and checks.
The [retrieval guide](retrieval-modes.md) defines ranking behavior.

## Ownership

| Module | Owns |
| --- | --- |
| `config.py` | Validated settings, model specifications, collection configuration |
| `filesystem_paths.py` | Destination equivalence for index roots |
| `extraction/` | Supported formats, corpus visibility, frontmatter, chunk construction |
| `indexing/index_builder.py` | Source capture, incremental reuse, embedding, publication |
| `indexing/index_reader.py` | Current generation loading, retained snapshots, neighbor lookup |
| `indexing/index_store.py` | Persisted payload validation, immutable rows, writer lock, generation swap |
| `indexing/index_metadata.py` | Source inventory, build recipe, readability and compatibility decisions |
| `retrieval/search_types.py` | Document and chunk identity, filters, hits, score evidence, ordered responses |
| `retrieval/search.py` | BM25, semantic, hybrid, and adaptive ranking |
| `retrieval/formatting.py` | Render an existing ranking and its evidence |
| `collections/collection_registry.py` | Collection resources, lazily opened indexers, shared backend |
| `collections/operations.py` | Application operations, collection selection, snapshot pinning, merge, neighbors, errors |
| `server/` | CLI parsing, MCP tools, transport configuration |
| `tools/eval/` | Validated evaluation inputs, measurement, manifests, comparisons, reporting |

The dependency contracts reject runtime imports from `server/`.
They also reject indexing or extraction imports from retrieval and collections.
BM25 tokenization and model warmup therefore live in `indexing/`.

## Typed operations

`TraceOperations.search_response()` returns `SearchResponse` with hits in final ranking order.
Each `SearchHit` carries `DocumentRef`, `ChunkRef`, metadata, content, and `ScoreEvidence`.
`ChunkRef` includes the collection, document path, generation, and chunk position.
Every search method returns `SearchHit` values or a `SearchResponse`.
`retrieval/formatting.py` renders them to MCP and CLI text in the supplied order.
That text is the stable output contract.

`WikiIndexer` is the public handle for one index: it opens snapshots, builds generations, and reads neighbors.
A `WikiIndexer` is one collection's index handle, and `kb_path` (`KB_PATH` in config) is that collection's root directory.
`CollectionRegistry` owns collection resources only. Every collection operation goes through `TraceOperations`.
`trace_search/__init__.py` exposes the public imports and typed retrieval records.

Registry construction captures a settings copy.
Existing registries and indexers therefore retain their configuration when later environment variables change.
An injected embedding backend supplies its actual model name, dimensions, and runtime identity.
Persisted compatibility checks and query cache keys use that identity.

## Index lifecycle

`IndexBuilder` holds one writer lock for a physical index root.
It writes a complete `gen-*/` directory before atomically replacing `CURRENT`.
It synchronizes files and directories before publication.
A failed extraction or build leaves the previous generation available.
Traversal errors also stop publication. An unreadable directory is not a deleted directory.
Explicit exclusions are pruned without reading their contents.
Failed publication removes that attempt's unpublished files.
The stable lock rejects symlinks and hard links. Pointer updates use exclusive temporary files.
Lock ownership includes the process, so a forked child cannot reuse its parent's ownership.

Changed files are extracted from captured bytes.
The builder checks each capture against the source inventory and checks for mutation during extraction.
This protects individual file captures.
It does not create an atomic snapshot of the whole knowledge base.
A file can change after its capture.
Unchanged files can reuse hashes when size and mtime match.
Use `reindex --force` after edits that preserve both values.

Each search operation retains one snapshot per collection.
Adaptive routing, hybrid candidates, filters, hits, and neighbor text use that snapshot.
Different collections can use different generations in the same request.
Readers notice a new `CURRENT` on a later request.
Loaded chunk records and embedding arrays resist mutation.

`get_document` reads the current source file.
`list_documents` also scans current files.
Their content can therefore differ from an earlier search snapshot until the next reindex.
Visibility rules apply to both a requested path and its resolved target.
Case and Unicode filename variants cannot bypass hidden-directory or `.traceignore` exclusions.
Symbolic links also obey target exclusions. Distinct hard-link filenames retain their own visibility rules.
Collection construction rejects index paths that alias on the destination filesystem.

## Index compatibility

Readability, query compatibility, and incremental reuse are separate decisions.

| Stored generation | Readable | Semantic query compatibility | Incremental reuse |
| --- | --- | --- | --- |
| Valid v8 | Yes | Actual model, dimensions, and runtime must match | Full recipe must match |
| Valid v7 | Yes | Actual model, dimensions, and runtime must match | No, next reindex rebuilds |
| Valid v6 | Explicit legacy decoder | Matching legacy ONNX identity can search it | No, next reindex rebuilds |
| Unknown schema or malformed payload | Error with rebuild guidance | Unavailable | Reindex rebuilds |

The build recipe includes model identity, dimensions, backend, chunk size, overlap, BM25 parameters, tokenizer, and transformation versions.
Changed chunking or BM25 settings prevent reuse but do not invalidate the loaded vectors by themselves.
BM25 queries use the parameters persisted in the loaded artifact.
A mismatched embedding backend cannot query those vectors safely.
Semantic search rejects that mismatch and requests a reindex.

Run `trace reindex` after upgrading from an older schema or changing the build recipe.
Use `--force` when every source must be extracted again.

## Errors and transport boundaries

`DocumentNotFoundError`, `DocumentReadError`, and `ReindexError` represent failed operations.
Expected CLI failures write an error to stderr and return a nonzero status.
MCP adapters expose failed tool calls through the protocol error flag.
Empty search results remain successful responses.

A multi-collection reindex can publish some collections before another fails.
`ReindexError` records completed and failed collections.
Publication is atomic within each collection, not across all collections.
`doctor` reports configuration and index problems without building an index for its sample query.

The HTTP server accepts loopback hosts and enables host and origin protection.
It is stateless and unauthenticated.
The same `create_mcp()` factory configures serving and inspection.

## Enforced Rules

Repo-relative citations identify the checks behind the root guide and are not an unconditional reading requirement.

| Rule | Enforced by |
| --- | --- |
| Runtime code does not import `server/`; indexing does not import retrieval or collections | `pyproject.toml::tool.importlinter` |
| Extraction does not import indexing; `server/` reaches runtime code only through `collections.operations`, `collections.errors`, `collections.diagnostics`, and `config` | `pyproject.toml::tool.importlinter` |
| Process calls, network clients, and paid SDKs stay in the owner files listed in `pyproject.toml` per-file-ignores | `pyproject.toml::tool.ruff.lint.flake8-tidy-imports.banned-api`, `tests/test_banned_api_owners.py::test_only_named_owners_ignore_tid251` |
| Chunk text or metadata changes bump `INDEX_METADATA_VERSION` | `tests/test_chunk_transform_golden.py::test_chunk_transform_changes_bump_index_metadata_version` |
| MCP output text stays stable | `tests/test_mcp_output_golden.py::test_mcp_output_matches_golden` |
| MCP tool names stay stable | `tests/test_transports.py::test_fastmcp_inspector_loads_noarg_factory` |
| Unregistered pytest markers fail. `just retrieval` runs the `transport` tests as part of integration. | `pyproject.toml::strict_markers`, `justfile::retrieval` |
| `KB_COLLECTIONS` format stays stable | `tests/test_multi_collection.py::TestKBCollectionsParsing` |
| Filesystem ownership and failed publication keep the last complete index | `tests/test_runtime_boundaries.py::test_unreadable_visible_subtree_aborts_build_and_retry_retains_documents`, `tests/test_runtime_boundaries.py::test_writer_lock_cannot_truncate_linked_source` |
| Committed benchmark artifacts hold no local home paths | `tests/test_eval_contracts.py::test_committed_benchmark_artifacts_contain_no_absolute_home_paths`, `tests/test_eval_contracts.py::test_home_path_scan_finds_a_planted_leak` |
| Fixture quality holds its committed baselines within tolerance | `justfile::eval`, `justfile::stress`, `tools/eval/regression.py::TOP_1_DROP_TOLERANCE` |
| Multi-KB quality holds per-mode baselines | `justfile::battle`, `justfile::battle-challenge` |
| The installed wheel exposes the public API | `tools/verify_package.py::verify_package` |
| `just verify control` must observe FAIL before a verify pass counts | `.agents/skills/verify-trace/drives.py::control` |
| A verify run fails when it changes the checkout, ignored paths and git state included | `.agents/skills/verify-trace/verify::checkout_changes` |
| Every skip, xfail, and unittest skip in the repo gives a reason | `tests/test_strict_mode.py::test_every_skip_gives_a_reason` |
