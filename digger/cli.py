"""Command-line interface for Digger."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

import typer
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table
from rich.tree import Tree

from digger.config import Config
from digger.models import DataSource, SearchRequest

app = typer.Typer(
    name="digger",
    help="People search and profiling tool for private investigation.",
    no_args_is_help=True,
)
console = Console()


def _get_config() -> Config:
    return Config.load()


@app.command()
def search(
    name: str = typer.Option(None, "--name", "-n", help="Person's full name"),
    email: str = typer.Option(None, "--email", "-e", help="Email address"),
    phone: str = typer.Option(None, "--phone", "-p", help="Phone number"),
    username: str = typer.Option(None, "--username", "-u", help="Online username"),
    location: str = typer.Option(None, "--location", "-l", help="Location hint"),
    company: str = typer.Option(None, "--company", "-c", help="Company name"),
    domain: str = typer.Option(None, "--domain", "-d", help="Domain name"),
    output: str = typer.Option(None, "--output", "-o", help="Output file (json/html/pdf)"),
    save: bool = typer.Option(True, "--save/--no-save", help="Save profile to database"),
    sources: str = typer.Option(
        None, "--sources", "-s",
        help="Comma-separated source list (google,github,linkedin,twitter,facebook,whois,court_records,sec_edgar,opencorporates,haveibeenpwned)",
    ),
) -> None:
    """Search for a person and build a profile from public data sources."""
    if not any([name, email, phone, username]):
        console.print("[red]Error:[/red] Provide at least --name, --email, --phone, or --username")
        raise typer.Exit(1)

    source_list = None
    if sources:
        try:
            source_list = [DataSource(s.strip()) for s in sources.split(",")]
        except ValueError as exc:
            console.print(f"[red]Invalid source:[/red] {exc}")
            raise typer.Exit(1)

    request = SearchRequest(
        name=name,
        email=email,
        phone=phone,
        username=username,
        location=location,
        company=company,
        domain=domain,
        sources=source_list,
    )

    console.print(Panel(
        f"[bold]Searching for:[/bold] {request.query_summary}",
        title="Digger",
        border_style="blue",
    ))

    asyncio.run(_run_search(request, output, save))


async def _run_search(request: SearchRequest, output: str | None, save: bool) -> None:
    from digger.services.search_engine import SearchEngine
    from digger.services.storage import ProfileStorage
    from digger.services.report import generate_json_report, generate_html_report, generate_pdf_report

    config = _get_config()
    engine = SearchEngine(config)

    console.print(f"[dim]Active sources: {', '.join(engine.active_sources)}[/dim]\n")

    completed_sources: list[str] = []

    def on_complete(source_name: str, _profile: object) -> None:
        completed_sources.append(source_name)

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("Searching data sources...", total=None)

        profile = await engine.search(request, on_source_complete=on_complete)

        progress.update(task, description="Search complete!")

    # Display results
    _display_profile(profile)

    # Save to database
    if save:
        storage = ProfileStorage(config.db_path)
        profile_id = await storage.save(profile)
        console.print(f"\n[green]Profile saved:[/green] {profile_id}")

    # Export
    if output:
        out_path = Path(output)
        if output.endswith(".json"):
            generate_json_report(profile, out_path)
        elif output.endswith(".html"):
            generate_html_report(profile, out_path)
        elif output.endswith(".pdf"):
            generate_pdf_report(profile, out_path)
        else:
            generate_json_report(profile, out_path)
        console.print(f"[green]Report saved:[/green] {out_path}")


def _display_profile(profile: object) -> None:
    """Rich display of a person profile in the terminal."""
    from digger.models import PersonProfile

    if not isinstance(profile, PersonProfile):
        return

    # Header
    console.print()
    console.print(Panel(
        f"[bold]{profile.display_name}[/bold]\n"
        f"[dim]ID: {profile.id} | Sources: {profile.source_count} | "
        f"Data points: {profile.data_points_count}[/dim]",
        title="Profile",
        border_style="green",
    ))

    # Emails
    if profile.emails:
        table = Table(title="Email Addresses", show_header=True)
        table.add_column("Email", style="cyan")
        table.add_column("Source")
        table.add_column("Breaches", style="red")
        for email in profile.emails:
            table.add_row(
                email.email,
                email.source.value if email.source else "N/A",
                ", ".join(email.breaches[:3]) if email.breaches else "None",
            )
        console.print(table)

    # Phones
    if profile.phones:
        table = Table(title="Phone Numbers", show_header=True)
        table.add_column("Number", style="cyan")
        table.add_column("Type")
        table.add_column("Carrier")
        for phone in profile.phones:
            table.add_row(phone.number, phone.phone_type or "?", phone.carrier or "?")
        console.print(table)

    # Social profiles
    if profile.social_profiles:
        tree = Tree("[bold]Social & Online Profiles[/bold]")
        for sp in profile.social_profiles:
            branch = tree.add(f"[cyan]{sp.platform}[/cyan]")
            if sp.username:
                branch.add(f"Username: @{sp.username}")
            if sp.display_name:
                branch.add(f"Name: {sp.display_name}")
            if sp.bio:
                branch.add(f"Bio: {sp.bio[:100]}...")
            if sp.url:
                branch.add(f"URL: {sp.url}")
            stats = []
            if sp.followers is not None:
                stats.append(f"Followers: {sp.followers:,}")
            if sp.following is not None:
                stats.append(f"Following: {sp.following:,}")
            if sp.posts_count is not None:
                stats.append(f"Posts/Repos: {sp.posts_count:,}")
            if stats:
                branch.add(" | ".join(stats))
        console.print(tree)

    # Employment
    if profile.employment:
        table = Table(title="Employment", show_header=True)
        table.add_column("Company", style="cyan")
        table.add_column("Title")
        table.add_column("Current")
        for emp in profile.employment:
            table.add_row(
                emp.company,
                emp.title or "N/A",
                "Yes" if emp.current else "No",
            )
        console.print(table)

    # Corporate records
    if profile.corporate_records:
        table = Table(title="Corporate Affiliations", show_header=True)
        table.add_column("Company", style="cyan")
        table.add_column("Role")
        table.add_column("Jurisdiction")
        table.add_column("Status")
        for cr in profile.corporate_records:
            table.add_row(
                cr.company_name,
                cr.role or "N/A",
                cr.jurisdiction or "N/A",
                cr.status or "N/A",
            )
        console.print(table)

    # Domains
    if profile.domains:
        table = Table(title="Domain Registrations", show_header=True)
        table.add_column("Domain", style="cyan")
        table.add_column("Registrant")
        table.add_column("Created")
        for d in profile.domains:
            table.add_row(
                d.domain,
                d.registrant_name or d.registrant_org or "Redacted",
                d.creation_date or "N/A",
            )
        console.print(table)

    # Court records
    if profile.court_records:
        table = Table(title="Court Records", show_header=True)
        table.add_column("Case", style="cyan")
        table.add_column("Court")
        table.add_column("Filed")
        table.add_column("Status")
        for cr in profile.court_records:
            table.add_row(
                (cr.description or cr.case_number or "Case")[:50],
                cr.court or "N/A",
                cr.filing_date or "N/A",
                cr.status or "N/A",
            )
        console.print(table)

    # Websites
    if profile.websites:
        console.print(f"\n[bold]Websites ({len(profile.websites)}):[/bold]")
        for url in profile.websites[:15]:
            console.print(f"  [link]{url}[/link]")
        if len(profile.websites) > 15:
            console.print(f"  [dim]... and {len(profile.websites) - 15} more[/dim]")


@app.command()
def profiles(
    query: str = typer.Argument(None, help="Search query to filter profiles"),
    limit: int = typer.Option(20, "--limit", help="Max profiles to show"),
) -> None:
    """List saved profiles."""
    asyncio.run(_list_profiles(query, limit))


async def _list_profiles(query: str | None, limit: int) -> None:
    from digger.services.storage import ProfileStorage

    config = _get_config()
    storage = ProfileStorage(config.db_path)

    if query:
        results = await storage.search(query)
    else:
        results = await storage.list_all(limit=limit)

    if not results:
        console.print("[dim]No profiles found.[/dim]")
        return

    table = Table(title=f"Saved Profiles ({len(results)})", show_header=True)
    table.add_column("ID", style="dim")
    table.add_column("Name", style="cyan bold")
    table.add_column("Emails")
    table.add_column("Sources")
    table.add_column("Data Points")
    table.add_column("Updated")

    for p in results:
        table.add_row(
            p.id[:8],
            p.display_name,
            str(len(p.emails)),
            str(p.source_count),
            str(p.data_points_count),
            p.updated_at.strftime("%Y-%m-%d %H:%M"),
        )
    console.print(table)


@app.command()
def show(
    profile_id: str = typer.Argument(help="Profile ID (or prefix)"),
    export: str = typer.Option(None, "--export", help="Export as json/html/pdf"),
) -> None:
    """Show a saved profile in detail."""
    asyncio.run(_show_profile(profile_id, export))


async def _show_profile(profile_id: str, export: str | None) -> None:
    from digger.services.storage import ProfileStorage
    from digger.services.report import generate_json_report, generate_html_report, generate_pdf_report

    config = _get_config()
    storage = ProfileStorage(config.db_path)

    profile = await storage.get(profile_id)
    if not profile:
        # Try prefix match
        all_profiles = await storage.list_all(limit=100)
        matches = [p for p in all_profiles if p.id.startswith(profile_id)]
        if len(matches) == 1:
            profile = matches[0]
        elif len(matches) > 1:
            console.print(f"[yellow]Multiple matches for '{profile_id}':[/yellow]")
            for m in matches:
                console.print(f"  {m.id} - {m.display_name}")
            return
        else:
            console.print(f"[red]Profile not found:[/red] {profile_id}")
            return

    _display_profile(profile)

    if export:
        out_path = Path(export)
        if export.endswith(".json"):
            generate_json_report(profile, out_path)
        elif export.endswith(".html"):
            generate_html_report(profile, out_path)
        elif export.endswith(".pdf"):
            generate_pdf_report(profile, out_path)
        console.print(f"[green]Exported:[/green] {out_path}")


@app.command()
def delete(
    profile_id: str = typer.Argument(help="Profile ID to delete"),
    force: bool = typer.Option(False, "--force", "-f", help="Skip confirmation"),
) -> None:
    """Delete a saved profile."""
    if not force:
        confirm = typer.confirm(f"Delete profile {profile_id}?")
        if not confirm:
            return

    asyncio.run(_delete_profile(profile_id))


async def _delete_profile(profile_id: str) -> None:
    from digger.services.storage import ProfileStorage

    config = _get_config()
    storage = ProfileStorage(config.db_path)
    deleted = await storage.delete(profile_id)
    if deleted:
        console.print(f"[green]Deleted:[/green] {profile_id}")
    else:
        console.print(f"[red]Not found:[/red] {profile_id}")


@app.command()
def sources() -> None:
    """List all available data sources and their status."""
    from digger.sources import ALL_SOURCES

    config = _get_config()

    table = Table(title="Data Sources", show_header=True)
    table.add_column("Source", style="cyan")
    table.add_column("Type")
    table.add_column("API Key Required")
    table.add_column("Status")

    api_key_map = {
        DataSource.GITHUB: config.api_keys.github_token,
        DataSource.HAVE_I_BEEN_PWNED: config.api_keys.hibp_api_key,
        DataSource.OPENCORPORATES: config.api_keys.opencorporates_api_key,
    }

    for source_cls in ALL_SOURCES:
        requires_key = source_cls.requires_api_key
        has_key = bool(api_key_map.get(source_cls.source_type))
        if requires_key and not has_key:
            status = "[red]No API key[/red]"
        else:
            status = "[green]Ready[/green]"

        table.add_row(
            source_cls.display_name,
            source_cls.source_type.value,
            "Yes" if requires_key else "No",
            status,
        )
    console.print(table)

    console.print("\n[dim]Set API keys via environment variables:[/dim]")
    console.print("  DIGGER_GITHUB_TOKEN / GITHUB_TOKEN")
    console.print("  DIGGER_HIBP_API_KEY")
    console.print("  DIGGER_OPENCORPORATES_API_KEY")


@app.command()
def web(
    host: str = typer.Option("127.0.0.1", "--host", help="Bind host"),
    port: int = typer.Option(8000, "--port", help="Bind port"),
) -> None:
    """Start the web UI dashboard."""
    import uvicorn

    console.print(Panel(
        f"[bold]Starting Digger Web UI[/bold]\n"
        f"http://{host}:{port}",
        border_style="blue",
    ))

    uvicorn.run(
        "digger.api.app:app",
        host=host,
        port=port,
        reload=False,
    )


if __name__ == "__main__":
    app()
