// ChronoGraph Week 2 Cypher Audit Queries
// Paste into Neo4j Browser (http://127.0.0.1:7474) after running `python pipelines/neo4j_graph.py --inject`

// 1. Verify strict timestamps exist on every node and edge (expected: 0 missing)
MATCH (n)
WHERE n.timestamp IS NULL
RETURN count(n) AS nodes_missing_timestamp;

MATCH ()-[r]->()
WHERE r.timestamp IS NULL
RETURN count(r) AS edges_missing_timestamp;

// 2. View full chronological subgraph ordered from earliest to latest event
MATCH (s:Entity)-[r]->(o:Entity)
WHERE type(r) <> 'EVIDENCED_BY'
RETURN s.name AS subject,
       s.entity_type AS subject_type,
       type(r) AS relation,
       o.name AS object,
       o.entity_type AS object_type,
       r.timestamp_iso AS timestamp,
       r.source_type AS source,
       r.evidence_quote AS evidence_quote
ORDER BY r.timestamp ASC;

// 3. Trace engineers and code/proposal history connected to PEP-703 over time
MATCH (p:Person)-[r]->(target:Entity)
WHERE target.name IN ['PEP-703', 'Free-Threaded Python', 'Global Interpreter Lock (GIL)']
RETURN p.name AS engineer,
       type(r) AS action,
       target.name AS target,
       r.timestamp_iso AS timestamp,
       r.source_id AS source_id,
       r.evidence_quote AS quote
ORDER BY r.timestamp ASC;

// 4. Activity count grouped by year and relationship type
MATCH (:Entity)-[r]->(:Entity)
RETURN r.year AS year, type(r) AS relation, count(r) AS edges
ORDER BY year ASC, edges DESC;
