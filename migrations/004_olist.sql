CREATE TABLE IF NOT EXISTS customers (
    tenant_id           UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    customer_id         TEXT NOT NULL,
    customer_unique_id  TEXT NOT NULL,
    customer_city       TEXT,
    customer_state      TEXT,
    PRIMARY KEY (tenant_id, customer_id)
);

CREATE TABLE IF NOT EXISTS orders (
    tenant_id                       UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    order_id                        TEXT NOT NULL,
    customer_id                     TEXT NOT NULL,
    order_status                    TEXT,
    order_purchase_timestamp        TIMESTAMP,
    order_approved_at               TIMESTAMP,
    order_delivered_carrier_date    TIMESTAMP,
    order_delivered_customer_date   TIMESTAMP,
    order_estimated_delivery_date   TIMESTAMP,
    PRIMARY KEY (tenant_id, order_id)
);

CREATE TABLE IF NOT EXISTS order_items (
    tenant_id             UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    order_id              TEXT NOT NULL,
    order_item_id         INTEGER NOT NULL,
    product_id            TEXT NOT NULL,
    seller_id             TEXT NOT NULL,
    shipping_limit_date   TIMESTAMP,
    price                 NUMERIC(10, 2),
    freight_value         NUMERIC(10, 2),
    PRIMARY KEY (tenant_id, order_id, order_item_id)
);

CREATE TABLE IF NOT EXISTS order_payments (
    tenant_id              UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    order_id               TEXT NOT NULL,
    payment_sequential     INTEGER NOT NULL,
    payment_type           TEXT,
    payment_installments   INTEGER,
    payment_value          NUMERIC(10, 2),
    PRIMARY KEY (tenant_id, order_id, payment_sequential)
);

CREATE TABLE IF NOT EXISTS order_reviews (
    tenant_id                UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    review_id                TEXT NOT NULL,
    order_id                 TEXT NOT NULL,
    review_score             SMALLINT,
    review_creation_date     TIMESTAMP,
    review_answer_timestamp  TIMESTAMP
);

CREATE TABLE IF NOT EXISTS products (
    tenant_id                       UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    product_id                      TEXT NOT NULL,
    product_category_name           TEXT,
    product_category_name_english   TEXT,
    product_weight_g                INTEGER,
    product_length_cm               INTEGER,
    product_height_cm               INTEGER,
    product_width_cm                INTEGER,
    PRIMARY KEY (tenant_id, product_id)
);

CREATE TABLE IF NOT EXISTS sellers (
    tenant_id      UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    seller_id      TEXT NOT NULL,
    seller_city    TEXT,
    seller_state   TEXT,
    PRIMARY KEY (tenant_id, seller_id)
);

CREATE INDEX IF NOT EXISTS idx_order_items_product ON order_items (tenant_id, product_id);
CREATE INDEX IF NOT EXISTS idx_order_items_seller  ON order_items (tenant_id, seller_id);
CREATE INDEX IF NOT EXISTS idx_orders_customer     ON orders (tenant_id, customer_id);
CREATE INDEX IF NOT EXISTS idx_orders_purchase     ON orders (tenant_id, order_purchase_timestamp);
CREATE INDEX IF NOT EXISTS idx_reviews_order       ON order_reviews (tenant_id, order_id);

DO $$
DECLARE t TEXT;
BEGIN
  FOREACH t IN ARRAY ARRAY['customers','orders','order_items','order_payments',
                           'order_reviews','products','sellers'] LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('DROP POLICY IF EXISTS tenant_isolation_%s ON %I', t, t);
    EXECUTE format(
      'CREATE POLICY tenant_isolation_%s ON %I USING (tenant_id = current_setting(''app.current_tenant'', true)::uuid)',
      t, t);
    EXECUTE format('GRANT SELECT ON %I TO app_user', t);
  END LOOP;
END $$;