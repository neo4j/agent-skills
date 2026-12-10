# neo4j-ontology-skill

Authors, upgrades, and validates **Neo4j Ontology Graph Specification v2.0.0** documents in YAML and JSON: nodes, relationships, properties with `Neo4jType` tokens, constraints, labels, endpoint cardinality, indexes, canonical query `tools`, and data source tables/mappings. Validates every document against the live-resolved JSON Schema and format rules via `scripts/validate.py`.

## Topics covered

**Format structure (v2.0.0)** — required root fields (`schema`, `id`, `version`), `nodes`/`relationships` maps keyed by stable ids, property keys as database names (`Property.name` removed), label shorthand vs full `labels` object

**Property types & rules** — exact `Neo4jType` tokens (`STRING`, `INTEGER`, `FLOAT`, `BOOLEAN`, spaced temporals like `ZONED DATETIME`, `POINT`, `UUID`, `LIST<…>`, `VECTOR<…>` + `dimension`), `aliases`, `pattern` vs `one_of`

**Constraints & indexes** — property flags (`key`, `unique`, `must_exist`) vs longhand `constraints` map (`EXISTS`/`KEY`/`PROPERTY_TYPE`/`UNIQUE`), node/relationship indexes with `FULLTEXT`/`POINT`/`VECTOR` options, unique database naming

**Endpoint cardinality** — `count` exact or `min_count`/`max_count` ranged on relationship `from`/`to`

**Tools (v2.0.0)** — `extensions.tools` on model, node, and relationship (`CANONICAL_READ_QUERY` / `CANONICAL_WRITE_QUERY`, MCP-compatible ids, typed `$param` inputs)

**Data source tables & mappings (v2.0.0)** — `data_source_tables` and `data_source_mappings` with `identifying_properties` / `identifying_columns` and `from_node_identifier` / `to_node_identifier`

**Upgrading 1.x → 2.0.0** — step-by-step migration from 1.0.0/1.1.0/1.2.0 to 2.0.0 plus library support (JVM, JS/TS, Go `/v2`, Rust)

**Validation workflow** — `uv run scripts/validate.py <document>` checking JSON Schema Draft 2020-12 and beyond-schema format rules

## Not covered

- Cypher authoring, or loading/applying an ontology into a database → `neo4j-cypher-skill`
- Generic graph data modeling advice (node vs property vs label, anti-patterns, supernodes) → `neo4j-modeling-skill`

## Schema resolution

`scripts/validate.py` resolves the schema live in order: `--schema <path-or-url>` (explicit, no fallback) → document's `schema` URL (`https://neo4j.com/docs/ontology-graph-spec/<version>/schema.json`) → moving alias `.../current/schema.json` (`2.0.0`) → fallback `https://raw.githubusercontent.com/neo4j/ontology-graph-spec/main/ontology-graph-spec.schema.json` when the published host is unreachable.

## Reference files

Loaded on demand — not bundled into the main skill context:

| File | Contents |
|---|---|
| [`SKILL.md`](SKILL.md) | Operational playbook: authoring workflow, v2.0.0 core facts, 1.x → 2.0.0 upgrade steps, minimal example, checklist |
| [`references/format-reference.md`](references/format-reference.md) | Full v2.0.0 field reference, `Neo4jType` tokens, constraints, indexes, tools, mappings, semantic rules, upgrade diffs, libraries, YAML+JSON examples |
| [`scripts/validate.py`](scripts/validate.py) | PEP 723 validator (runs via `uv`); fetches schema live and validates JSON Schema + format rules |

## Install

```bash
npx skills add https://github.com/neo4j/agent-skills --skill neo4j-ontology-skill
```
