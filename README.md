# GitHub Developer Card Generator

Generate a shareable developer profile card from a public GitHub username.

## Stack

- FastAPI backend
- GitHub REST API
- Google Gemini (optional; fallback analysis works without an API key)
- MCP server exposing the four workflow tools
- Static HTML/CSS/JavaScript frontend
- Docker Compose

## Run with Docker

1. Copy `.env.example` to `.env`.
2. Optionally add a Google AI API key and GitHub token to `.env`.
3. Run:

   ```bash
   docker compose up --build
   ```

4. Open http://localhost:3000.
5. Enter a public GitHub username and generate a card.

The API is available at http://localhost:8080. Generated cards are served at
`http://localhost:8080/card/{username}` and persist in a Docker volume.

## Run locally

Backend:

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8080
```

Frontend: serve the `frontend` directory with any static HTTP server. For example:

```bash
cd frontend
python -m http.server 3000
```

When running the frontend separately, change its API base URL in `app.js` to
`http://localhost:8080` (or configure a reverse proxy).

## API

- `GET /health` — health check
- `POST /generate` — JSON body: `{"username":"octocat"}`
- `GET /card/{username}` — generated HTML card
- `GET /static/cards/{username}.html` — raw saved card file

## MCP tools

`backend/mcp_server.py` exposes:

1. `scrape_github(username)`
2. `analyze_profile(github_data)`
3. `generate_card_html(username, github_data, analysis)`
4. `save_card(username, html)`

Run it from `backend/` with `python mcp_server.py`. It communicates over stdio
when launched by an MCP client.

## Notes

- Only public GitHub profile and repository data is collected.
- A GitHub token is optional and only improves API rate limits.
- Never commit `.env` or publish API tokens.
