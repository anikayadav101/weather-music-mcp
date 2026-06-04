from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import quote

import httpx
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("music-releases")

DEEZER_API_BASE = "https://api.deezer.com"
ITUNES_API_BASE = "https://itunes.apple.com"
USER_AGENT = "music-releases-mcp/1.0"


async def make_request(url: str) -> dict[str, Any] | None:
    """Make a request with proper error handling."""
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(url, headers=headers, timeout=30.0)
            response.raise_for_status()
            return response.json()
        except Exception:
            return None


def format_deezer_release(release: dict, artist_name: str | None = None) -> str:
    """Format a Deezer album into a readable string."""
    artist = artist_name or release.get("artist", {}).get("name", "Unknown Artist")
    album_id = release.get("id", "")
    link = release.get("link") or f"https://www.deezer.com/album/{album_id}"
    return f"""
Artist: {artist}
Album: {release.get("title", "Unknown")}
Release Date: {release.get("release_date", "Unknown")}
Link: {link}
"""


def format_itunes_release(release: dict) -> str:
    """Format an iTunes album into a readable string."""
    return f"""
Artist: {release.get("artistName", "Unknown Artist")}
Album: {release.get("collectionName", "Unknown")}
Release Date: {release.get("releaseDate", "Unknown")[:10]}
Genre: {release.get("primaryGenreName", "Unknown")}
Link: {release.get("collectionViewUrl", "N/A")}
"""


@mcp.tool()
async def get_new_releases(limit: int = 20) -> str:
    """Get the latest new music album releases.

    Args:
        limit: Number of releases to return (max 50)
    """
    limit = max(1, min(limit, 50))
    url = f"{DEEZER_API_BASE}/editorial/0/releases?limit={limit}"
    data = await make_request(url)

    if not data or "data" not in data:
        return "Unable to fetch new music releases."

    if not data["data"]:
        return "No new releases found."

    releases = [format_deezer_release(release) for release in data["data"]]
    return "\n---\n".join(releases)


@mcp.tool()
async def search_releases_by_genre(genre: str, days: int = 14, limit: int = 15) -> str:
    """Search for recent album releases in a genre.

    Args:
        genre: Music genre to search (e.g. pop, hip-hop, rock, indie, jazz)
        days: Only include releases from the last N days
        limit: Maximum number of releases to return (max 25)
    """
    limit = max(1, min(limit, 25))
    days = max(1, min(days, 90))
    search_limit = min(limit * 4, 50)

    url = (
        f"{ITUNES_API_BASE}/search?"
        f"term={quote(genre)}&entity=album&limit={search_limit}&country=us"
    )
    data = await make_request(url)

    if not data or "results" not in data:
        return f"Unable to fetch {genre} releases."

    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    recent = []
    for release in data["results"]:
        release_date = release.get("releaseDate")
        if not release_date:
            continue
        parsed_date = datetime.fromisoformat(release_date.replace("Z", "+00:00"))
        if parsed_date >= cutoff:
            recent.append(release)

    recent.sort(key=lambda item: item.get("releaseDate", ""), reverse=True)
    recent = recent[:limit]

    if not recent:
        return f"No {genre} releases found in the last {days} days."

    releases = [format_itunes_release(release) for release in recent]
    return "\n---\n".join(releases)


@mcp.tool()
async def get_artist_releases(artist: str, limit: int = 10) -> str:
    """Get recent album releases for an artist.

    Args:
        artist: Artist name to look up (e.g. Taylor Swift, Kendrick Lamar)
        limit: Number of albums to return (max 25)
    """
    limit = max(1, min(limit, 25))
    search_url = f"{DEEZER_API_BASE}/search/artist?q={quote(artist)}&limit=1"
    search_data = await make_request(search_url)

    if not search_data or not search_data.get("data"):
        return f"Unable to find artist: {artist}"

    artist_id = search_data["data"][0]["id"]
    artist_name = search_data["data"][0]["name"]

    albums_url = f"{DEEZER_API_BASE}/artist/{artist_id}/albums?limit={limit}"
    albums_data = await make_request(albums_url)

    if not albums_data or not albums_data.get("data"):
        return f"No albums found for {artist_name}."

    releases = [
        format_deezer_release(release, artist_name) for release in albums_data["data"]
    ]
    header = f"Recent releases for {artist_name}:\n"
    return header + "\n---\n".join(releases)


def main():
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
