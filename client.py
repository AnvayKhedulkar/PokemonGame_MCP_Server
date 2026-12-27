import asyncio
import json
from textwrap import fill

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


# Map each terminal command to the registered MCP tool, its argument key, and
# an example name. The menu and the command handler use the same mapping.
LOOKUPS = {
    "get ability": ("Get_ability", "ability_id", "overgrow"),
    "get growth rate": ("Get_growth_rate", "growth_rate_id", "medium"),
    "get nature": ("Get_nature", "nature_id", "adamant"),
    "get stat": ("Get_stat", "stat_id", "attack"),
    "get location area": ("Get_location_area", "location_area_id", "canalave-city-area"),
}


def print_heading(title):
    # Match the underline to the title width to mark the start of each result.
    print(f"\n{title}\n{'-' * len(title)}")


def print_field(label, value):
    # Reserve 20 columns for the label plus one space. Wrapped lines start in
    # the value column and the whole field fits within 80 columns.
    print(fill(f"{label:<20} {value}", width=80, subsequent_indent=" " * 21))


def resource_name(resource):
    # PokéAPI references are objects with a name and URL. Some fields are null.
    return resource["name"] if resource else "None"


def print_names(label, names, limit=None):
    # A slice ending at None keeps every name. When a limit is supplied, show
    # how many names were left out so the user can tell the list is a preview.
    visible_names = names[:limit]
    value = ", ".join(visible_names) or "None"
    if len(visible_names) < len(names):
        value += f" (+{len(names) - len(visible_names)} more)"
    print_field(label, value)


def english_text(entries, field):
    # Translated entries identify their language separately from the text.
    for entry in entries:
        if entry["language"]["name"] == "en" and entry.get(field):
            # Collapse line breaks and repeated whitespace before wrapping.
            return " ".join(entry[field].split())
    return None


def print_result(command, data):
    # List_Pokemon returns a page of results. The other tools return one
    # resource with a name and ID that can be used in the heading.
    if command == "list pokemon":
        pokemon = data["results"]
        print_heading(f"Pokemon ({len(pokemon)} shown)")
        print_names("Names", [entry["name"] for entry in pokemon])
        return

    label = command.removeprefix("get ").capitalize()
    print_heading(f"{label}: {data['name']} (ID {data['id']})")

    match command:
        case "get gender":
            print_names("Required to evolve", [entry["name"] for entry in data["required_for_evolution"]])
            # Show the API's rate for each species with a right-aligned column.
            print(f"\n  {'Pokemon species':<30} {'Rate':>4}")
            for detail in data["pokemon_species_details"]:
                print(f"  {detail['pokemon_species']['name']:<30} {detail['rate']:>4}")
        case "get ability":
            print_field("Generation", resource_name(data["generation"]))
            print_field("Main series", "Yes" if data["is_main_series"] else "No")
            # Prefer the detailed effect and fall back to in-game flavor text
            # when the API has no English effect entry.
            effect = english_text(data["effect_entries"], "effect")
            effect = effect or english_text(data["flavor_text_entries"], "flavor_text")
            print_field("Effect", effect or "No English description available")
            # Each assignment nests the Pokémon name inside a Pokémon reference.
            pokemon = [entry["pokemon"]["name"] for entry in data["pokemon"]]
            print_names(f"Pokemon ({len(pokemon)})", pokemon, limit=20)
        case "get growth rate":
            print_field("Description", english_text(data["descriptions"], "description") or "None")
            print_field("Formula", data["formula"] or "None")
            species = [entry["name"] for entry in data["pokemon_species"]]
            print_names(f"Species ({len(species)})", species, limit=20)
            # Show cumulative XP at level 1 and every tenth level to keep the
            # table short. The comma format groups thousands for easier scanning.
            print(f"\n  {'Level':>5} {'Total XP':>12}")
            for entry in data["levels"]:
                level = entry["level"]
                if level == 1 or level % 10 == 0:
                    print(f"  {level:>5} {entry['experience']:>12,}")
        case "get nature":
            # Neutral natures can have null stat or flavor references.
            print_field("Increased stat", resource_name(data["increased_stat"]))
            print_field("Decreased stat", resource_name(data["decreased_stat"]))
            print_field("Likes flavor", resource_name(data["likes_flavor"]))
            print_field("Dislikes flavor", resource_name(data["hates_flavor"]))
        case "get stat":
            print_field("Battle-only", "Yes" if data["is_battle_only"] else "No")
            print_field("Move damage class", resource_name(data["move_damage_class"]))
            # PokéAPI groups nature references by whether they raise or lower the stat.
            print_names("Raising natures", [entry["name"] for entry in data["affecting_natures"]["increase"]])
            print_names("Lowering natures", [entry["name"] for entry in data["affecting_natures"]["decrease"]])
        case "get location area":
            print_field("Location", resource_name(data["location"]))
            # The API returns encounter methods and Pokémon as separate lists.
            # Extract their nested names for a compact overview of the area.
            methods = [entry["encounter_method"]["name"] for entry in data["encounter_method_rates"]]
            print_names("Encounter methods", methods)
            pokemon = [entry["pokemon"]["name"] for entry in data["pokemon_encounters"]]
            print_names(f"Pokemon ({len(pokemon)})", pokemon)


