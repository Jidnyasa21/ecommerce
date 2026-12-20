# Everyday Edit — E-commerce Store with RAG

A working test storefront with a searchable catalogue, persistent cart, customer accounts, checkout, order tracking, staff controls, and a shopping assistant that cites product records and policy text.

## Run

**Windows:** Unzip and double-click **Start Everyday Edit.bat**. Or run **py app.py** from this folder. The store opens itself at **http://127.0.0.1:8000**.  
**Mac/Linux:** **python3 app.py**.

Requires **Python 3.10+**. No terminal setup, package install, account, model download, or API key. Keep the launcher window open while using the store. For an occupied port, run **py app.py --port 8001**.

## Try the flow

1. Find **Studio Desk Lamp**, add it to your bag, then create a demo account to place a test order. You do not need a real email address, card, shipping address, or personal details.
2. Open **Ask the store** and try **“desk lamp under ₹2,000”** or **“what is the return policy?”** Click a numbered source to see the matching catalogue item or policy.
3. Open **Orders** for the persisted timeline. To try staff controls, run **py app.py --admin** once and set a separate demo login when prompted. Sign in with that account and use **Staff** to move the test order from Confirmed to Packed, Shipped, and Delivered.

## How it works

- **Web:** HTML, CSS, vanilla JavaScript, original SVG product art. JavaScript calls the same-origin JSON API; HTML only displays server responses.
- **Backend:** Python standard library HTTP server, SQLite, server-side sessions and role checks, salted scrypt password hashes, CSRF checks and parameterized queries. A guest bag survives a refresh and merges into the account on sign-in.
- **Checkout:** The server computes the price and shipping from stored data. It updates available stock, creates an order and line items, and clears the bag in one transaction. A retry with the same checkout key returns the same order. Two shoppers attempting to buy the last unit can produce only one order.
- **Retrieval-augmented assistant:** Catalogue records (including current price/stock) and policy texts form the source corpus. BM25 ranks candidates after budget filtering; a more specific term must match when available. The answer renderer combines source excerpts and structured facts, adds citations, and abstains on unsupported questions. No external LLM or embedding service is used. This is deterministic retrieval-augmented generation, not a general conversational assistant.
- **Limits:** Test orders only, no payment processing or actual shipping. Local educational app using HTTP on loopback and a SQLite file. Do not put Python's development server on the public internet. This is not a static Vercel build; a public deployment would require a production web server, HTTPS and durable database storage.

## Verify

Run **py -m unittest discover -s tests -v**. Tests use fresh temporary SQLite databases and real HTTP requests. Coverage includes static files, auth/CSRF, account/cart persistence, checkout idempotency, two shoppers racing for the last item, role-checked staff status updates, and 12 hand-written questions checking source matches, citation grounding, and abstention. These questions are a fixture, not a broad language benchmark.

All local shop data is saved to **everyday-edit.sqlite**. It is ignored by Git. No credentials, database, real transaction data, or personal images are included in the project.
