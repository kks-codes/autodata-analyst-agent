import re

from groq import AsyncGroq
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.schema import fetch_schema

settings = get_settings()
client = AsyncGroq(api_key=settings.groq_api_key)

MAX_ROWS = 100
DATA_NOTES = """- About the data (a Brazilian online marketplace, 2016-2018):
  * Money is in Brazilian reais (R$).
  * Sales/revenue = SUM(order_items.price). Shipping is order_items.freight_value; add it only if asked for totals including shipping.
  * Never join order_items and order_payments in one query without aggregating each first, because it duplicates rows and inflates sums.
  * For sales or revenue, leave out orders with status 'canceled' or 'unavailable', unless the question is about those orders.
  * Always show product categories using products.product_category_name_english (the other column is Portuguese).
  * Count unique people with customers.customer_unique_id; one person can have several customer_id values.
  * When an order was placed = orders.order_purchase_timestamp. Delivery time = order_delivered_customer_date minus order_purchase_timestamp, in days. An order is late when order_delivered_customer_date is after order_estimated_delivery_date. Only use orders that have a delivered date.
  * order_status values: delivered, shipped, canceled, unavailable, invoiced, processing, created, approved.
  * review_score is 1 to 5 in order_reviews.
  * The tables `sales` and `documents` are not part of this dataset. Never use them in SQL."""

FORBIDDEN = re.compile(
        r"\b(insert|update|delete|drop|alter|create|truncate|grant|revoke|copy|"
    r"call|do|execute|set_config|dblink|into|lookup_tenant_by_key)\b|\bpg_\w+",
    re.IGNORECASE,
)


class UnsafeSQLError(Exception):
    pass


def clean_llm_sql(raw: str) -> str:
    raw = raw.strip()
    raw = re.sub(r"^```(?:sql)?", "", raw, flags=re.IGNORECASE).strip()
    raw = re.sub(r"```$", "", raw).strip()
    return raw


def validate_select(sql: str) -> str:
    sql = sql.strip().rstrip(";").strip()
    if ";" in sql:
        raise UnsafeSQLError("Only a single statement is allowed.")
    if not re.match(r"^(select|with)\b", sql, re.IGNORECASE):
        raise UnsafeSQLError("Only SELECT queries are allowed.")
    if FORBIDDEN.search(sql):
        raise UnsafeSQLError("Query contains a forbidden keyword or function.")
    return sql


async def generate_sql(question: str, schema: str) -> str:
    system_prompt = (
        "You are a PostgreSQL expert. Convert the user's question into ONE "
        "read-only SQL query.\n"
        "Rules:\n"
        "- Return only the SQL. No explanation, no markdown.\n"
        "- Only SELECT queries are allowed.\n"
        "- Use only these tables and columns:\n"
        f"{schema}\n"
        f"{DATA_NOTES}\n"
        "- Do not filter by tenant_id. The database already restricts rows "
        "to the current company."
    )
    response = await client.chat.completions.create(
        model=settings.groq_model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": question},
        ],
        temperature=0,
    )
    return clean_llm_sql(response.choices[0].message.content)


async def run_sql_tool(session: AsyncSession, question: str) -> dict:
    schema = await fetch_schema(session)
    sql = validate_select(await generate_sql(question, schema))

    await session.execute(text("SET LOCAL statement_timeout = 5000"))
    result = await session.execute(text(sql))

    columns = list(result.keys())
    rows = [list(row) for row in result.fetchmany(MAX_ROWS)]
    return {"sql": sql, "columns": columns, "rows": rows}