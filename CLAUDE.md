# mtg-data: read this first (it replaces exploring the repo)

Andrew's one home for the things Claude kept rebuilding. Don't list files or read the README; use this map.

| Need | Where | How |
|---|---|---|
| Card text, legality, prices, Game Changer, Marvel printing | `data/cards.csv.gz` (one row per printing) | `python query.py "SQL"`; table `cards`, view `oracle` (one row per card) |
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
- Bracket checks: `WHERE game_changer = 1`. Never check the Game Changers list on the web.
- Prices are from the last refresh (`data/meta.json`), not live. Weekly prices live in the separate `mtg-prices` repo.
- Always `LIMIT` queries and select only the columns needed.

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
