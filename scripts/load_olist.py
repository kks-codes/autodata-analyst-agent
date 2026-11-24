import asyncio
import getpass
from decimal import Decimal
from pathlib import Path

import asyncpg
import pandas as pd

DATA = Path("data/olist")
ACME = "11111111-1111-1111-1111-111111111111"
GLOBEX = "22222222-2222-2222-2222-222222222222"

# column name + kind: s = text, int = integer, num = money, ts = timestamp
COLS = {
    "customers": [("customer_id", "s"), ("customer_unique_id", "s"),
                  ("customer_city", "s"), ("customer_state", "s")],
    "orders": [("order_id", "s"), ("customer_id", "s"), ("order_status", "s"),
               ("order_purchase_timestamp", "ts"), ("order_approved_at", "ts"),
               ("order_delivered_carrier_date", "ts"),
               ("order_delivered_customer_date", "ts"),
               ("order_estimated_delivery_date", "ts")],
    "order_items": [("order_id", "s"), ("order_item_id", "int"), ("product_id", "s"),
                    ("seller_id", "s"), ("shipping_limit_date", "ts"),
                    ("price", "num"), ("freight_value", "num")],
    "order_payments": [("order_id", "s"), ("payment_sequential", "int"),
                       ("payment_type", "s"), ("payment_installments", "int"),
                       ("payment_value", "num")],
    "order_reviews": [("review_id", "s"), ("order_id", "s"), ("review_score", "int"),
                      ("review_creation_date", "ts"),
                      ("review_answer_timestamp", "ts")],
    "products": [("product_id", "s"), ("product_category_name", "s"),
                 ("product_category_name_english", "s"), ("product_weight_g", "int"),
                 ("product_length_cm", "int"), ("product_height_cm", "int"),
                 ("product_width_cm", "int")],
    "sellers": [("seller_id", "s"), ("seller_city", "s"), ("seller_state", "s")],
}


def read(name):
    return pd.read_csv(DATA / name)


def convert(v, kind):
    if v is None or pd.isna(v):
        return None
    if isinstance(v, pd.Timestamp):
        return v.to_pydatetime()
    if kind == "int":
        return int(v)
    if kind == "num":
        return Decimal(str(v))
    return v


def build_frames():
    customers = read("olist_customers_dataset.csv")
    # THE TENANT SPLIT: customers from Sao Paulo (SP) = Acme, everyone else = Globex
    customers["tenant_id"] = customers["customer_state"].map(
        lambda s: ACME if s == "SP" else GLOBEX
    )
    cust_tenant = dict(zip(customers["customer_id"], customers["tenant_id"]))

    orders = read("olist_orders_dataset.csv")
    orders["tenant_id"] = orders["customer_id"].map(cust_tenant)
    order_tenant = dict(zip(orders["order_id"], orders["tenant_id"]))

    def by_order(df):
        df = df.copy()
        df["tenant_id"] = df["order_id"].map(order_tenant)
        return df

    items = by_order(read("olist_order_items_dataset.csv"))
    payments = by_order(read("olist_order_payments_dataset.csv"))
    reviews = by_order(read("olist_order_reviews_dataset.csv"))  

    # each tenant gets copies of only the products and sellers that its orders used
    products = read("olist_products_dataset.csv").merge(
        read("product_category_name_translation.csv"),
        on="product_category_name", how="left",
    )
    sellers = read("olist_sellers_dataset.csv")
    products = items[["tenant_id", "product_id"]].drop_duplicates().merge(
        products, on="product_id", how="inner")
    sellers = items[["tenant_id", "seller_id"]].drop_duplicates().merge(
        sellers, on="seller_id", how="inner")

    frames = {
        "customers": customers, "orders": orders, "order_items": items,
        "order_payments": payments, "order_reviews": reviews,
        "products": products, "sellers": sellers,
    }
    for name, df in frames.items():
        orphans = df["tenant_id"].isna().sum()
        if orphans:
            print(f"  {name}: skipping {orphans} rows with no matching order")
        frames[name] = df.dropna(subset=["tenant_id"]).copy()
    return frames


async def insert(conn, table, df):
    cols = COLS[table]
    for c, k in cols:
        if k == "ts":
            df[c] = pd.to_datetime(df[c], errors="coerce")
    names = ["tenant_id"] + [c for c, _ in cols]
    marks = ", ".join(f"${i + 1}" for i in range(len(names)))
    sql = f"INSERT INTO {table} ({', '.join(names)}) VALUES ({marks})"
    for tid, part in df.groupby("tenant_id"):
        await conn.execute("SELECT set_config('app.current_tenant', $1, false)", tid)
        rows = [
            tuple([tid] + [convert(r[c], k) for c, k in cols])
            for r in part.to_dict("records")
        ]
        for i in range(0, len(rows), 5000):
            await conn.executemany(sql, rows[i:i + 5000])
    print(f"  loaded {table}")


async def main():
    print("Reading CSVs...")
    frames = build_frames()

    url = getpass.getpass("Paste the neondb_owner connection string (hidden), then Enter: ").strip()
    dsn = (url.split("?")[0]
           .replace("postgresql+asyncpg://", "postgresql://")
           .replace("postgres://", "postgresql://"))
    conn = await asyncpg.connect(dsn, ssl="require")

    print("Clearing the 7 Olist tables (so you can re-run this safely)...")
    await conn.execute("TRUNCATE " + ", ".join(COLS))

    print("Loading (this can take several minutes, keep the terminal open)...")
    for table in COLS:
        await insert(conn, table, frames[table])

    print("\nCheck: rows in database vs rows in CSV")
    for tid, name in [(ACME, "Acme"), (GLOBEX, "Globex")]:
        await conn.execute("SELECT set_config('app.current_tenant', $1, false)", tid)
        for table in COLS:
            n = await conn.fetchval(f"SELECT count(*) FROM {table} WHERE tenant_id = $1::uuid", tid)
            expected = int((frames[table]["tenant_id"] == tid).sum())
            flag = "OK" if n == expected else "MISMATCH"
            print(f"  {name:7} {table:15} db={n:7} csv={expected:7} {flag}")
    await conn.close()


asyncio.run(main())