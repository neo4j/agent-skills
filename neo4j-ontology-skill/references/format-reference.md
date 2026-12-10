# Format Reference — Neo4j Ontology Graph Spec v2.0.0

Contract: JSON Schema draft 2020-12, `$id` `https://neo4j.com/docs/ontology-graph-spec/2.0.0/schema.json` (schema title `GraphModel`). Every schema object uses `additionalProperties: false`; the only free-form escape hatch is `custom` (which forbids `null`). Section names match the schema's `$defs`.

## Gotchas

- Required root fields: `schema`, `id`, `version`. Quote `version` in YAML (`version: "1"`). Plain `schema` key — NOT `$schema`. No surrounding whitespace on `schema`.
- **Breaking in 2.0.0 — Property `name` removed**: a property's map key IS its database name (non-blank, ≤ 256 code points). `Node`, `Relationship`, and `Property` have NO `name` field.
- **Breaking in 2.0.0 — Mapping identification**: `key`, `from_node`, `to_node`, and `TargetMapping` are removed. Use `identifying_properties` OR `identifying_columns`, and `from_node_identifier` / `to_node_identifier` (`IdentifierMapping[]`).
- **Root extension keys**: `data_source_tables`, `data_source_mappings`, `tools`, `custom` (NOT `tables` or `mappings`).
- Field names are snake_case: `must_exist`, `min_count`, `max_count`, `one_of`, `primary_keys`, `foreign_keys`, `data_source_tables`, `data_source_mappings`, `identifying_properties`, `identifying_columns`, `from_node_identifier`, `to_node_identifier`, `node_property`, `node_column`, `relationship_column`, `match_label`, `depends_on`.
- `type` values come from `Neo4jType` exactly (case-sensitive; spaced temporals like `ZONED DATETIME`; angle brackets `VECTOR<FLOAT32>`, `LIST<STRING>`). Pair `VECTOR<...>` with `dimension` on `Property` / `TableColumn`.
- Property cannot set both `pattern` and `one_of`.
- `constraints` is a MAP `id → object`, not a list. Property flags (`must_exist`, `unique`, `key`) ADD to longhand constraints — declaring both creates duplicates. `EXISTS` and `PROPERTY_TYPE` must cover exactly 1 property.
- Constraint and index `name`s share a single Neo4j namespace (case-sensitive); keep explicit names unique across all nodes and relationships.
- `custom` data cannot contain `null` as a map value or list element.
- `tools` allowed ONLY under `extensions.tools` on root, node, and relationship. Tool ids must match `^[a-zA-Z0-9_-]{1,64}$`. Tool `parameters` only allow the 8 JSON-Schema-compatible `ToolParameterType` tokens.
- Index `options.type` const must equal index `type`. Omit `options` for `RANGE`/`TEXT`/`LOOKUP`.
- Absent means none: omit empty maps/lists (`properties: {}`, `aliases: []`, `custom: {}`).

## Top Level

| field | type | required | notes |
|---|---|---|---|
| `schema` | string | yes | Released spec schema URL, e.g. `https://neo4j.com/docs/ontology-graph-spec/2.0.0/schema.json` |
| `id` | string | yes | Unique model id, typically kebab-case |
| `version` | string | yes | User-defined revision label (string) |
| `name` | string | no | Human-readable model name (≤ 256 code points) |
| `description` | string | no | Model description (≤ 65,536 code points) |
| `nodes` | map `id → Node` | no | Keyed by stable node id |
| `relationships` | map `id → Relationship` | no | Keyed by stable relationship id |
| `extensions` | `GraphModelExtensions` | no | `data_source_tables`, `data_source_mappings`, `tools`, `custom` |

## `Node`

| field | type | notes |
|---|---|---|
| `label` | string\|null | Shorthand for `labels.identifier` |
| `labels` | `Labels` | Use when `implied` or `optional` labels exist |
| `properties` | map `name → Property` | Keyed by database property name |
| `constraints` | map `id → NodeConstraint` | Keyed by constraint id |
| `extensions` | `NodeExtensions` | `indexes`, `display`, `tools`, `custom` |
| `description` | string | ≤ 1,024 code points |
| `aliases` | string[] | Alternative domain names (no duplicates) |
| `reference` | string | External glossary/standard URI |

