from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

SCHEMA_QUERY = text("""
    SELECT table_name, column_name, data_type
    FROM information_schema.columns
    WHERE table_schema = 'public'
    ORDER BY table_name, ordinal_position
""")


async def fetch_schema(session: AsyncSession) -> str:
    result = await session.execute(SCHEMA_QUERY)

    tables: dict[str, list[str]] = {}
    for row in result:
        tables.setdefault(row.table_name, []).append(
            f"{row.column_name} ({row.data_type})"
        )

    lines = [f"{table}({', '.join(columns)})" for table, columns in tables.items()]
    return "\n".join(lines)
