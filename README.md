# Roblox Gamepass Tool

A command line tool for managing game passes across your own Roblox accounts. It checks the main account's Robux balance, creates a game pass in the first listed game of each secondary account, and can purchase those passes from the main account.

## Setup

Python 3.9 or newer is required. Install the dependency:

```bash
python -m pip install -r requirements.txt
```

Copy `.env.example` to `.env` and fill in:

| Variable | Meaning |
| --- | --- |
| `MAIN_COOKIE` | `.ROBLOSECURITY` cookie of the main account |
| `ALT_COOKIES` | Comma separated cookies of secondary accounts |
| `GAMEPASS_NAME` | Name for created game passes |
| `GAMEPASS_DESCRIPTION` | Optional description |
| `GAMEPASS_COST` | Positive integer price in Robux |

Run the tool:

```bash
python main.py
```

## How it works

The menu offers balance lookup, game pass creation, and purchase. Created pass IDs are stored in `passes.txt`. Before buying, the program asks you to type `BUY` and checks the listed price and seller information. Purchased IDs are removed from the pending list.

The `.env` file, legacy `config.json`, pending pass IDs, and local logs are ignored by Git. Account passwords and cookies are not written to output files. Legacy `passes.txt` entries containing usernames and links are not supported; use one game pass ID per line or create the passes again.

Creating and purchasing game passes changes Roblox account data and purchasing spends Robux. The tool depends on the current behavior and availability of Roblox HTTP APIs. Live account operations were not part of the repository checks.