## `Labels`

| field | type | notes |
|---|---|---|
| `identifier` | string\|null | Identifying (primary) label |
| `implied` | string[] | Labels every node of this kind also has (hierarchy; no duplicates) |
| `optional` | string[] | Labels some nodes may carry (role/state; no duplicates) |
| `extensions` | `LabelsExtensions` | `custom` only |

## `Property`

Key in `properties` map IS the database property name (non-blank, ≤ 256 code points). No `name` field.

| field | type | notes |
|---|---|---|
| `type` | `Neo4jType` | Exact enum token |
| `dimension` | integer\|null | Element count for `VECTOR<...>` |
| `must_exist` | boolean\|null | Shorthand for single-property `EXISTS` constraint |
| `unique` | boolean\|null | Shorthand for single-property `UNIQUE` constraint |
| `key` | boolean\|null | Shorthand for single-property `KEY` constraint |
| `extensions` | `PropertyExtensions` | `custom` only |
| `description` | string | ≤ 1,024 code points |
| `aliases` | string[] | Alternative names (no duplicates) |
| `reference` | string | External URI |
| `pattern` | string | Regex values match; mutually exclusive with `one_of` |
| `one_of` | string[] | Allowed values; mutually exclusive with `pattern` |

## Data Types — `Neo4jType` Enum

Exact tokens (39):

```
ANY  LIST<ANY>  BOOLEAN  LIST<BOOLEAN>  DATE  LIST<DATE>  DURATION  LIST<DURATION>
FLOAT  LIST<FLOAT>  FLOAT32  LIST<FLOAT32>
INTEGER  LIST<INTEGER>  INTEGER8  LIST<INTEGER8>  INTEGER16  LIST<INTEGER16>  INTEGER32  LIST<INTEGER32>
STRING  LIST<STRING>  POINT  LIST<POINT>  UUID
LOCAL DATETIME  LIST<LOCAL DATETIME>  LOCAL TIME  LIST<LOCAL TIME>
ZONED DATETIME  LIST<ZONED DATETIME>  ZONED TIME  LIST<ZONED TIME>
VECTOR<FLOAT>  VECTOR<FLOAT32>  VECTOR<INTEGER>  VECTOR<INTEGER8>  VECTOR<INTEGER16>  VECTOR<INTEGER32>
```

- `UUID` and `VECTOR<...>` have no `LIST<>` form. No nested lists, no unions.
- `ANY` opts out of type restriction.

## Constraints — `NodeConstraint` / `RelationshipConstraint`

`ConstraintType` enum: `EXISTS` | `KEY` | `PROPERTY_TYPE` | `UNIQUE`.

| field | type | required | notes |
|---|---|---|---|
| `type` | `ConstraintType` | yes | `EXISTS` and `PROPERTY_TYPE` must cover exactly 1 property |
| `properties` | string[] | yes | Property names declared on the SAME element (no duplicates) |
| `name` | string\|null | no | Database constraint name (≤ 800 code points; unique across all constraints + indexes) |
| `extensions` | object | no | `custom` only |

Shorthand (`must_exist`, `unique`, `key`) stands for longhand constraints on the single property (on a node, scoped to its `identifier` label). Writing both creates duplicate constraints.

## `Relationship`

| field | type | required | notes |
|---|---|---|---|
| `type` | string | yes | Relationship type; multiple ids may share one type across endpoint pairs |
| `from` | `RelationshipTarget` | yes | Start end |
| `to` | `RelationshipTarget` | yes | End end |
| `properties` | map `name → Property` | no | Keyed by database property name |
| `constraints` | map `id → RelationshipConstraint` | no | Keyed by constraint id |
| `extensions` | `RelationshipExtensions` | no | `indexes`, `tools`, `custom` |
| `description` | string | no | ≤ 1,024 code points |
| `aliases` | string[] | no | Alternative names (no duplicates) |
| `reference` | string | no | External URI |

## `RelationshipTarget`