async def run():
    # Keep the MCP connection open for the whole menu loop. The transport
    # provides read and write streams and may also return extra values.
    async with streamable_http_client("http://127.0.0.1:8000/mcp") as streams:
        read, write, *_ = streams
        async with ClientSession(read, write) as session:
            # Complete the MCP handshake before sending tool calls.
            await session.initialize()

            print_heading("PokéAPI tools")
            print("  list pokemon              Show the first 50 Pokemon")
            print("  get gender                Look up gender ID 1, 2, or 3")
            for command, (_, _, example) in LOOKUPS.items():
                print(f"  {command:<26} Look up by ID or name (e.g. {example})")
            print("  quit                      Exit the client")

            while True:
                try:
                    # input() blocks while waiting for a line, so run it in a
                    # worker thread. Normalize case and spacing for menu matching.
                    command = " ".join((await asyncio.to_thread(input, "\nChoose a command: ")).lower().split())
                    if command == "quit":
                        break
                    if command in {"list", "list pokemon"}:
                        # Use one canonical command so the formatter handles both spellings.
                        command = "list pokemon"
                        tool, arguments = "List_Pokemon", {"quantity": 50}
                    elif command in {"get gender", "get pokemon gender"}:
                        command = "get gender"
                        identifier = (await asyncio.to_thread(input, "Gender ID (1 female, 2 male, 3 genderless): ")).strip()
                        if identifier not in {"1", "2", "3"}:
                            print("Enter 1, 2, or 3.")
                            continue
                        # The gender tool's MCP schema requires an integer.
                        tool, arguments = "Get_gender", {"gender_id": int(identifier)}
                    elif command in LOOKUPS:
                        tool, parameter, example = LOOKUPS[command]
                        identifier = (await asyncio.to_thread(input, f"ID or name (e.g. {example}): ")).strip()
                        if not identifier:
                            print("Enter an ID or name.")
                            continue
                        # Lookup tools accept text and handle both digits and
                        # names. The mapping supplies the exact argument key.
                        arguments = {parameter: identifier}
                    else:
                        print("Choose a command from the menu above.")
                        continue
                # End the loop cleanly if the terminal or piped input closes.
                except EOFError:
                    break

                result = await session.call_tool(tool, arguments=arguments)
                # MCP results can include non-text blocks. Read the first text
                # block for a tool error or the JSON response fallback.
                message = next((item.text for item in result.content if item.type == "text"), "")
                if result.is_error:
                    print(f"\nError: {message or 'The tool call failed.'}")
                    continue

                # Use structured data when present. Some server responses
                # deliver the same payload as a JSON string in a text block.
                data = result.structured_content
                if data is None:
                    data = json.loads(message)
                print_result(command, data)


# Create the event loop when this file is run as a script.
if __name__ == "__main__":
    asyncio.run(run())
