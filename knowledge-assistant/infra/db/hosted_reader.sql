-- Read-only database account for the hosted API (deployment stage 02, D29). Idempotent. Run as the database owner
-- by `_tools/hosting.py apply-reader` (./host.sh up, the deployer), with the password in the psql variable
-- :reader_password, sent on stdin (never stored in this file or shown on a command line).
-- If the API were ever compromised, this account can read documents and chunks and nothing else.
SELECT 'CREATE ROLE rag_reader LOGIN'
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'rag_reader') \gexec
ALTER ROLE rag_reader WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS
  PASSWORD :'reader_password';
ALTER ROLE rag_reader SET default_transaction_read_only = on;
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM rag_reader;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM rag_reader;
REVOKE CREATE ON SCHEMA public FROM rag_reader;
SELECT format('GRANT CONNECT ON DATABASE %I TO rag_reader', current_database()) \gexec
GRANT USAGE ON SCHEMA public TO rag_reader;
GRANT SELECT ON documents, chunks TO rag_reader;
