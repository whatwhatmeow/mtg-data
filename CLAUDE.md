# mtg-data: read this first (it replaces exploring the repo)

Andrew's one home for the things Claude kept rebuilding. Don't list files or read the README; use this map.

| Need | Where | How |
|---|---|---|
| Card text, legality, prices, Game Changer, Marvel printing | `data/cards.csv.gz` (one row per printing) | `python query.py "SQL"`; table `cards`, view `oracle` (one row per card) |
| Bracket rules / grade a deck | `rules/brackets.json`, `tools/bracket_check.py` | `python tools/bracket_check.py [--live FILE] [deck ids]` |
| Simulate a deck | `sim/` | `sim/common.py` for profiles, deck loading, paired comparisons; deck-specific engines in `sim/vault/<id>/` |
| Deck vs deck (whole vault) | `sim/arena/` | `python sim/arena/run.py` (help text lists modes); per-deck hand-written cards in `sim/arena/modules/`; `ABOUT.json` has the module to-do list |
| A vault decklist | `decks/<doc_id>.json` | read with Python; never print a whole deck into the chat |
| What Andrew owns | `collection/` | not imported yet; ask before assuming ownership |
| Board game coaching | moved to the `whatwhatmeow/boardgame-notes` repo | clone that repo instead |

## Card data
- Columns: id, oracle_id, name, set_code, set_name, collector_number, released_at, rarity, layout, mana_cost, cmc, type_line, oracle_text, power, toughness, loyalty, color_identity (letters, e.g. `BRU`), keywords, commander_legality, price_usd, price_usd_foil, price_usd_etched, finishes, promo, promo_types, digital, game_changer, marvel.
- `oracle` view adds cheapest_usd, printings, sets, game_changer, marvel_printing.
- Helpers: `ci_within(color_identity,'UBR')`, `ci_has(color_identity,'U')`.
- Marvel-only decks: `WHERE marvel_printing = 1`. A card counts if any printing is from a Marvel product, even when Andrew's copy is an older printing. Rule and limits are documented at the top of `update.py`; hand-add missed Secret Lair drops in `data/marvel_extra.json`.
- Bracket checks: use `tools/bracket_check.py`, not the `game_changer` column alone (see Brackets).
- Prices are from the last refresh (`data/meta.json`), not live. Weekly prices live in the separate `mtg-prices` repo.
- Always `LIMIT` queries and select only the columns needed.

## Brackets
- `rules/brackets.json` is the rulebook: official limits, Game Changers by category, land-denial list, known two-card combos, and Andrew's house calls. The vault's `meta/brackets` holds the short version. Never quote bracket rules from memory.
- Before any bracket advice, compare `checked` with `next_updates`. If an update date has passed, or Andrew says the rules changed, read the official Wizards article and update both copies first.
- The tool gives the lowest bracket the card list allows. Speed, intent, and unlisted combos still need judgment. Report the official bracket and the house call separately.
- For current results use `--live` with a `db_list` of the vault's `decks` saved `as_file`; `decks/` here can lag.

## Decks
- `decks/` mirrors the Commander Deck Vault (artifact `48f5fbde-afec-4fad-ab09-ffafadbe3d1b`). The vault stays the source of truth.
- After every vault write, make the same change to `decks/<doc_id>.json` and commit it in the same session.
- Whole-vault questions ("which deck wants this card?") are answered from `decks/` with a Python script, never with `db_list`.

## Simulators
- New sim: write only the `Game` class and a top-level `play(deck, profile, rng)`; import everything else from `sim/common.py`. Save it under `sim/<deck id>/` and commit, so it is never rewritten.
- Use `PYTHONHASHSEED=0` and the paired-seed `compare()` so runs are repeatable.
- The engines in `sim/vault/<id>/` are edited here; the vault's `tools` collection may hold older files (too big to write back cheaply). Each folder's `ABOUT.json` says how to run it and what it models; update it with every change. The importer keeps the repo copy when its `updated` date is newer.
- Arena: add a deck's unusual cards as hooks in `sim/arena/modules/<deck>.py` (see `jace.py`), never a separate game engine. Update `sim/arena/ABOUT.json` with each module and result.
- `python sim/vault/check.py` runs every engine on today's lists and names cards a sim doesn't model. Run it after deck changes.

## Board games
- Board game notes now live in `whatwhatmeow/boardgame-notes` (moved 2026-11-28). Don't add them here.

## Committing
- Andrew is new to GitHub: commit and push to `main` yourself; don't hand him branches or pull requests.
- `git pull --rebase` first: two scheduled jobs also commit here (monthly card data) and in `mtg-prices` (weekly prices).