| field | type | notes |
|---|---|---|
| `node` | string | Node id (must exist in `nodes`) |
| `label` | string | Node label at this end |
| `count` | integer\|null | Exact count per node; mutually exclusive with `min_count`/`max_count`; ≥ 0 |
| `min_count` | integer\|null | Minimum count; ≥ 0; `min_count <= max_count` |
| `max_count` | integer\|null | Maximum count; ≥ 0 |

Counts on `to` constrain relationships per `from`-instance; counts on `from` per `to`-instance.

## Extensions

Every extensions object uses `additionalProperties: false`. `custom` (`additionalProperties: {}`, no `null` values/items) is allowed on every extensions object and directly on `NodeIndex`, `RelationshipIndex`, `NodeDisplay`, `Table`, `TableColumn`, `ForeignKey`, `ForeignKeyReference`, and all `Mapping` variants.

### Node — `NodeExtensions`

| field | type | notes |
|---|---|---|
| `indexes` | map `id → NodeIndex` | Database indexes on this node |
| `display` | null \| `NodeDisplay` | Diagram position/colour |
| `tools` | map `toolId → Tool` | Tools scoped to this node; key matches `^[a-zA-Z0-9_-]{1,64}$` |
| `custom` | object | Free-form (no nulls) |

`NodeIndex` — required: `type`, `labels`, `properties`:

| field | type | notes |
|---|---|---|
| `type` | `IndexType` | `FULLTEXT` \| `POINT` \| `RANGE` \| `TEXT` \| `VECTOR` \| `LOOKUP` |
| `labels` | string[] | Labels covered (no duplicates) |
| `properties` | string[] | Property names on this node (no duplicates) |
| `options` | null \| `IndexOption` | `options.type` must equal `type`; omit for RANGE/TEXT/LOOKUP |
| `name` | string\|null | Database index name (≤ 800 code points; unique across all constraints + indexes) |
| `custom` | object | Free-form (no nulls) |

`IndexOption` — `oneOf` three shapes; each requires `type` const matching the index `type`:

- `FULLTEXT`: `fulltext.default_analyzer` (string), `fulltext.analyzer` (string|null), `fulltext.eventually_consistent` (boolean), `fulltext.eventually_consistent_apply_parallelism` (integer), `fulltext.eventually_consistent_refresh_interval` (string), `fulltext.eventually_consistent_refresh_parallelism` (integer), `fulltext.eventually_consistent_index_update_queue_max_length` (integer)
- `POINT`: `spatial.cartesian.min`/`.max`, `spatial.cartesian-3d.min`/`.max`, `spatial.wgs-84.min`/`.max`, `spatial.wgs-84-3d.min`/`.max` (number[])
- `VECTOR`: `vector.dimensions` (integer|null), `vector.similarity_function` (string, e.g. `cosine`/`euclidean`), `vector.default_search_expansion_factor` (number|null), `vector.quantization.enabled` (boolean), `vector.quantization.type` (string), `vector.hnsw.m` (integer), `vector.hnsw.ef_construction` (integer)

`NodeDisplay` — required: `x`, `y`:

| field | type | notes |
|---|---|---|
| `x` | number | Horizontal position |
| `y` | number | Vertical position |
| `colour` | string\|null | Hex string, e.g. `#FF8800` |
| `custom` | object | Free-form (no nulls) |

### Relationship — `RelationshipExtensions`

| field | type | notes |
|---|---|---|
| `indexes` | map `id → RelationshipIndex` | Indexes on this relationship |
| `tools` | map `toolId → Tool` | Tools scoped to this relationship; key matches `^[a-zA-Z0-9_-]{1,64}$` |
| `custom` | object | Free-form (no nulls) |

`RelationshipIndex` — required: `type`, `properties`. Fields: `type` (`IndexType`), `properties` (property names on this relationship, no duplicates), `options` (null | `IndexOption`), `name` (string|null, ≤ 800 code points), `custom`. No `labels` field.

### Tools — `Tool` (new in 2.0.0)

Allowed under `extensions.tools` on model root, node, and relationship — nowhere else. Key = stable tool id matching `^[a-zA-Z0-9_-]{1,64}$` (MCP-compatible tool name). Descriptive only; the spec never executes queries.

