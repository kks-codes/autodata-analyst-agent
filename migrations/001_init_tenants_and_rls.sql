CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS tenants (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name        TEXT NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS sales (
    id          BIGSERIAL PRIMARY KEY,
    tenant_id   UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    product     TEXT NOT NULL,
    amount      NUMERIC(12, 2) NOT NULL,
    sold_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Row-Level Security: Postgres blocks all access to this table
-- until a policy below explicitly allows it.
ALTER TABLE sales ENABLE ROW LEVEL SECURITY;

-- Only allow a row to be seen if its tenant_id matches the tenant
-- our Python code set for this connection (app.current_tenant).
CREATE POLICY tenant_isolation_sales ON sales
    USING (tenant_id = current_setting('app.current_tenant', true)::uuid);

-- Without this, the table owner could bypass the policy above by default.
ALTER TABLE sales FORCE ROW LEVEL SECURITY;

INSERT INTO tenants (id, name) VALUES
    ('11111111-1111-1111-1111-111111111111', 'Acme Corp'),
    ('22222222-2222-2222-2222-222222222222', 'Globex Inc')
ON CONFLICT DO NOTHING;

INSERT INTO sales (tenant_id, product, amount) VALUES
    ('11111111-1111-1111-1111-111111111111', 'Widget A', 199.99),
    ('11111111-1111-1111-1111-111111111111', 'Widget B', 49.50),
    ('22222222-2222-2222-2222-222222222222', 'Gadget X', 899.00);