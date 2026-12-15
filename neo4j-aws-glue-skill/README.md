# neo4j-aws-glue-skill

Skill for moving data between AWS Glue and Neo4j / AuraDB with the Neo4j Connector for AWS Glue (custom JDBC connector).

**Covers:**
- Uploading the connector jar to S3 and storing credentials in AWS Secrets Manager
- Creating the Glue custom connector (`org.neo4j.jdbc.Neo4jDriver`, `enableSQLTranslation=true`) and connection
- Blueprint schema required before imports
- Glue Studio Visual ETL jobs: import nodes, import relationships (`Start_TYPE_End` virtual tables), export to S3
- Re-run and key-choice safety checks (duplicates, element IDs across databases)
- Troubleshooting `Glue ETL Marketplace` errors

**Version / Compatibility:**
- Connector: `neo4j-aws-glue` 1.7.x (Neo4j JDBC driver 6.15.x)
- AWS Glue: 5.0+ (Java 17)
- Neo4j: 5.x, 2025.x, AuraDB

**Not covered:**
- Glue PySpark scripts with the Neo4j Spark connector → `neo4j-spark-skill`
- Bolt Java driver application code → `neo4j-driver-java-skill`
- Neo4j JDBC outside Glue → [JDBC manual](https://neo4j.com/docs/jdbc-manual/current/)
- Cypher authoring → `neo4j-cypher-skill`
- `LOAD CSV` / `neo4j-admin import` → `neo4j-import-skill`

**Install:**
```bash
npx skills add https://github.com/neo4j/agent-skills --skill neo4j-aws-glue-skill
```

Or paste this link into your coding assistant:
https://github.com/neo4j/agent-skills/tree/main/neo4j-aws-glue-skill