| field | type | required | notes |
|---|---|---|---|
| `type` | `ToolType` | yes | `CANONICAL_READ_QUERY` \| `CANONICAL_WRITE_QUERY` (signal only; spec does not parse Cypher) |
| `name` | string | yes | Display title (≤ 256 code points) |
| `description` | string | yes | What the tool does (≤ 1,024 code points) |
| `query` | string | yes | Cypher query using `$paramName` |
| `parameters` | map `param → ToolParameter` | no | Every declared parameter is required when invoking |

`ToolParameter` — required: `type`; optional: `description` (string).

`ToolParameterType` enum (8 JSON-Schema-compatible tokens only — no `DATE`, `POINT`, `VECTOR`, etc.):

```
STRING  INTEGER  FLOAT  BOOLEAN
LIST<STRING>  LIST<INTEGER>  LIST<FLOAT>  LIST<BOOLEAN>
```

MCP mapping: tool key → `name`, `name` → `title`, `description` → `description`, `parameters` → `inputSchema` (all required), `CANONICAL_READ_QUERY` → `annotations.readOnlyHint: true`.

### Root — `GraphModelExtensions`

| field | type | notes |
|---|---|---|
| `data_source_tables` | map `tableId → Table` | Data source table schemas |
| `data_source_mappings` | map `setId → Mapping[]` | Mapping sets from tables to graph |
| `tools` | map `toolId → Tool` | Model-level tools; key matches `^[a-zA-Z0-9_-]{1,64}$` |
| `custom` | object | Free-form (no nulls) |

`Table` — required: `source`:

| field | type | notes |
|---|---|---|
| `source` | string | Data origin |
| `columns` | `TableColumn[]` | Columns in source order |
| `primary_keys` | string[] | Primary key column names |
| `foreign_keys` | map `id → ForeignKey` | Foreign keys |
| `custom` | object | Free-form (no nulls) |

`TableColumn` — nothing required. Fields: `name` (unique in table), `type` (source type), `size` (integer), `suggested` (`Neo4jType`), `supported` (`Neo4jType[]`, no duplicates), `nullable` (boolean, default `true`), `dimension` (integer|null, for vectors), `custom`.

`ForeignKey` — required: `columns` (string[]), `references` (`ForeignKeyReference`). Optional: `custom`.

`ForeignKeyReference` — required: `table` (referenced table id). Optional: `columns` (string[]), `custom`.

### Mappings — `Mapping` = `oneOf` `NODE` | `QUERY` | `RELATIONSHIP`

Discriminator: `type` const. Common optional fields on all three variants: `id` (string), `depends_on` (id of another mapping in the same list), `custom` (object, no nulls).

Model-wide identification rules:
- Use EITHER property identification (`identifying_properties` + `node_property`) OR column identification (`identifying_columns` + `node_column`) across all mappings in a model — never mix.
- Every mapping of the same node or relationship must have the same `identifying_properties` and `identifying_columns` (ignoring order) as its first mapping.

`NODE` — required: `type`, `node`, `table`, `properties`:

| field | type | notes |
|---|---|---|
| `type` | `"NODE"` | Const |
| `node` | string | Node id in `nodes` |
| `table` | string | Table id in `data_source_tables` |
| `properties` | map `propName → PropertyMapping` | Keys must exist on mapped node |
| `mode` | `MappingMode` | `MERGE` \| `CREATE` |
| `match_label` | string\|null | Label used to match existing nodes |
| `identifying_properties` | string[] | Property names identifying the node (no duplicates) |
| `identifying_columns` | string[] | Source column names identifying the node (virtual graphs; no duplicates) |
| `depends_on`, `id`, `custom` | — | Common optional fields |

`RELATIONSHIP` — required: `type`, `relationship`, `table`:

| field | type | notes |
|---|---|---|
| `type` | `"RELATIONSHIP"` | Const |
| `relationship` | string | Relationship id in `relationships` |
| `table` | string | Table id in `data_source_tables` |
| `from_node_identifier` | `IdentifierMapping[]` | Start node match entries (one per identifying property/column) |
| `to_node_identifier` | `IdentifierMapping[]` | End node match entries (one per identifying property/column) |
| `properties` | map `propName → PropertyMapping` | Keys must exist on mapped relationship |
| `mode` | `MappingMode` | `MERGE` \| `CREATE` |
| `match_label` | string\|null | Label used to match existing relationships |
| `identifying_properties` | string[] | Property names identifying the relationship (no duplicates) |
| `identifying_columns` | string[] | Source column names identifying the relationship (no duplicates) |
| `depends_on`, `id`, `custom` | — | Common optional fields |

