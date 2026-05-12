# Vision-to-Cart (MCP Commerce Demo)

Python stack: **MCP server** (orchestrator + tools), **Streamlit** UI with progressive steps, **Ollama** (`llama3.2` + `llava`), **DuckDuckGo** web snippets, local **`inputs/catalog.json`** eyewear catalog.

## Setup

```powershell
cd vision_cart
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Copy **`.env.example`** to **`.env`** and set `MAGRABI_DATABASE_URL`. Variables are loaded automatically via `python-dotenv` (see `vision_cart/config.py`). **`.env` is gitignored** — do not commit credentials.

Or use **`run_app.ps1`** from the project folder (creates `.venv`, installs deps, starts Streamlit).

**Host name:** `postgres://…@db:5432/…` works only **inside Docker Compose** (service name `db`). On your machine use **`localhost`** (or `127.0.0.1`) if port `5432` is published to the host.

### Offline mode

If **Ollama is not installed or not running**, the app still runs:

- **Images:** Pillow-based color/layout heuristic caption (no GPU).
- **Text:** keyword fallbacks instead of JSON from Llama.

Pull models when you install [Ollama](https://ollama.com) (optional, improves quality):

```bash
ollama pull llama3.2
ollama pull llava
```

Optional environment variables:

- `OLLAMA_HOST` — default `http://127.0.0.1:11434`
- `VISION_CART_TEXT_MODEL` — default `llama3.2`
- `VISION_CART_VISION_MODEL` — default `llava`

### Live Saleor catalog (magrabi-ecom-services + doctorm-storefront)

When `MAGRABI_DATABASE_URL` or `DATABASE_URL` is set, products are loaded by SQL from the Saleor PostgreSQL used by **magrabi-ecom-services** (tables such as `product_product`, `product_productmedia`, `product_productvariant`, `product_brand`). Ranking uses product name, brand, `search_document`, and description text — **no GraphQL**.

You must also set:

- `STOREFRONT_BASE_URL` — same idea as `NEXT_PUBLIC_BASE_URL` in **doctorm-storefront** (PDP pattern `/product/<slug>/<variantId>`).
- `MAGRABI_MEDIA_BASE_URL` — root URL that prefixes relative paths stored in `product_productmedia.image` (Saleor `MEDIA_URL` / CDN / Azure blob root — whatever resolves uploaded media in your environment).

Optional: `MAGRABI_CATALOG_LIMIT` (default `5000`).

Reference SQL: `inputs/saleor_product_fetch.sql`.

## Run UI

```bash
streamlit run streamlit_app.py --server.port 8501
```

Smoke test (no Ollama):

```bash
python smoke_test.py
```

## Run MCP server (stdio)

Use with MCP-compatible clients (e.g. Cursor MCP config pointing at this repo):

```bash
python mcp_server.py
```

Tools exposed: product search, image understanding, web search, recommendations, full image/NL orchestration.

## Submission extras

- Place demo images under `inputs/` as needed.
- Record the demo video per hackathon guidelines.
