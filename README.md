# PokéAPI MCP Server

A Python [Model Context Protocol (MCP) server](https://modelcontextprotocol.io/) that gives Codex, Claude Code, and a terminal client seven tools for looking up Pokémon data. The server fetches data from [PokéAPI](https://pokeapi.co/) on demand.

## 1. How the MCP works

[server.py](server.py) registers Python functions as MCP tools with `@mcp.tool()`. Each function's name, type annotations, and docstring tell clients which tool to call, what arguments it accepts, and what it returns.

1. A client connects to `/mcp` using **Streamable HTTP**, initializes an MCP session, and discovers the available tools.
2. When you ask for Pokémon data, the client calls a registered tool with named arguments. For example, `Get_ability` accepts `{"ability_id": "overgrow"}`.
3. The server makes an HTTPS GET request to the matching PokéAPI endpoint. The five tools that accept a name or ID share a helper that trims whitespace, lowercases names, and validates the identifier before building the URL.
4. The server returns the full PokéAPI JSON response through MCP. For the five shared lookups, an invalid identifier, a missing record, or an upstream HTTP failure produces a tool error with a readable message.

### Available tools

The paths below are relative to `https://pokeapi.co/api/v2`. The [PokéAPI OpenAPI reference](https://pokeapi.co/v2/openapi) documents the response fields.

| MCP tool | Example arguments | PokéAPI path | What it returns |
| --- | --- | --- | --- |
| `List_Pokemon` | `{"quantity": 50}` | `/pokemon/?offset=0&limit=50` | The requested first page of Pokémon names and URLs, with pagination metadata. |
| `Get_gender` | `{"gender_id": 1}` | `/gender/{id}/` | Species rates and evolution requirements for female (1), male (2), or genderless (3). |
| `Get_ability` | `{"ability_id": "overgrow"}` | `/ability/{id-or-name}/` | Ability effects, generation, and associated Pokémon. |
| `Get_growth_rate` | `{"growth_rate_id": "medium"}` | `/growth-rate/{id-or-name}/` | The XP formula, cumulative XP by level, and associated species. |
| `Get_nature` | `{"nature_id": "adamant"}` | `/nature/{id-or-name}/` | Stat changes, flavor preferences, and move battle style data. |
| `Get_stat` | `{"stat_id": "attack"}` | `/stat/{id-or-name}/` | Stat data, including affecting natures and moves. |
| `Get_location_area` | `{"location_area_id": "canalave-city-area"}` | `/location-area/{id-or-name}/` | The parent location, encounter methods, and Pokémon encounters by game version. |

`List_Pokemon` also writes or replaces `output.csv` in the server's working directory. It extracts the numeric ID from each result URL and saves the `id`, `name`, and `url` columns.

[client.py](client.py) is an optional interactive MCP client for testing from a terminal. It formats the server responses as summaries, wrapping long descriptions and displaying XP checkpoints at level 1 and every tenth level. Codex and Claude Code connect directly to the server.

## 2. Use it in Codex or Claude Code

### Start the server locally

Use Python 3.11 or newer. From the repository folder, install the dependencies and start the server:

```sh
python -m pip install -r requirements.txt
python server.py
```

Keep the server running while your MCP client is connected. The default endpoint is `http://127.0.0.1:8000/mcp`. To try the terminal client, open a second terminal in the same folder, run `python client.py`, and enter `get ability` followed by `overgrow`.

If you already have a hosted instance, use its HTTPS endpoint ending in `/mcp` wherever the commands below use the local URL.

### Connect Codex

In the Codex desktop app, open **Settings → MCP servers → Add server**. Name it `pokemon`, choose **Streamable HTTP**, and enter `http://127.0.0.1:8000/mcp`. Save and restart the app. [Codex MCP documentation](https://learn.chatgpt.com/docs/extend/mcp)

With the Codex CLI, run:

```sh
codex mcp add pokemon --url http://127.0.0.1:8000/mcp
codex mcp list
```

### Connect Claude Code

From your shell, run:

```sh
claude mcp add --transport http pokemon --scope user http://127.0.0.1:8000/mcp
claude mcp list
```

`--scope user` makes the server available across your Claude Code projects. Open a Claude Code session and enter `/mcp` to check its connection status. [Claude Code MCP documentation](https://code.claude.com/docs/en/mcp)

### Try a tool

Ask Codex or Claude Code:

> Use the Pokémon MCP server's `Get_nature` tool to look up `adamant`. Which stat does it raise, and which does it lower?

If the client cannot connect, check that the local server is running and that the configured URL includes `/mcp`. For a hosted instance, verify the service URL and check the deployment logs.

### Host it on Render

Create a Python web service linked to this repository. Use `pip install -r requirements.txt` as the build command and `python server.py` as the start command. When Render sets `PORT`, the server listens on `0.0.0.0` at that port. Use `https://YOUR-SERVICE.onrender.com/mcp` as the MCP endpoint after deployment. [Render web service documentation](https://render.com/docs/web-services)

The server currently has no authentication, so a public deployment allows anyone with the endpoint to call its tools. On Render's free tier, the first request after inactivity can take about a minute, and server-generated files such as `output.csv` are temporary. [Render free-tier limits](https://render.com/docs/free)