`QUERY` — required: `type`, `table`, `query`. Optional: `depends_on`, `id`, `custom`.

`PropertyMapping` — required: `column` (string). Sole field.

`IdentifierMapping` — required: `relationship_column` (string). Optional: `node_property` (string|null), `node_column` (string|null). **Must set exact one** of `node_property` or `node_column`. `node_property` must exist on the relationship's `from`/`to` node.

## Semantic Rules (Beyond JSON Schema)

Enforced by `scripts/validate.py` and the libraries' `Core` validator set:

- **References**: `from.node`/`to.node` exist in `nodes`; constraint/index/mapping `properties` and `identifying_properties` exist on their target node/relationship; mapping `node`/`relationship`/`table` exist; `from_node_identifier`/`to_node_identifier` `node_property` exists on the endpoint node.
- **Constraints**: `EXISTS` and `PROPERTY_TYPE` cover exactly 1 property.
- **Indexes**: `options.type` equals index `type`.
- **Properties**: key non-blank; cannot set both `pattern` and `one_of`.
- **Relationship counts**: cannot combine `count` with `min_count`/`max_count`; all ≥ 0; `min_count <= max_count`.
- **Identifier mappings**: exact one of `node_property` or `node_column`.
- **Mappings consistency**: no mixing property vs column identification across a model; repeat mappings of the same node/relationship match the first mapping's identifying sets.
- **No duplicates**: `aliases`, `labels.implied`, `labels.optional`, index `labels`/`properties`, constraint `properties`, `identifying_properties`/`identifying_columns`, `TableColumn.supported`.
- **Custom data**: no `null` in any map value or list item.
- **Max lengths** (Unicode code points):

| Field | Max code points |
|---|---|
| Model `name` | 256 |
| Model `description` | 65,536 |
| Node / relationship / property `description` | 1,024 |
| Property key (DB name) | 256 |
| Tool `name` | 256 |
| Tool `description` | 1,024 |
| Constraint / index `name` | 800 |

## Upgrading 1.x → 2.0.0

Spec history: `1.0.0` initial → `1.1.0` added `Property.aliases` → `1.2.0` added `custom` on mappings → `2.0.0` removed `Property.name`, replaced mapping `key`/`from_node`/`to_node`, added column identification and `tools`.

Property names diff:

```diff
-schema: "https://neo4j.com/docs/ontology-graph-spec/1.2.0/schema.json"
+schema: "https://neo4j.com/docs/ontology-graph-spec/2.0.0/schema.json"
 nodes:
   person:
     label: Person
     properties:
-      p0:
+      email:
         type: STRING
-        name: email
     constraints:
       person_email_unique:
         type: UNIQUE
-        properties: [p0]
+        properties: [email]
```

Mapping identification diff:

```diff
 - type: NODE
   node: account
   table: accounts
   properties:
     a_id: { column: id }
-  key: [a_id]
+  identifying_properties: [a_id]
 - type: RELATIONSHIP
   relationship: transaction
   table: transactions
-  from_node:
-    label: Account
-    properties:
-      a_id: { column: from_id }
-  to_node:
-    label: Account
-    properties:
-      a_id: { column: to_id }
+  from_node_identifier:
+    - node_property: a_id
+      relationship_column: from_id
+  to_node_identifier:
+    - node_property: a_id
+      relationship_column: to_id
   properties:
     tx_id: { column: id }
-  key: [tx_id]
+  identifying_properties: [tx_id]
```

Notes:
- References inside `custom` are NOT rewritten by automated migration — update manually.
- Writing back to `1.2.0` (or Aura Data Importer `3.0.0`, which pins at `1.2.0`) rejects models using `identifying_columns`, `node_column`, or `tools`. Convert mappings to property identification and remove `tools` first.

## Libraries & Validator Sets

Official v2.0.0 libraries read, write, migrate (1.0.0–2.0.0 + Aura Data Importer 2.3.0–3.0.0), and validate models:

