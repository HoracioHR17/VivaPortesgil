-- Ejecutar como vp_owner despues de cada migrate:
--   psql "$URL_VP_OWNER" -v ON_ERROR_STOP=1 -f scripts/permisos.sql
GRANT USAGE ON SCHEMA public TO vp_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO vp_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO vp_app;
REVOKE UPDATE, DELETE, TRUNCATE ON auditoria FROM vp_app;
REVOKE INSERT, UPDATE, DELETE ON django_migrations FROM vp_app;
