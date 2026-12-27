# PokéAPI MCP Server

A hosted Python [Model Context Protocol (MCP) server](https://modelcontextprotocol.io/) that gives Codex and Claude Code seven tools for looking up Pokémon data. The server fetches data from [PokéAPI](https://pokeapi.co/) on demand.

**MCP endpoint** · `https://pokemongame-mcp-server.onrender.com/mcp`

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

## 2. Connect to the hosted MCP

Connect directly to the Render service using **Streamable HTTP**. The endpoint is public and requires no API key.

### Connect Codex

In the Codex desktop app, open **Settings → MCP servers → Add server**. Name it `pokemon`, choose **Streamable HTTP**, and enter `https://pokemongame-mcp-server.onrender.com/mcp`. Save and restart the app. [Codex MCP documentation](https://learn.chatgpt.com/docs/extend/mcp)

With the Codex CLI, run:

```sh
codex mcp add pokemon --url https://pokemongame-mcp-server.onrender.com/mcp
codex mcp list
```

### Connect Claude Code

From your shell, run:

```sh
claude mcp add --transport http pokemon --scope user https://pokemongame-mcp-server.onrender.com/mcp
claude mcp list
```

`--scope user` makes the server available across your Claude Code projects. Open a Claude Code session and enter `/mcp` to check its connection status. [Claude Code MCP documentation](https://code.claude.com/docs/en/mcp)

### Try a tool

Ask Codex or Claude Code:

> Use the Pokémon MCP server's `Get_nature` tool to look up `adamant`. Which stat does it raise, and which does it lower?

If the first connection times out, check that the URL ends in `/mcp`. Render's free service sleeps after 15 minutes of inactivity. Give it about a minute to wake up, then retry. [Render free-tier limits](https://render.com/docs/free)
