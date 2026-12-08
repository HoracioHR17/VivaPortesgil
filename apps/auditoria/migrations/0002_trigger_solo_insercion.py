from django.db import migrations

CREAR = """
CREATE FUNCTION auditoria_solo_insercion() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION 'La auditoria no se modifica ni se elimina';
END $$;
CREATE TRIGGER auditoria_inmutable BEFORE UPDATE OR DELETE ON auditoria
  FOR EACH ROW EXECUTE FUNCTION auditoria_solo_insercion();
"""
BORRAR = "DROP TRIGGER auditoria_inmutable ON auditoria; DROP FUNCTION auditoria_solo_insercion();"


class Migration(migrations.Migration):
    dependencies = [("auditoria", "0001_initial")]
    operations = [migrations.RunSQL(CREAR, BORRAR)]
