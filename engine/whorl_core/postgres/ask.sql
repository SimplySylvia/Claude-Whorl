-- What Whorl asks a PostgreSQL server. It changes nothing, reads no row of a table of yours, and runs no query of the app: it only
-- reads the server's own catalog and statistics, and asks how each query would be done.
-- psql prints one line of JSON. Works from PostgreSQL 13 on. Ways of doing a query need 16.

BEGIN TRANSACTION READ ONLY;
SET LOCAL statement_timeout = '30s';
SET LOCAL lock_timeout = '2s';

DO $whorl$
DECLARE
  home text := (SELECT quote_ident(n.nspname) FROM pg_extension e JOIN pg_namespace n ON n.oid = e.extnamespace WHERE e.extname = 'pg_stat_statements');
  asked record;
  way json;
  found jsonb := '[]';
  since timestamptz;
  why text := 'missing';
BEGIN
  IF home IS NOT NULL THEN
    FOR asked IN EXECUTE format(
      'SELECT query, sum(calls)::bigint AS calls, sum(total_exec_time) AS total, max(max_exec_time) AS slowest
       FROM %s.pg_stat_statements
       WHERE dbid = (SELECT oid FROM pg_database WHERE datname = current_database())
         AND query ~* ''^\s*(/\*.*?\*/\s*)?(select|insert|update|delete|with|merge)\M''
         AND query !~* ''\m(pg_catalog|information_schema|pg_[a-z_]+)\M''
       GROUP BY query ORDER BY total DESC, query LIMIT 500', home)
    LOOP
      way := NULL;
      -- A plan for any value, made without running the query. One with a semicolon could hold a second statement.
      IF current_setting('server_version_num')::int >= 160000 AND position(';' in asked.query) = 0 THEN
        BEGIN
          EXECUTE 'EXPLAIN (GENERIC_PLAN, FORMAT JSON) ' || asked.query INTO way;
        EXCEPTION WHEN OTHERS THEN
          way := NULL;
        END;
      END IF;
      found := found || jsonb_build_object('sql', asked.query, 'calls', asked.calls, 'total_ms', asked.total,
                                           'slowest_ms', asked.slowest, 'way', way);
    END LOOP;
    why := '';
    BEGIN
      EXECUTE format('SELECT stats_reset FROM %s.pg_stat_statements_info', home) INTO since;
    EXCEPTION WHEN undefined_table THEN
      since := NULL;
    END;
  END IF;
  PERFORM set_config('whorl.found', jsonb_build_object('queries', found, 'since', since, 'no_queries', why)::text, true);
EXCEPTION WHEN object_not_in_prerequisite_state OR insufficient_privilege THEN
  PERFORM set_config('whorl.found', jsonb_build_object('queries', '[]'::jsonb, 'since', NULL, 'no_queries', SQLERRM)::text, true);
END
$whorl$;

SELECT current_setting('whorl.found')::jsonb || jsonb_build_object(
  'version', current_setting('server_version'),
  'now', now(),
  'tables', (
    SELECT coalesce(jsonb_agg(jsonb_build_object(
      'schema', n.nspname,
      'name', c.relname,
      'rows', coalesce(nullif(greatest(c.reltuples, 0), 0), s.n_live_tup, 0)::bigint,
      'read_whole', coalesce(s.seq_scan, 0),
      'read_by_index', coalesce(s.idx_scan, 0),
      'columns', (
        SELECT coalesce(jsonb_agg(jsonb_build_array(a.attname, format_type(a.atttypid, a.atttypmod), NOT a.attnotnull) ORDER BY a.attnum), '[]')
        FROM pg_attribute a WHERE a.attrelid = c.oid AND a.attnum > 0 AND NOT a.attisdropped),
      'indexes', (
        SELECT coalesce(jsonb_agg(jsonb_build_object(
          'kind', CASE WHEN i.indisprimary THEN 'primary key' WHEN i.indisunique THEN 'unique' ELSE 'index' END,
          'how', m.amname,
          'columns', (SELECT jsonb_agg(pg_get_indexdef(i.indexrelid, k, true) ORDER BY k) FROM generate_series(1, i.indnkeyatts) k),
          'part', i.indpred IS NOT NULL,
          'valid', i.indisvalid,
          'used', coalesce(u.idx_scan, 0)) ORDER BY i.indisprimary DESC, i.indisunique DESC, x.relname), '[]')
        FROM pg_index i
        JOIN pg_class x ON x.oid = i.indexrelid
        JOIN pg_am m ON m.oid = x.relam
        LEFT JOIN pg_stat_user_indexes u ON u.indexrelid = i.indexrelid
        WHERE i.indrelid = c.oid)
    ) ORDER BY n.nspname, c.relname), '[]')
    FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace
    LEFT JOIN pg_stat_user_tables s ON s.relid = c.oid
    WHERE c.relkind IN ('r', 'p') AND NOT c.relispartition
      AND n.nspname !~ '^pg_' AND n.nspname <> 'information_schema'
      AND has_schema_privilege(n.oid, 'USAGE'))
);
ROLLBACK;
