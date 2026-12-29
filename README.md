# Trace

![License](https://img.shields.io/github/license/adamthuvesen/trace) ![Python](https://img.shields.io/badge/python-3.14%2B-blue)

Trace searches local files from the command line or through a Model Context Protocol (MCP) server.
An agent can find the passage that answers a question, open the source file to check the surrounding context, and cite the path in its answer.
Only the passages and files the agent requests need to enter its context.

The same search handles an exact configuration key and a question phrased differently from the docs.
Trace starts with BM25 keyword search and brings in semantic matches when the words alone leave the answer unclear.

## Try it on the sample documents

From a fresh checkout, use Python 3.14+ and `uv` to search the bundled knowledge base.
This example keeps the index in a temporary directory. The first run may download dependencies and the embedding model.

```bash
uv sync --locked
(
  export KB_PATH=tests/fixtures/eval_kb
  export INDEX_PATH="$(mktemp -d)"
  uv run --locked trace search "BM25 ranking" --top-k 2
  uv run --locked trace get-document glossary/bm25.md
)
```

The search reports **hybrid** because BM25 matched only one document.
It ranks [the BM25 glossary entry](tests/fixtures/eval_kb/glossary/bm25.md) first and [the reranking note](tests/fixtures/eval_kb/features/reranking.md) second.
The last command opens the first result so you can check how term frequency and document length affect the score.

## Use Trace with an agent

Configure your MCP client to launch `uv run --locked trace serve` over stdio from the checkout.
Set `KB_PATH` to the absolute path of the folder you want the agent to read.
The [MCP setup guide](docs/usage.md#mcp) includes Claude Code and loopback HTTP examples.

- **Find evidence.** Call `search` with the question. Each result includes a path, matching passages, and a suggested follow-up.
- **Check the source.** For the sample query, call `get_document(path="glossary/bm25.md", collection="eval_kb")`. This reads the current file, which can be newer than the indexed passage.
- **Refresh after edits.** Use `doctor` to check for stale files and `reindex` to update the index. Searches in progress keep their original view while the new index is built.

## How Trace ranks a query

Trace splits documents into passages and applies scope filters before ranking.
The default `search` decides whether to combine two rankings for each collection.

1. **Score the words.** BM25 scores passages by term frequency and length. A file gets its best passage score plus a diminishing bonus for supporting matches. Titles, aliases, headings, and paths also contribute.
2. **Check the lead.** If the top file scores at least 1.3 times the runner-up, Trace uses the keyword ranking alone. A close race or a single match triggers hybrid search. An exact identifier with no meaningful match can return no results.
3. **Combine the rankings.** Semantic search finds passages by vector similarity and uses lexical evidence to refine the candidates. Weighted reciprocal rank fusion gives each file one contribution per list, weighted 60% for BM25 and 40% for semantic search. A file near the top of both lists gets credit from both.

Use `keyword-search`, `semantic-search`, or `hybrid-search` to run a specific mode directly.
The [retrieval guide](docs/retrieval-modes.md) covers candidate limits and when Trace withholds a low-confidence result.

## What runs locally

Trace builds the index and computes embeddings on your machine using ONNX.
An MCP client receives the text it requests, so choose the folders you expose to it carefully.

- **Sources.** Trace reads Markdown and treats SQL, Python, YAML, and TypeScript as plain text. A root `.traceignore` can exclude files with gitignore patterns.
- **Scope.** Use `KB_PATH` for one folder or `KB_COLLECTIONS` for named collections. Narrow a search by path prefix, extension, or modification time.
- **Models.** The default is `all-MiniLM-L6-v2` (384 dimensions). Set `EMBEDDING_MODEL=BAAI/bge-base-en-v1.5` for 768 dimensions. For offline use, [prepare the model cache](docs/development.md#models-and-network-prerequisites) first. A saved index alone cannot embed a new query.

## Documentation

- [CLI and MCP reference](docs/usage.md) lists commands, client setup, filters, and environment variables.
- [Retrieval modes](docs/retrieval-modes.md) explains routing, ranking evidence, and multi-collection results.
- [Architecture](docs/architecture.md) follows a source file through indexing, publication, and retrieval.
- [Development](docs/development.md) covers installation, model preparation, and verification commands.
- [Evaluation](docs/evaluation.md) explains the fixture baselines and how to interpret [historical benchmarks](docs/benchmarks/README.md).
