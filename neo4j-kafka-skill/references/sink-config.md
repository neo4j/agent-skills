# Neo4j Kafka Sink Connector — Full Config Reference

Source: [neo4j.com/docs/kafka/current/](https://neo4j.com/docs/kafka/current/)

## Common / Connection Properties

| Property | Type | Default | Description |
|---|---|---|---|
| `connector.class` | STRING | — | `org.neo4j.connectors.kafka.sink.Neo4jConnector` |
| `topics` | STRING | — | Comma-separated list of Kafka topics to consume |
| `neo4j.uri` | STRING | — | Connection URI (`neo4j://`, `neo4j+s://`, `bolt://`, `bolt+s://`) |
| `neo4j.database` | STRING | — (home database) | Target database name; set explicitly |
| `neo4j.authentication.type` | STRING | `BASIC` | `BASIC` \| `BEARER` \| `KERBEROS` \| `CUSTOM` \| `NONE` |
| `neo4j.authentication.basic.username` | STRING | — | Username (BASIC auth) |
| `neo4j.authentication.basic.password` | PASSWORD | — | Password (BASIC auth) |
| `neo4j.authentication.bearer.token` | PASSWORD | — | Bearer token |
| `neo4j.authentication.kerberos.ticket` | PASSWORD | — | Kerberos base64 ticket |
| `neo4j.connection-timeout` | DURATION | `30s` | Max time to establish connection |
| `neo4j.pool.max-connection-pool-size` | INT | `100` | Connection pool max size |
| `neo4j.pool.connection-acquisition-timeout` | DURATION | `60s` | Max wait for pool connection |
| `neo4j.pool.idle-time-before-connection-test` | DURATION | no test | Idle time before liveness test |
| `neo4j.pool.max-connection-lifetime` | DURATION | `1h` | Max connection lifetime |
| `neo4j.batch-size` | INT | `1000` | Messages per write batch |
| `neo4j.batch-timeout` | DURATION | `0s` | Max wait to fill batch (0=no wait) |
| `neo4j.max-batched-queries` | INT | `50` | Max subqueries per batch (native batching strategy) |

Batching strategy: APOC Core (`apoc.cypher.doIt`) when available, otherwise native subqueries capped by `neo4j.max-batched-queries`.

## Cypher Strategy Properties

| Property | Type | Default | Description |
|---|---|---|---|
| `neo4j.cypher.topic.<TOPIC>` | STRING | — | Cypher query for named topic |
| `neo4j.cypher.bind-value-as` | STRING | `__value` | Variable name for message value |
| `neo4j.cypher.bind-key-as` | STRING | `""` | Variable name for message key (empty=disabled) |
| `neo4j.cypher.bind-header-as` | STRING | `""` | Variable name for message headers |
| `neo4j.cypher.bind-timestamp-as` | STRING | `__timestamp` | Variable name for message timestamp |
| `neo4j.cypher.bind-value-as-event` | BOOLEAN | `true` | Also bind legacy `event` variable (same value as `__value`, pre-5.1 compat). Set `false` to drop it |

Query is wrapped per batch — effective form: `UNWIND $events AS message WITH message.value AS __value, message.key AS __key, message.header AS __header, message.timestamp AS __timestamp <your query>`. Write the query for a single message; never reference `$events` yourself.

## Pattern Strategy Properties

| Property | Type | Default | Description |
|---|---|---|---|
| `neo4j.pattern.topic.<TOPIC>` | STRING | — | Pattern expression for named topic (one pattern per topic) |
| `neo4j.pattern.bind-value-as` | STRING | `__value` | Variable name for message value |
| `neo4j.pattern.bind-key-as` | STRING | `__key` | Variable name for message key |
| `neo4j.pattern.bind-header-as` | STRING | `__header` | Variable name for message headers |
| `neo4j.pattern.bind-timestamp-as` | STRING | `__timestamp` | Variable name for message timestamp |
| `neo4j.pattern.merge-node-properties` | BOOLEAN | `false` | `true`: merge mapped properties into existing node (`SET +=`); default replaces (`SET =`) |
| `neo4j.pattern.merge-relationship-properties` | BOOLEAN | `false` | Same, for the relationship (relationship patterns) |

Pattern syntax:
- Node: `(:Label{!keyProp, otherProp: field.path})` — at least one `!keyProp` required
- Relationship: `(:Label{!id})-[:TYPE{prop}]->(:Label{!id})` — optional `!key` on the relationship (real `RELATIONSHIP KEY` constraint only on Enterprise 5.7+/Aura)
- `!prop` = MERGE key; `*` = all fields; `-prop` = exclude (no mixing with inclusions); `prop: path` = map from nested field; explicit refs `__key.x`, `__value.x`, `__header.x`, `__timestamp`
- Tombstone (`value: null`) → detach delete of the node matched by key properties from the message key

## CDC Sink Strategy Properties

| Property | Type | Default | Description |
|---|---|---|---|
| `neo4j.cdc.schema.topics` | STRING | — | Topics for CDC schema sub-strategy |
| `neo4j.cdc.source-id.topics` | STRING | — | Topics for CDC source-id sub-strategy |
| `neo4j.cdc.source-id.label-name` | STRING | `SourceEvent` | Label added to merged nodes |
| `neo4j.cdc.source-id.property-name` | STRING | `sourceId` | Property storing source elementId |
| `neo4j.cdc.strict-mode` | BOOLEAN | `false` | 6.1+: fail on unappliable events instead of absorbing them (creates→merges, missing-entity ops ignored). Requires `neo4j.eos-offset-label`. Failures are retried by Kafka Connect, not DLQ'd |

Requirements: events from a matching source connector version (or legacy Streams plugin), schema-capable value converter. Schema sub-strategy: create the source's key constraints on the target for uniqueness guarantees and index-backed lookups.

## CUD Strategy Properties

| Property | Type | Default | Description |
|---|---|---|---|
| `neo4j.cud.topics` | STRING | — | Topics with CUD-formatted messages |

CUD messages: `type` (`node` | `relationship`) and `op` (`create` | `update` | `merge` | `delete`) mandatory. `ids` optional for `create`; `properties` optional for `delete`; `detach` (node `delete`, default `false`). Relationships also need `rel_type`, `from`, `to` (each with `labels`/`ids`, optional `op`: `match` default or `merge`). Field table: [CUD docs](https://neo4j.com/docs/kafka/current/sink/cud/).

```json
{"type": "node", "op": "merge", "labels": ["Person"], "ids": {"id": 1}, "properties": {"name": "Alice"}}
{"type": "relationship", "op": "create", "rel_type": "KNOWS",
 "from": {"labels": ["Person"], "ids": {"id": 1}},
 "to": {"labels": ["Person"], "ids": {"id": 2}},
 "properties": {"since": 2020}}
```

## Exactly-Once Semantics

| Property | Type | Default | Description |
|---|---|---|---|
| `neo4j.eos-offset-label` | STRING | — | Label for offset tracking node (enables EOS when set) |
| `neo4j.eos-offset-auto-constraint` | BOOLEAN | `false` | 6.x only: create the offset constraint at task start (connector user needs privileges) |

Required constraint before enabling:
```cypher
CREATE CONSTRAINT kafka_offset_key IF NOT EXISTS
FOR (n:__KafkaOffset)
REQUIRE (n.strategy, n.topic, n.partition) IS NODE KEY;

// Community Edition: NODE KEY unsupported — use composite uniqueness
CREATE CONSTRAINT kafka_offset_key IF NOT EXISTS
FOR (n:__KafkaOffset)
REQUIRE (n.strategy, n.topic, n.partition) IS UNIQUE;
```

Default (no EOS): at-least-once — ensure Cypher is idempotent.

## Error Handling

| Property | Type | Default | Description |
|---|---|---|---|
| `errors.tolerance` | STRING | `none` | `none` (stop on error) \| `all` (skip + continue) |
| `errors.log.enable` | BOOLEAN | `false` | Log error details |
| `errors.log.include.messages` | BOOLEAN | `false` | Include topic/partition/offset in logs |
| `errors.deadletterqueue.topic.name` | STRING | `""` | DLQ topic (empty = no DLQ) |
| `errors.deadletterqueue.context.headers.enable` | BOOLEAN | `false` | Add `__connect.errors.*` headers to DLQ |
| `errors.deadletterqueue.topic.replication.factor` | INT | `3` | DLQ topic replication; `3` needs 3+ brokers — set `1` on single-broker clusters |

## Schema / Converter Properties

Set on the connector config (not neo4j-specific — standard Kafka Connect):

```json
{
  "key.converter": "org.apache.kafka.connect.json.JsonConverter",
  "key.converter.schemas.enable": "false",
  "value.converter": "org.apache.kafka.connect.json.JsonConverter",
  "value.converter.schemas.enable": "false"
}
```

For Avro with schema registry:
```json
{
  "value.converter": "io.confluent.connect.avro.AvroConverter",
  "value.converter.schema.registry.url": "https://schema-registry:8081"
}
```

## Complete Sink Example — Production Cypher with EOS + DLQ

```json
{
  "name": "neo4j-person-sink",
  "connector.class": "org.neo4j.connectors.kafka.sink.Neo4jConnector",
  "topics": "person-events",
  "neo4j.uri": "neo4j+s://instance.databases.neo4j.io:7687",
  "neo4j.authentication.type": "BASIC",
  "neo4j.authentication.basic.username": "neo4j",
  "neo4j.authentication.basic.password": "${file:/secrets/neo4j.properties:password}",
  "neo4j.database": "neo4j",
  "neo4j.batch-size": "1000",
  "neo4j.cypher.bind-value-as": "__value",
  "neo4j.cypher.topic.person-events":
    "MERGE (p:Person {id: __value.id}) SET p += __value",
  "neo4j.eos-offset-label": "__KafkaOffset",
  "errors.tolerance": "all",
  "errors.log.enable": "true",
  "errors.log.include.messages": "true",
  "errors.deadletterqueue.topic.name": "neo4j-person-dlq",
  "errors.deadletterqueue.context.headers.enable": "true",
  "errors.deadletterqueue.topic.replication.factor": "3",
  "key.converter": "org.apache.kafka.connect.json.JsonConverter",
  "key.converter.schemas.enable": "false",
  "value.converter": "org.apache.kafka.connect.json.JsonConverter",
  "value.converter.schemas.enable": "false"
}
```

DLQ replication factor `3` assumes 3+ brokers; on a single-broker dev cluster set it to `"1"`.
