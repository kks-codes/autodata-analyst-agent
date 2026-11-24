TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "query_database",
            "description": (
                "Look up numbers in the company's sales database. Give it a plain-English "
                "question; it writes and runs a read-only SQL query and returns the columns "
                "and rows (max 100 rows). Use it for totals, counts, averages, rankings and "
                "trends. Do not use it for questions about written documents."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "question": {
                        "type": "string",
                        "description": "The data question in plain English.",
                    }
                },
                "required": ["question"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_documents",
            "description": (
                "Search the company's uploaded documents (PDFs and web pages such as "
                "policies and manuals) for passages related to the question. Returns the best "
                "matching text chunks with a similarity score. Use it for policies, rules and "
                "explanations: anything written in documents rather than stored as numbers."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "question": {
                        "type": "string",
                        "description": "What to look for, in plain English.",
                    }
                },
                "required": ["question"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_python",
            "description": (
                "Run short Python code for calculations or charts. The variable `data` holds "
                "the rows of the most recent query_database result as a list of dicts (it is "
                "None if no query has run yet). Rules: only import math, statistics, datetime, "
                "decimal, collections or itertools. No file access. Do not import json: data is already loaded and ready to use.. Use print() to show "
                "results. Use f-strings, never .format(). For charts call "
                "bar_chart(labels, values, title='', xlabel='', ylabel='') or "
                "line_chart(labels, values, title='', xlabel='', ylabel=''): max 3 charts, "
                "200 points each. Never import matplotlib or pandas."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "code": {"type": "string", "description": "The Python code to run."}
                },
                "required": ["code"],
            },
        },
    },
]