| Platform | Package |
|---|---|
| JVM (Kotlin/Java) | `org.neo4j.spec.graph:ontology-graph-spec:2.0.0` |
| JS / TS | `@neo4j/ontology-graph-spec@2.0.0` |
| Go | `github.com/neo4j/ontology-graph-spec/go/v2@v2.0.0` (note `/v2` path; use `migration.ToGraphSpec` to migrate 1.x) |
| Rust | `ontology-graph-spec` (`cargo add ontology-graph-spec`) |

Library validator sets: `Core` (format rules + released schema URL), `Labelled` (identifier labels + rel endpoints), `Consistent Schema` (unique constraint/index names, no duplicate shorthand+longhand), `Mappable` (full table/column/type checks for import), `Well Constrained` (design hygiene), `All`.

## Publication & Validation

- Versioned schema URL (immutable): `https://neo4j.com/docs/ontology-graph-spec/<version>/schema.json` (`1.0.0`, `1.1.0`, `1.2.0`, `2.0.0`). New document: read `$id` of `/current/schema.json`; never write `/current/`. Existing document: keep its URL unless upgrading. Tagged-but-unpublished versions (not 200) are not used.
- Moving alias: `https://neo4j.com/docs/ontology-graph-spec/current/schema.json` → `2.0.0`
- Fallback (host unreachable): `https://raw.githubusercontent.com/neo4j/ontology-graph-spec/main/ontology-graph-spec.schema.json`

```bash
uv run neo4j-ontology-skill/scripts/validate.py <document.{yaml,yml,json}>
uv run neo4j-ontology-skill/scripts/validate.py <document> --schema <path-or-url>
```

Resolution order: `--schema` (no fallback) → document `schema` URL → `current` alias → repo raw fallback. Validates JSON Schema Draft 2020-12 (`format` stays annotation-only) AND all semantic rules from `format/rules/`. Exit codes: `0` valid · `1` violations · `2` parse/fetch error.

## Examples (v2.0.0)

YAML (`library.ontology.yaml`):

```yaml
schema: "https://neo4j.com/docs/ontology-graph-spec/2.0.0/schema.json"
id: library
version: "1"
name: Library
description: Library domain ontology
nodes:
  author:
    label: Author
    properties:
      id: { type: STRING, key: true }
      name: { type: STRING, must_exist: true }
  book:
    label: Book
    properties:
      isbn: { type: STRING, key: true }
      title: { type: STRING, must_exist: true }
relationships:
  wrote:
    type: WROTE
    from: { node: author, max_count: 1 }
    to: { node: book }
extensions:
  tools:
    books_by_author:
      type: CANONICAL_READ_QUERY
      name: Books by author
      description: List books written by an author.
      query: "MATCH (a:Author {id: $authorId})-[:WROTE]->(b:Book) RETURN b"
      parameters:
        authorId: { type: STRING, description: Author id }
```

JSON (`library.ontology.json`) — equivalent document:

```json
{
  "schema": "https://neo4j.com/docs/ontology-graph-spec/2.0.0/schema.json",
  "id": "library",
  "version": "1",
  "name": "Library",
  "description": "Library domain ontology",
  "nodes": {
    "author": {
      "label": "Author",
      "properties": {
        "id": { "type": "STRING", "key": true },
        "name": { "type": "STRING", "must_exist": true }
      }
    },
    "book": {
      "label": "Book",
      "properties": {
        "isbn": { "type": "STRING", "key": true },
        "title": { "type": "STRING", "must_exist": true }
      }
    }
  },
  "relationships": {
    "wrote": {
      "type": "WROTE",
      "from": { "node": "author", "max_count": 1 },
      "to": { "node": "book" }
    }
  },
  "extensions": {
    "tools": {
      "books_by_author": {
        "type": "CANONICAL_READ_QUERY",
        "name": "Books by author",
        "description": "List books written by an author.",
        "query": "MATCH (a:Author {id: $authorId})-[:WROTE]->(b:Book) RETURN b",
        "parameters": {
          "authorId": { "type": "STRING", "description": "Author id" }
        }
      }
    }
  }
}
```
