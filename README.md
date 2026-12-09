# AutoData Analyst Agent

An autonomous data analyst agent built from scratch. Ask a question in plain English; the agent decides whether to query a database, search documents, or run Python for calculations and charts, and answers.

The tool-use loop is hand-written Python. Its built from scratch without pre-built frameworks.

## What it does

- **SQL tool:** the LLM writes a read-only query, which is validated and run with a timeout and a row cap.
- **Document search:** passages are embedded (fastembed, `BAAI/bge-small-en-v1.5`) and stored in Postgres with pgvector.
- **Python tool:** LLM-written code runs in a restricted subprocess, used for calculations and charts.
- **Streaming UI:** a Gradio app shows progress ("Using tool: ..."), the answer, charts, and remembers the last few turns.

## Tech Stack

Python 3.13, FastAPI, async SQLAlchemy + asyncpg, Postgres (Neon) with pgvector, Groq (`openai/gpt-oss-120b`), Gradio.

## How a question flows

1. Gradio sends the question, the last 6 chat turns, and an API key to `/chat/stream`.
2. FastAPI hashes the key, finds the tenant, and applies a rate limit (6 questions/minute per tenant).
3. The agent loop (`app/agent/loop.py`) calls the LLM with a tool list. If the LLM requests a tool, the loop runs it, appends the result to the conversation, and calls the LLM again. It stops when the LLM answers without a tool call, or after 6 rounds.
4. The answer and any charts stream back to the browser.

## Multi-tenancy

Every data table has a `tenant_id`. Postgres Row-Level Security is enabled and forced, with one policy per table. The app connects as `app_user`, which cannot bypass RLS and only has `SELECT` on the data tables. API keys are stored only as hashes, and `app_user` can only call a lookup function, not read the keys table.

## Demo data

The [Olist Brazilian E-Commerce dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) (orders, items, payments, reviews, products, sellers). Please see the dataset page for its license; it is not included in this repo.

**The tenant split is artificial.** Olist has no companies, so the two tenants (Acme, Globex) are an artificial split by customer state, used to test isolation.

## Testing

- **Attack tests** (`python -m app.tools.attack_tests`): 33 checks covering the Python sandbox, the SQL validator, and database permissions (for example, one tenant cannot see another's rows and `app_user` cannot write). All pass.
- **Answer check** (`scripts/answer_check.py`): 11 questions whose true answers were computed directly in SQL.
  - First run: **9 of 11 correct.** One answer was wrong because my data note defined "delivery time" incorrectly, and one request failed with a server error.
  - After fixing the note: **11 of 11 correct.**
  - Caveat: the questions were seen before the note was fixed, so this shows the agent works on tested questions, not its accuracy on unseen ones.


## Run it locally

1. Create a Python 3.13 virtual environment and run `pip install -r requirements.txt`.
2. Create a free Neon Postgres project and a Groq API key. Put your settings in `.env` (see `app/core/config.py` for the names). `.env` is git-ignored.
3. Run the SQL files in `migrations/` in order in the Neon SQL editor, then run `python -m app.core.security` to create API keys.
4. Download the Olist CSVs into `data/olist/` and run `python scripts/load_olist.py`.
5. Start the API: `uvicorn app.main:app --reload`
6. Start the UI: `python frontend/gradio_app.py`, then paste an API key in the browser.

## Project by

Karen Shreya -- BCA Data Science Honours, SRM Institute of Science and Technology