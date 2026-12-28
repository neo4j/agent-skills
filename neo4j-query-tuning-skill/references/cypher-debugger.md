# Cypher Debugger [2026.12]

Disabled by default. Enable per server (dynamic; disabling closes all sessions):

```cypher
CALL dbms.setConfigValue('server.cypher.debugger.enabled', 'true')
```

| Constraint | Detail |
|---|---|
| Privilege (Enterprise) | `CYPHER 25 GRANT DEBUG ON DBMS TO role`; included in `ALL DBMS PRIVILEGES`; `debug.help()` needs none |
| Runtimes | `slotted`, `pipelined`; not `parallel` |
| Deployments | Not clusters, not composite databases |
| Connection | Sessions are server-local → use `bolt://`, not `neo4j://` |
| Memory | Streamed rows queue in `Cypher Debugger` pool, default 10% of max heap |

## Trace a read query

`debug.trace(query, params = {}, filter = {}, config = {}) :: (event :: MAP)` — single call, no session.

```cypher
// limit: 0 → plan only, query not run; operator ids vary per plan
CALL debug.trace(
  'MATCH (p:Person)-[:KNOWS]->(f:Person)
   WITH p.name AS name, f.age AS age
   WHERE age > $minAge
   RETURN name, count(*) AS friends',
  {minAge: 30}, {limit: 0})
YIELD event
UNWIND event.operators AS operator
RETURN operator.id AS id, operator.name AS name, operator.details AS details
```

```cypher
// Rows entering the Filter that it will drop (operator 3 = its input)
CALL debug.trace(
  'MATCH (p:Person)-[:KNOWS]->(f:Person)
   WITH p.name AS name, f.age AS age
   WHERE age > $minAge
   RETURN name, count(*) AS friends',
  {minAge: 30},
  {
    operators: [{id: 3, where: 'age IS NULL OR age <= $minAge'}],
    variables: ['name', 'age'],
    params: {minAge: 30}
  },
  {plan: false, resultRows: 10})
YIELD event
RETURN event
```

| Event `type` | Content |
|---|---|
| `Plan` | Operators, ids, selectable variables |
| `RowData` | Intermediate row: `operatorId`, `rowNumber`, `variables`, `cachedProperties` |
| `Result` | Query result row (only with `config.resultRows`) |
| `EndOfStream` | `stopReason` (`completed`, `limit`), row counts |

- Read queries that return rows only
- Default 100 `RowData` events; reaching `filter.limit` stops the query
- `where` predicates read `filter.params`, not the traced query's params; cannot read the database
- `EXECUTE BOOSTED` on `debug.trace` (part of `ALL DBMS PRIVILEGES`) bypasses `DENY` read/traverse → restrict with `DENY EXECUTE BOOSTED PROCEDURE debug.trace ON DBMS TO role`

## Interactive session

```cypher
CALL debug.startSession() YIELD sessionId RETURN sessionId
```

```cypher
// params: {`cypher.debug`: {sessionId: '<session id>'}}; pauses before first row
CYPHER debugSession=attach
MATCH (p:Person)-[:KNOWS]->(f:Person)
RETURN p.name AS name, count(f) AS friends
```

Attached query and each stream hold their connection until they end → control from a separate connection.

| Procedure | Purpose |
|---|---|
| `debug.query.step()` / `debug.query.continue()` | Advance paused query |
| `debug.query.setBreakpoint()` / `debug.query.setConditionalBreakpoint()` | Break on operator id (from `EXPLAIN`), optionally with predicate |
| `debug.event.stream()` / `debug.query.stream()` | Session events / intermediate rows |
| `debug.session.grantUser()` | Give another user a role in the session |

Signatures: `CALL debug.help('procedure-api')`; list topics with `CALL debug.help() YIELD topic, title`.
