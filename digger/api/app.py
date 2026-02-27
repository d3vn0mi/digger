"""FastAPI web application - API + dashboard UI."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from digger.config import Config
from digger.models import DataSource, PersonProfile, SearchRequest
from digger.services.report import generate_html_report
from digger.services.search_engine import SearchEngine
from digger.services.storage import ProfileStorage

app = FastAPI(title="Digger", description="People search and profiling tool", version="0.1.0")

STATIC_DIR = Path(__file__).parent.parent / "static"
TEMPLATE_DIR = Path(__file__).parent.parent / "templates"

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(TEMPLATE_DIR))


def _get_config() -> Config:
    return Config.load()


def _get_storage() -> ProfileStorage:
    config = _get_config()
    return ProfileStorage(config.db_path)


# ─── Dashboard UI ───

@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request) -> HTMLResponse:
    """Main dashboard page."""
    storage = _get_storage()
    profiles = await storage.list_all(limit=50)
    count = await storage.count()
    return templates.TemplateResponse("dashboard.html", {
        "request": request,
        "profiles": profiles,
        "total_profiles": count,
    })


@app.get("/profile/{profile_id}", response_class=HTMLResponse)
async def view_profile(profile_id: str) -> HTMLResponse:
    """View a profile as an HTML report."""
    storage = _get_storage()
    profile = await storage.get(profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    html = generate_html_report(profile)
    return HTMLResponse(content=html)


# ─── API Endpoints ───

@app.post("/api/search", response_class=JSONResponse)
async def api_search(request: SearchRequest) -> JSONResponse:
    """Execute a person search and return the profile."""
    config = _get_config()
    engine = SearchEngine(config)
    storage = _get_storage()

    profile = await engine.search(request)
    await storage.save(profile)

    return JSONResponse(content=profile.to_summary_dict())


@app.get("/api/profiles", response_class=JSONResponse)
async def api_list_profiles(
    q: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> JSONResponse:
    """List or search saved profiles."""
    storage = _get_storage()
    if q:
        profiles = await storage.search(q)
    else:
        profiles = await storage.list_all(limit=limit, offset=offset)

    return JSONResponse(content=[p.to_summary_dict() for p in profiles])


@app.get("/api/profiles/{profile_id}", response_class=JSONResponse)
async def api_get_profile(profile_id: str) -> JSONResponse:
    """Get a single profile by ID."""
    storage = _get_storage()
    profile = await storage.get(profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    return JSONResponse(content=profile.to_summary_dict())


@app.delete("/api/profiles/{profile_id}")
async def api_delete_profile(profile_id: str) -> JSONResponse:
    """Delete a profile."""
    storage = _get_storage()
    deleted = await storage.delete(profile_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Profile not found")
    return JSONResponse(content={"deleted": True})


@app.get("/api/profiles/{profile_id}/report", response_class=HTMLResponse)
async def api_profile_report(profile_id: str) -> HTMLResponse:
    """Generate an HTML report for a profile."""
    storage = _get_storage()
    profile = await storage.get(profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    html = generate_html_report(profile)
    return HTMLResponse(content=html)


@app.get("/api/profiles/{profile_id}/json")
async def api_profile_json(profile_id: str) -> JSONResponse:
    """Get full profile data as JSON."""
    storage = _get_storage()
    profile = await storage.get(profile_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Profile not found")
    import json
    return JSONResponse(content=json.loads(profile.to_json()))


@app.get("/api/sources", response_class=JSONResponse)
async def api_list_sources() -> JSONResponse:
    """List available data sources."""
    from digger.sources import ALL_SOURCES

    config = _get_config()
    api_key_map = {
        DataSource.GITHUB: config.api_keys.github_token,
        DataSource.HAVE_I_BEEN_PWNED: config.api_keys.hibp_api_key,
        DataSource.OPENCORPORATES: config.api_keys.opencorporates_api_key,
    }

    sources_info = []
    for source_cls in ALL_SOURCES:
        requires_key = source_cls.requires_api_key
        has_key = bool(api_key_map.get(source_cls.source_type))
        sources_info.append({
            "name": source_cls.display_name,
            "type": source_cls.source_type.value,
            "requires_api_key": requires_key,
            "available": not requires_key or has_key,
        })

    return JSONResponse(content=sources_info)
