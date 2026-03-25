from __future__ import annotations

from typing import Optional

import asyncio
import typer
from rich import box
from rich.console import Console
from rich.table import Table

from .db.utils import init_db
from .finder import TransformerFinder
from .harvest.service import run_harvest
from .logging import configure_logging
from .storage import ListingStore

app = typer.Typer(help="Compare Transformers figure prices across online retailers.")
console = Console()


@app.command()
def search(
    query: str = typer.Argument(..., help="Name of the Transformers figure to search for"),
    limit: int = typer.Option(5, "-l", "--limit", min=1, max=20, help="Results per retailer"),
    cache_minutes: int = typer.Option(240, help="How long to reuse cached listings before refetching"),
    refresh: bool = typer.Option(False, help="Ignore cached listings and force a refetch"),
    verbose: bool = typer.Option(False, help="Enable verbose logging"),
    dump_html: Optional[str] = typer.Option(None, help="Directory to dump raw HTML responses for debugging"),
):
    """Search retailers and display comparison tables."""

    configure_logging(verbose)
    store = ListingStore()
    finder = TransformerFinder(
        limit_per_retailer=limit,
        store=store,
        cache_ttl_minutes=cache_minutes,
        debug_html_dir=dump_html,
    )
    console.print(f"[bold]Searching for:[/bold] {query}\n")
    listings = finder.search(query, use_cache=not refresh)

    errors = [listing for listing in listings if listing.metadata.get("error")]
    valid_listings = [listing for listing in listings if not listing.metadata.get("error")]

    if not valid_listings:
        console.print("[red]No listings were fetched. Try a different query or check your network connectivity.[/red]")
        if errors:
            console.print("[yellow]Errors from retailers:[/yellow]")
            for listing in errors:
                console.print(f"- {listing.retailer}: {listing.metadata.get('error')}")
        return

    groups = finder.build_groups(valid_listings)
    if not groups:
        console.print("[yellow]No comparable figures were found. Try refining your search term.[/yellow]")
        return

    for group in groups:
        cheapest = group.cheapest
        header = f"[bold underline]{group.canonical_name}[/]"
        if cheapest and cheapest.price is not None:
            header += f" — best price {cheapest.retailer} at ${cheapest.price:.2f}"
        console.print(header)
        table = Table(box=box.SIMPLE_HEAVY)
        table.add_column("Retailer", overflow="fold")
        table.add_column("Price")
        table.add_column("Rating", justify="center")
        table.add_column("Reviews", justify="right")
        table.add_column("URL", overflow="fold")
        for listing in group.listings:
            price = f"${listing.price:.2f}" if listing.price is not None else (listing.raw_price or "N/A")
            rating = f"{listing.rating:.1f}" if listing.rating else ""
            reviews = f"{listing.reviews_count:,}" if listing.reviews_count else ""
            table.add_row(listing.retailer, price, rating, reviews, listing.url)
        if group.aggregated_rating:
            summary = f"Avg rating {group.aggregated_rating:.2f} from {group.total_reviews} reviews"
            console.print(table)
            console.print(summary + "\n")
        else:
            console.print(table)
            console.print()

    if errors:
        console.print("[yellow]Some retailers failed to load:[/yellow]")
        for listing in errors:
            console.print(f"- {listing.retailer}: {listing.metadata.get('error')}")


@app.command()
def harvest() -> None:
    """Harvest entire catalogs into the Postgres store."""

    console.print("[bold]Harvesting retailer catalogs...[/bold]")
    asyncio.run(run_harvest())
    console.print("[green]Harvest complete.[/green]")


@app.command()
def initdb() -> None:
    """Initialize the analytics database."""

    console.print("[bold]Creating database schema...[/bold]")
    asyncio.run(init_db())
    console.print("[green]Database ready.[/green]")


if __name__ == "__main__":
    app()
