RESET ROLE;

CREATE TABLE api_keys (
  id          BIGSERIAL PRIMARY KEY,
  tenant_id   UUID NOT NULL,
  key_hash    TEXT NOT NULL UNIQUE,
  label       TEXT,
  revoked     BOOLEAN NOT NULL DEFAULT false,
  created_at  TIMESTAMPTZ DEFAULT now()
);

-- app_user must NOT be able to read or write this table directly
REVOKE ALL ON api_keys FROM PUBLIC;
REVOKE ALL ON api_keys FROM app_user;

-- The only door: a function that runs with the owner's rights
CREATE OR REPLACE FUNCTION lookup_tenant_by_key(p_hash TEXT)
RETURNS UUID
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public
AS $$
  SELECT tenant_id FROM api_keys WHERE key_hash = p_hash AND NOT revoked
$$;

REVOKE ALL ON FUNCTION lookup_tenant_by_key(TEXT) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lookup_tenant_by_key(TEXT) TO app_user;