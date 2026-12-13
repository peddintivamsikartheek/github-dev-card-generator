import html
import json
import os
import re
from pathlib import Path
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

try:
    import google.generativeai as genai
except ImportError:
    genai = None

APP_DIR = Path(__file__).resolve().parent
CARDS_DIR = Path(os.getenv("CARDS_DIR", APP_DIR / "static" / "cards"))
CARDS_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="GitHub Developer Card Generator", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

class GenerateRequest(BaseModel):
    username: str = Field(min_length=1, max_length=39, pattern=r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$")

def github_headers() -> dict[str, str]:
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "github-dev-card-generator"}
    token = os.getenv("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers

async def scrape_github(username: str) -> dict[str, Any]:
    timeout = httpx.Timeout(20.0)
    async with httpx.AsyncClient(timeout=timeout, headers=github_headers()) as client:
        profile_resp = await client.get(f"https://api.github.com/users/{username}")
        if profile_resp.status_code == 404:
            raise HTTPException(status_code=404, detail=f"GitHub user '{username}' was not found.")
        if profile_resp.status_code == 403:
            raise HTTPException(status_code=429, detail="GitHub API rate limit reached. Add GITHUB_TOKEN to your .env file and try again.")
        profile_resp.raise_for_status()
        profile = profile_resp.json()

        repos_resp = await client.get(
            f"https://api.github.com/users/{username}/repos",
            params={"sort": "updated", "per_page": 100, "type": "owner"},
        )
        repos_resp.raise_for_status()
        repos = repos_resp.json()

    repos = sorted(repos, key=lambda item: item.get("stargazers_count", 0), reverse=True)
    top_repos = [
        {
            "name": repo.get("name") or "Untitled",
            "stars": repo.get("stargazers_count", 0),
            "language": repo.get("language") or "Not specified",
            "description": repo.get("description") or "",
            "html_url": repo.get("html_url") or "",
        }
        for repo in repos[:6]
    ]
    languages: dict[str, int] = {}
    for repo in repos:
        language = repo.get("language")
        if language:
            languages[language] = languages.get(language, 0) + 1

    return {
        "login": profile.get("login", username),
        "name": profile.get("name") or profile.get("login") or username,
        "bio": profile.get("bio") or "",
        "location": profile.get("location") or "",
        "company": profile.get("company") or "",
        "blog": profile.get("blog") or "",
        "avatar_url": profile.get("avatar_url") or "",
        "html_url": profile.get("html_url") or f"https://github.com/{username}",
        "public_repos": profile.get("public_repos", 0),
        "followers": profile.get("followers", 0),
        "following": profile.get("following", 0),
        "top_repos": top_repos,
        "languages": languages,
    }

def fallback_analysis(data: dict[str, Any]) -> dict[str, Any]:
    langs = sorted(data.get("languages", {}).items(), key=lambda item: item[1], reverse=True)
    skills = [name for name, _ in langs[:3]]
    while len(skills) < 3:
        skills.append(["Open Source", "Git", "Problem Solving"][len(skills)])
    repos = data.get("top_repos", [])
    vibe = "A curious builder turning ideas into working software."
    if data.get("bio"):
        vibe = "An engineer with a clear point of view and a growing body of work."
    fact = f"Has {data.get('public_repos', 0)} public repositories and {data.get('followers', 0)} people following their work."
    if repos:
        fact = f"Most-starred project: {repos[0]['name']} with {repos[0]['stars']} stars."
    return {"developer_vibe": vibe, "top_skills": skills, "fun_fact": fact, "card_theme": "builder"}

async def analyze_profile(data: dict[str, Any]) -> dict[str, Any]:
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key or genai is None:
        return fallback_analysis(data)
    try:
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel("gemini-1.5-flash")
        prompt = (
            "Analyze this public GitHub profile. Return only valid JSON with keys: "
            "developer_vibe (one concise sentence), top_skills (exactly 3 strings), "
            "fun_fact (one evidence-based sentence), card_theme (one of hacker, builder, "
            "researcher, designer, open-source-hero). Do not invent facts. "
            f"Profile data: {json.dumps(data, ensure_ascii=False)}"
        )
        response = await model.generate_content_async(
            prompt,
            generation_config={"response_mime_type": "application/json", "temperature": 0.5},
        )
        parsed = json.loads(response.text)
        themes = {"hacker", "builder", "researcher", "designer", "open-source-hero"}
        if parsed.get("card_theme") not in themes:
            parsed["card_theme"] = "builder"
        parsed["top_skills"] = [str(x) for x in parsed.get("top_skills", [])[:3]]
        while len(parsed["top_skills"]) < 3:
            parsed["top_skills"].append(fallback_analysis(data)["top_skills"][len(parsed["top_skills"])])
        return {
            "developer_vibe": str(parsed.get("developer_vibe") or fallback_analysis(data)["developer_vibe"]),
            "top_skills": parsed["top_skills"],
            "fun_fact": str(parsed.get("fun_fact") or fallback_analysis(data)["fun_fact"]),
            "card_theme": parsed["card_theme"],
        }
    except Exception:
        return fallback_analysis(data)

def generate_card_html(username: str, data: dict[str, Any], analysis: dict[str, Any]) -> str:
    themes = {
        "hacker": ("#07110d", "#e3ffe9", "#35e58b", "#10251a"),
        "builder": ("#f4f7fb", "#17243a", "#3977f6", "#ffffff"),
        "researcher": ("#171b3b", "#f0efff", "#a99cff", "#252a55"),
        "designer": ("#fff1f4", "#4a1f31", "#ec6b9a", "#ffffff"),
        "open-source-hero": ("#073b32", "#effff8", "#f7d76a", "#105448"),
    }
    bg, fg, accent, panel = themes.get(analysis.get("card_theme"), themes["builder"])
    esc = lambda value: html.escape(str(value or ""), quote=True)
    skills = "".join(f'<span class="skill">{esc(skill)}</span>' for skill in analysis.get("top_skills", []))
    repos = ""
    for repo in data.get("top_repos", [])[:4]:
        repo_name = esc(repo.get("name"))
        repo_lang = esc(repo.get("language"))
        repo_desc = esc(repo.get("description"))
        repo_url = esc(repo.get("html_url"))
        repos += f'<a class="repo" href="{repo_url}" target="_blank" rel="noopener"><strong>{repo_name}</strong><span>{repo_lang} · ★ {int(repo.get("stars") or 0)}</span><small>{repo_desc}</small></a>'
    if not repos:
        repos = '<p class="muted">No public repositories found.</p>'
    avatar = esc(data.get("avatar_url"))
    profile_url = esc(data.get("html_url"))
    display_name = esc(data.get("name"))
    bio = esc(data.get("bio") or "Building, learning, and sharing through code.")
    vibe = esc(analysis.get("developer_vibe"))
    fact = esc(analysis.get("fun_fact"))
    location = esc(data.get("location"))
    location_html = f'<span>⌖ {location}</span>' if location else ""
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{display_name} · GitHub Developer Card</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;padding:32px 16px;background:#0b1020;font-family:Inter,ui-sans-serif,system-ui,-apple-system,Segoe UI,sans-serif;color:{fg};display:grid;place-items:center;min-height:100vh}}
.card{{width:min(100%,520px);background:{bg};border:1px solid {accent}66;border-radius:24px;overflow:hidden;box-shadow:0 24px 80px #0008}}
.hero{{padding:28px;background:linear-gradient(135deg,{panel},{bg})}}
.topline{{display:flex;justify-content:space-between;align-items:center;font-size:11px;letter-spacing:2px;text-transform:uppercase;opacity:.7}}
.profile{{display:flex;gap:18px;align-items:center;margin-top:24px}}.avatar{{width:88px;height:88px;border-radius:22px;border:3px solid {accent};object-fit:cover}}
h1{{font-size:26px;margin:0 0 4px}}.handle{{opacity:.7;font-size:14px}}.bio{{line-height:1.55;margin:20px 0 0;opacity:.85}}
.content{{padding:24px 28px}}.vibe{{font-size:17px;line-height:1.5;margin:0 0 18px;font-weight:600}}
.skills{{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:24px}}.skill{{border:1px solid {accent}99;color:{fg};border-radius:99px;padding:7px 11px;font-size:12px;font-weight:700}}
.stats{{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin-bottom:24px}}.stat{{background:{panel};border-radius:14px;padding:14px;text-align:center}}.stat b{{display:block;font-size:22px}}.stat span{{font-size:11px;opacity:.7}}
h2{{font-size:11px;letter-spacing:2px;text-transform:uppercase;opacity:.65;margin:0 0 12px}}.repo{{display:grid;grid-template-columns:1fr auto;gap:5px 12px;text-decoration:none;color:inherit;padding:12px 0;border-bottom:1px solid {accent}33}}.repo span{{font-size:11px;opacity:.7}}.repo small{{grid-column:1/-1;opacity:.65;line-height:1.4}}.fact{{margin-top:20px;padding:14px;border-left:3px solid {accent};background:{panel};font-size:13px;line-height:1.5}}
.footer{{display:flex;justify-content:space-between;align-items:center;padding:16px 28px;background:{panel};font-size:11px;opacity:.75}}.footer a{{color:inherit}}.muted{{opacity:.6}}
@media(max-width:420px){{body{{padding:12px}}.hero,.content{{padding:20px}}.avatar{{width:68px;height:68px}}h1{{font-size:21px}}}}
</style></head><body><article class="card">
<section class="hero"><div class="topline"><span>Developer profile</span><span>✦ Open source</span></div>
<div class="profile"><img class="avatar" src="{avatar}" alt="{display_name} avatar"><div><h1>{display_name}</h1><div class="handle">@{esc(username)}</div></div></div>
<p class="bio">{bio}</p></section>
<section class="content"><p class="vibe">“{vibe}”</p><div class="skills">{skills}</div>
<div class="stats"><div class="stat"><b>{int(data.get("public_repos") or 0)}</b><span>Repositories</span></div><div class="stat"><b>{int(data.get("followers") or 0)}</b><span>Followers</span></div><div class="stat"><b>{int(data.get("following") or 0)}</b><span>Following</span></div></div>
<h2>Featured repositories</h2>{repos}<div class="fact">✧ {fact}</div></section>
<footer class="footer"><span>{location_html}</span><a href="{profile_url}" target="_blank" rel="noopener">View GitHub profile ↗</a></footer>
</article></body></html>"""

def save_card(username: str, content: str) -> Path:
    # Username validation is also performed by the request model; resolve defensively.
    if not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?", username):
        raise HTTPException(status_code=400, detail="Invalid GitHub username.")
    path = CARDS_DIR / f"{username.lower()}.html"
    path.write_text(content, encoding="utf-8")
    return path

@app.get("/health")
async def health():
    return {"status": "ok"}

@app.post("/generate")
async def generate(request: GenerateRequest):
    username = request.username.strip()
    try:
        github_data = await scrape_github(username)
        analysis = await analyze_profile(github_data)
        card_html = generate_card_html(username, github_data, analysis)
        save_card(username, card_html)
        return {
            "username": username,
            "message": "Card generated successfully.",
            "card_url": f"/card/{username}",
            "github_url": github_data["html_url"],
            "profile": {
                "name": github_data["name"],
                "public_repos": github_data["public_repos"],
                "followers": github_data["followers"],
            },
            "analysis": analysis,
        }
    except HTTPException:
        raise
    except httpx.HTTPStatusError as exc:
        raise HTTPException(status_code=502, detail=f"GitHub API error: {exc.response.status_code}") from exc
    except httpx.RequestError as exc:
        raise HTTPException(status_code=502, detail="Could not reach GitHub. Please try again.") from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Card generation failed. Check backend logs.") from exc

@app.get("/card/{username}")
async def get_card(username: str):
    if not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?", username):
        raise HTTPException(status_code=400, detail="Invalid GitHub username.")
    path = CARDS_DIR / f"{username.lower()}.html"
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Card not found. Generate it first.")
    return FileResponse(path, media_type="text/html")

@app.get("/static/cards/{username}.html")
async def get_card_file(username: str):
    return await get_card(username)
