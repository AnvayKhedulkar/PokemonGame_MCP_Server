import os
import re

from mcp.server.mcpserver import MCPServer
import httpx
import pandas as pd
from mcp.server.mcpserver.exceptions import ToolError

# This server instance owns the tool registry and handles incoming MCP requests.
mcp = MCPServer("Pokemon Go", "1.0.0", "A simple Pokemon Go MCP connected to Pokeapi website.")

# Decorating a function exposes it as an MCP tool. Its parameter types describe
# the arguments clients can send, and its docstring describes what the tool does.
@mcp.tool()
def List_Pokemon(quantity: int) -> dict:
    """
    Gets a list of Pokemon from the Pokeapi website.

    Args:
        quantity (int): The number of Pokemon to list.

    Returns:
        dict: A dictionary containing the list of Pokemon.
    """
    # Start at the first result and ask PokéAPI for up to quantity entries.
    response_poke_list = httpx.get(f"https://pokeapi.co/api/v2/pokemon/?offset=0&limit={quantity}", timeout=5.0)
    # Surface the API's validation detail before checking for other HTTP errors.
    if response_poke_list.status_code == 422:
        raise ValueError(response_poke_list.json()["detail"])

    response_poke_list.raise_for_status()
    # The results array contains names and URLs. Printing happens on the server.
    Pokemon_List = response_poke_list.json()['results']
    for i in Pokemon_List:
            print(i['name'])

    df_poke_list = pd.DataFrame(Pokemon_List)
    # Strip the trailing slash so the last URL segment is the numeric Pokémon ID.
    df_poke_list["id"] = df_poke_list["url"].str.rstrip("/").str.split("/").str[-1].astype(int)
    df_poke_list = df_poke_list[["id", "name", "url"]]
    # Write the CSV in the server's working directory without a pandas index column.
    df_poke_list.to_csv("output.csv", index=False, encoding="utf-8")
    # Return the full response so MCP callers also get pagination metadata.
    return response_poke_list.json()



@mcp.tool()
async def Get_gender(gender_id: int) -> dict:
    """Get species rates and evolution requirements for gender ID 1, 2, or 3."""
    # Validate the three supported IDs before making an HTTP request.
    if gender_id not in {1, 2, 3}:
        raise ToolError("Enter 1 (female), 2 (male), or 3 (genderless).")
    
    response_gender_by_id = httpx.get(f"https://pokeapi.co/api/v2/gender/{gender_id}/", timeout=5.0)

    if response_gender_by_id.status_code == 422:
        raise ValueError(response_gender_by_id.json()["detail"])

    response_gender_by_id.raise_for_status()
    return response_gender_by_id.json()


async def get_pokeapi_resource(resource: str, identifier: int | str) -> dict:
    # The five detail endpoints share a URL pattern and use the same validation
    # and HTTP error handling. Normalize either input type to one path segment.
    identifier = str(identifier).strip().lower()
    # Allow letters and digits with optional separating hyphens. A digits-only
    # value must contain a nonzero digit because numeric IDs start at 1.
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", identifier) or (
        identifier.isdecimal() and not identifier.strip("0")
    ):
        raise ToolError("Enter a positive numeric ID or a hyphenated PokéAPI name.")

    # Use a readable label in errors while keeping the API's exact URL spelling.
    label = resource.replace("-", " ").capitalize()
    try:
        # Await network I/O without blocking the event loop. The context manager
        # closes the HTTP client after the request, including when it fails.
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(f"https://pokeapi.co/api/v2/{resource}/{identifier}/")
        # Give unknown IDs and names a specific message before checking other statuses.
        if response.status_code == 404:
            raise ToolError(f"{label} '{identifier}' was not found.")
        response.raise_for_status()
    # Request errors cover connection failures and timeouts. Status errors mean
    # PokéAPI responded with a status that httpx reports as an error.
    except httpx.RequestError as exc:
        raise ToolError(f"Could not reach PokéAPI for {label.lower()} '{identifier}'.") from exc
    except httpx.HTTPStatusError as exc:
        raise ToolError(f"PokéAPI returned HTTP {exc.response.status_code} for {label.lower()} '{identifier}'.") from exc

    # Return the decoded API payload. Terminal summaries are produced in client.py.
    return response.json()


# Each wrapper keeps its MCP name and argument schema while selecting the
# corresponding PokéAPI resource through the shared helper.
@mcp.tool()
async def Get_ability(ability_id: int | str) -> dict:
    """Get an ability's effects and associated Pokémon by ID or name, such as overgrow."""
    return await get_pokeapi_resource("ability", ability_id)


@mcp.tool()
async def Get_growth_rate(growth_rate_id: int | str) -> dict:
    """Get the experience curve and species for a growth rate by ID or name, such as medium."""
    return await get_pokeapi_resource("growth-rate", growth_rate_id)


@mcp.tool()
async def Get_nature(nature_id: int | str) -> dict:
    """Get a nature's stat and flavor preferences by ID or name, such as adamant."""
    return await get_pokeapi_resource("nature", nature_id)


@mcp.tool()
async def Get_stat(stat_id: int | str) -> dict:
    """Get a stat's details by ID or name, such as attack."""
    return await get_pokeapi_resource("stat", stat_id)


@mcp.tool()
async def Get_location_area(location_area_id: int | str) -> dict:
    """Get a location area and its encounters by ID or name, such as canalave-city-area."""
    return await get_pokeapi_resource("location-area", location_area_id)


# Render sets PORT and routes traffic to a listener on all interfaces.
# Without PORT, keep the loopback address used by the local client.
if __name__ == "__main__":
    render_port = os.environ.get("PORT")
    host = "0.0.0.0" if render_port is not None else "127.0.0.1"
    port = int(render_port) if render_port is not None else 8000
    mcp.run(transport="streamable-http", host=host, port=port)

