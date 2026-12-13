"""MCP stdio server exposing the GitHub-card workflow tools."""
import os
from pathlib import Path
from typing import Any

import httpx
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("GitHub Developer Card Generator")

def _headers():
    result = {"Accept": "application/vnd.github+json", "User-Agent": "github-dev-card-generator"}
    if os.getenv("GITHUB_TOKEN"):
        result["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    return result

@mcp.tool()
async def scrape_github(username: str) -> dict[str, Any]:
    """Fetch a public GitHub profile and its most-starred repositories."""
    async with httpx.AsyncClient(timeout=20, headers=_headers()) as client:
        response = await client.get(f"https://api.github.com/users/{username}")
        if response.status_code == 404:
            return {"error": f"GitHub user {username} was not found."}
        response.raise_for_status()
        user = response.json()
        repos_response = await client.get(
            f"https://api.github.com/users/{username}/repos",
            params={"sort": "updated", "per_page": 100, "type": "owner"},
        )
        repos_response.raise_for_status()
        repos = sorted(repos_response.json(), key=lambda r: r.get("stargazers_count", 0), reverse=True)
    languages: dict[str, int] = {}
    top = []
    for repo in repos[:6]:
        language = repo.get("language")
        if language:
            languages[language] = languages.get(language, 0) + 1
        top.append({
            "name": repo.get("name"), "stars": repo.get("stargazers_count", 0),
            "language": language, "description": repo.get("description"),
            "html_url": repo.get("html_url"),
        })
    return {
        "login": user.get("login"), "name": user.get("name") or username,
        "bio": user.get("bio"), "location": user.get("location"),
        "avatar_url": user.get("avatar_url"), "html_url": user.get("html_url"),
        "public_repos": user.get("public_repos", 0), "followers": user.get("followers", 0),
        "following": user.get("following", 0), "top_repos": top, "languages": languages,
    }

@mcp.tool()
async def analyze_profile(github_data: dict[str, Any]) -> dict[str, Any]:
    """Create evidence-based developer insights with Gemini, or use a fallback."""
    languages = sorted(github_data.get("languages", {}).items(), key=lambda x: x[1], reverse=True)
    skills = [name for name, _ in languages[:3]]
    defaults = ["Open Source", "Git", "Problem Solving"]
    while len(skills) < 3:
        skills.append(defaults[len(skills)])
    fallback = {
        "developer_vibe": "A curious builder turning ideas into working software.",
        "top_skills": skills,
        "fun_fact": f"Has {github_data.get('public_repos', 0)} public repositories.",
        "card_theme": "builder",
    }
    key = os.getenv("GOOGLE_API_KEY")
    if not key:
        return fallback
    try:
        import google.generativeai as genai
        import json
        genai.configure(api_key=key)
        model = genai.GenerativeModel("gemini-1.5-flash")
        prompt = (
            "Return only JSON with developer_vibe (one sentence), top_skills (exactly 3 strings), "
            "fun_fact (evidence-based), card_theme (hacker, builder, researcher, designer, or open-source-hero). "
            "Do not invent facts. Data: " + json.dumps(github_data)
        )
        result = await model.generate_content_async(
            prompt, generation_config={"response_mime_type": "application/json"}
        )
        parsed = json.loads(result.text)
        allowed = {"hacker", "builder", "researcher", "designer", "open-source-hero"}
        if parsed.get("card_theme") not in allowed:
            parsed["card_theme"] = "builder"
        parsed["top_skills"] = [str(x) for x in parsed.get("top_skills", [])[:3]]
        while len(parsed["top_skills"]) < 3:
            parsed["top_skills"].append(skills[len(parsed["top_skills"])])
        return {**fallback, **parsed}
    except Exception:
        return fallback

@mcp.tool()
async def generate_card_html(username: str, github_data: dict[str, Any], analysis: dict[str, Any]) -> str:
    """Generate a standalone HTML developer card."""
    from main import generate_card_html as render
    return render(username, github_data, analysis)

@mcp.tool()
async def save_card(username: str, html: str) -> str:
    """Save the card under static/cards and return its relative path."""
    from main import save_card as save
    path = save(username, html)
    return str(path)

if __name__ == "__main__":
    mcp.run()
