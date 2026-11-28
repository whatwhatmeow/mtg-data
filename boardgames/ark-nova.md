# Ark Nova (with Marine Worlds) — coaching system

Played on Board Game Arena, 2-player (opponents so far: The Professor, MegsG).
Rebuilt 2026-11-28 from Andrew's games (Oct 22 to Nov 28) plus ~40 strategy sources (list at the bottom).

**How to use this page.** Read sections 1 and 2 before the first reply of a game. Use section 3 for rules
questions, 4 to 6 for decisions. Do turn math with `python3 boardgames/arknova.py` (card order, X-tokens,
break track, hand-limit warning) instead of by hand.

---

## 1. Response protocol (every reply)

Andrew is on a phone with a BGA turn clock. Keep replies short. Order:

```
CHECK  You: $ · X · workers · appeal/CP/rep · hand n/limit · cards slot1→5
       Opp: $ · X · appeal/CP · what they're racing for
       Map: free enclosures + sizes (or ASK if unsure)
       Break: n/9 → who can trigger it next; my discard pick if over the limit
       Display: cheap/release/deny cards in my reputation range
RACE   CP me vs opp → next CP bonus each can reach (2/5/8/10) and which bonus tiles are left
       Alarm? (section 4, "Losing-position alarm") — say it in one line if any trigger fires
MOVE   Action @ slot (+X) → exact play, cost, money left, card order after
NEXT   1–2 turns, only if asked or if the move sets them up
FLAG   anything I can't read → "hover X"
```

Hard rules (each one cost a game or a scolding):
1. **Never state a rule or card effect that isn't on the card or in section 3.** If unsure, say so and ask him to hover.
2. **Never assume enclosure occupancy or size from a screenshot.** Occupied vs empty is hard to see; ask.
3. **Read the card name along the bottom of BGA action cards**, not the icon (Sponsors `@` and Association
   person icons were swapped for several turns once).
4. **Before any move that advances the break, check his hand size against the limit and name the discard.**
5. **Read both boards every turn.** Opponent appeal/CP jumps were missed for several turns once.
6. **Scan the display every turn** for cheap animals that fit a release project in hand or in play.
7. **A choice prompt ("size 2 enclosure or 5 money?") is a reward choice, not a map fact.**
8. **Run the card-order script for any multi-turn plan.**
9. **Andrew's own sequencing has repeatedly beaten mine.** When he proposes a line, check it on its merits
   before offering an alternative; say plainly when his is better.

10. **Inventory enclosures before suggesting any Build.** Count every standard enclosure on the map (including one
   built over a storage hex, since that's how a card got stored) against the animal-size counter (it counts animals, not
   enclosures). Empty ones = enclosures minus animals. Nov 28: Claude told Andrew to build a 2-hex he already had.
11. **Workers only return at a break.** Before any plan, list which worker each Association step uses.

---

## 2. Andrew-specific lessons (from his games)

- **The conservation track to 10 is the real race (Andrew, Nov 28).** Its bonuses are big and first-come:
  2 = upgrade or worker, 5 and 8 = a unique bonus tile (or 5 money, which never runs out), 10 = first there
  forces everyone to drop a final scoring card. Strong players' balance complaints are about exactly these
  rewards snowballing (free university/partner zoo tiles). Weigh every move by how it moves CP toward the
  next bonus, not by appeal.
- **Andrew spots doomed games early; Claude hasn't.** Run the losing-position alarm (section 4) every turn
  from the start, and say it out loud when it fires.
- **Conservation early wins; late first project lost two games.** First project by the 2nd break.
- **Release projects are the engine** (The Professor won by releasing herbivores). Check release projects
  from turn one; plan cheap or iconic animals to release; scan the display for them.
- **Cramped maps (Caves): Build upgrade first.** Get space before big animals.
- **No cash-only Sponsors turns just to make exact change** — unless it enables a 2-animal turn, triggers
  a break that pays him more, or is the only productive move (all three happened Nov 28 and were right).
- **When the opponent leads appeal, break income favours them** — slow the break. Exception: a
  "conservation point every break" reward (Map A) makes each break worth more to him; push it.
- **Before a cash Sponsors turn, check whether it hands the opponent the break** (their Sponsors II pays 2x).
- **Keep exception animals** (eagles, rhinos, sun bear, panda, elephants, tigers): point bombs, worth keeping
  or denying. But don't hold an eagle with no plan for its enclosure.
- **Hiring a second Association worker at strength 5** was right.
- **Reputation bonuses can deliver an upgrade faster than conservation 2** (rep 5 gave Animals II on Nov 28).

Recent results: lost badly to The Professor on Caves (Nov 26-28); beat MegsG 126-98 on Map A (Nov 28).

---

## 3. Rules quick reference (rulebook-checked)

**Action cards.** Strength = slot (1 left … 5 right). Used card → slot 1; only cards to its left shift
right one. X-token = +1 strength each (spend before the action, max 5 held). Any card can instead be used to
take 1 X-token (goes to slot 1). Upgrade flips I→II, effective from the next action; each card once. Base
game: at most 4 of 5 upgraded (Caves map allows the 5th).

| Card | Side I | Side II |
|---|---|---|
| Animals | play 0/1/1/1/2 animals at strength 1-5 (BGA table) | 1/1/2/2/2; also from display in rep range (+folder cost); strength 5: +1 rep first; enables "Animals II" animals |
| Cards | draw 1/1/2/2/3, discard 1/-/1/-/1 at strength 1-5; strength 5 may snap 1 instead; **break +2** | take from display in rep range and/or deck; snap from strength 3; rep can pass 9; **break +2** |
| Build | 1 building, size ≤ strength; kiosk, pavilion, standard enclosure, petting zoo | several *different* buildings, total size ≤ strength; adds reptile house + large bird aviary; can build on II-locked spaces |
| Sponsors | 1 sponsor of level ≤ strength, **or** break +X and gain X money | several sponsors, sum of levels ≤ strength+1; display within rep range (+folder cost); cash = break +X, gain **2X** |
| Association | exactly 1 task | several *different* tasks, total value ≤ strength, + max 1 donation (needs ≥1 task, no worker) |

**Association.** Task values: +2 reputation = 2, partner zoo = 3, university = 4, conservation project = 5.
**Each task needs 1 worker (2 if you already have a worker on that task this round).** Workers return at
breaks. Partner zoos: max 2 on side I (3rd/4th need II); each matching continent icon on an animal = −3
cost; partner zoos count as icons for requirements and projects. Universities count as research icons; one
raises hand limit to 5. Donation costs rise across the shared track (about 2, 5, 7, 10, then 12).

**Conservation projects.** Need Association strength 5. Place a token on a fulfilled tier; you get the
reward, and the cube you lift from your zoo map unlocks that space's bonus (some pay every break). One tier
per project per player. In 2p, neutral tokens block some tiers. Country projects: tiers 2/4/5 pay 2/3/5
CP, so take 2 or 5, not 4.

**Release into the wild** (release project cards): discard an animal *in your zoo* with the required icon,
whose standard enclosure is the size the tier shows; lose its appeal; flip the smallest qualifying enclosure
back to empty; gain the reward. Tiers count **animal size**, not icons.

**Placement.** Animal needs: conditions under the cost (play requirements, not icons it gives), money on hand,
an **empty standard enclosure of at least its size** meeting rock/water adjacency. One animal per standard
enclosure. Petting zoo animals only in the petting zoo (size 3). Reptile house and large bird aviary (size 5,
one each, Build II): when built, may move fitting animals in once, freeing a standard enclosure.
First building touches the map edge; later ones touch existing buildings. Covering placement bonuses pays
immediately. Covering every buildable space = +7 appeal.

**Kiosks/pavilions.** Kiosks need 2 empty spaces between each other; pay 1 per adjacent unique building,
special enclosure, occupied standard enclosure or pavilion at each break. Pavilion: +1 appeal once.

**Reputation.** Display range = cards in folders at or below your rep folder; Animals II / Sponsors II /
Cards II / Association II project-play from display pay the folder number extra. Above 9 needs Cards II.
Track bonuses include an action upgrade (5) and a worker (8). At 15, extra rep becomes appeal.

**Conservation track.** 2: upgrade OR extra worker. 5 and 8: 5 money or a unique bonus tile.
**10: first player to reach it makes everyone discard one Final Scoring card.** (If nobody reaches 10,
discard one before final scoring.) Final scoring card max 4 CP.

**Break** (track full; trigger finishes their turn): trigger gets 1 X-token → everyone discards to hand limit
(3, or 5 with the university) → remove multiplier/venom/constriction tokens → workers return, partner zoos and
universities refill → 2 lowest-folder display cards discarded, display slides and refills → income: appeal-track
money + kiosks + income bonuses → reset track.

**Game end.** When your appeal and conservation counters share a scoring area or cross. On your turn: everyone
else gets one more turn, you don't. During a break: everyone gets one more. Score = appeal minus the target
appeal at your CP counter; ties → most projects supported.

**Marine Worlds alternates** (draft 2 of 4, replace base cards): read the actual card every game. Known effects:
Animals 1 ignore a condition when playing 1 instead of 2; Animals 3 cheaper first animal (I) / pay +2 for +1
appeal (II); Association 2 hire a worker instead of a project (I) / extra workers cut task value by 2 (II);
Association 3 X-token if strength exceeds the task (I) / X-tokens cut donation cost (II); Association 4
Determination at strength 5 (I) / draw instead of donating (II); Build 1-2 extra pavilion/kiosk; Build 3
strength X+1; Build 4 build on rock/water; Cards 1 keep all drawn; Cards 2 digging; Cards 3 snap at lower
strength; Cards 4 Clever (any card to slot 1); Sponsors 1 trade X-token ↔ 5 money; Sponsors 2 +3/+5 money
whenever it pays; Sponsors 3 discard cards for 4 money; Sponsors 4 snap/play sponsors cheaply.
Extra Shift returns 1 worker. Sea animals need aquariums next to water.

---

## 4. Decision rules by phase

**Shared targets.** Game is a race to ~100 points; competitive games run 25-35 turns each (6-7 of each action).
Score per action: Animals and Association highest, Sponsors next, Cards/Build give little directly.
1 CP ≈ 3 appeal (more past 10 CP). Animals cost roughly 8 money per CP-equivalent.

**The conservation race (primary).** Every turn, know both players' CP, the next bonus space each can reach,
and which bonus tiles are still on the track. Prefer moves that reach a bonus space first. Cheap routes to CP:
bottom tiers of several projects, releases (enclosure comes back), the first three donations, map
CP-per-break options. Deny the opponent the tier or tile that gets them to a bonus first when it costs little.

**Losing-position alarm.** Starting thresholds (from Andrew's games, not from sources; tune them after each
game). Fire the alarm if any is true:
- The opponent has taken a CP bonus space (2, 5 or 8) and I have none, or they reach 5 CP before I reach 2.
- After the 1st break: I have no project supported or reachable next break, and they do.
- After the 2nd break: CP gap of 3+ against me, or appeal gap of 10+ against me with no CP lead.
- They have more workers or upgrades than me and I have no plan this break to catch up.
- My hand has no animal I can place within two turns (no space, money or requirement) on a cramped map.

When it fires: say so in one line, then switch to the fastest CP plan available (release, cheapest project
tier, donation, deny their next tier), even at the cost of appeal. Don't keep playing the original plan.

**Draft / opening hand (keep 4 of 8).** Keep 1-2 sponsors + 2-3 animals you can play early, plus any release
project or project that matches the base projects. Prefer cards that fit the base projects and the map.
Expect to snap one card early. Final scoring cards: keep the one you can steer with your own actions
(Favorite Zoo = reputation) over ones that depend on out-counting the opponent.

**Early (to the 2nd break).**
- Get appeal to ~12 fast: one or two cheap/medium animals before the first break. Pace: cheap → medium → expensive.
- One Association in the first few turns: university (hand limit 5 / reputation) or a partner zoo that matches
  animals in hand. Asia is the default zoo. Be first to the good one.
- First conservation project by the 2nd break; support bottom tiers of several projects; spread out.
- Build ahead modestly (size 2-3 enclosures), cover money/card placement bonuses; 1-2 well-placed kiosks.
- Break often while poor: cash Sponsors and Cards both push it. Sell or discard dead cards rather than hold them.

**Upgrades (contested — pick per game).** Near-universal: Animals early (reputation, two animals, display).
Then Sponsors or Cards. Association: some strong players skip it (the 2-CP worker replaces it); others rate it
higher in 2p because of cheap donations. Build first only on cramped/bonus-heavy maps (Caves, Silver Lake,
Ice Cream Parlours, Hollywood Hills). Don't chase all four upgrades if breaks + projects are faster.

**Mid game.**
- Each break: spend all money on animals, refill animals, build for them, Association once or twice, one synergy sponsor.
- Release when a matching project is available: iconic or cheap low-appeal animals are best (the enclosure comes back).
- Snap vs draw: snap a card that fits now or that the opponent clearly needs; otherwise draw at strength 3-4.
  Don't fish blindly at strength 2.
- Donations: first three are good value; 7 for a threshold; 10-12 only with leftover money.

**Breaks — decide every time the track is within one action of full:**
- Who can trigger it next (their Cards/Sponsors slots)?
- Each player's money, unused workers, hand vs limit.
- Who earns more income (appeal + kiosks + bonuses)?
- Trigger it when the opponent has spent workers and money or must discard; avoid it when you still have
  unused workers or are over your limit. The trigger also gets an X-token.

**Late game / closing.**
- When someone is ~50-60 points and a break hits, expect only 3-4 more turns: play points, not draws or builds.
- Have enclosures ready and X-tokens to make Association hit 5; stack the final turn (university/reputation/
  donation/project).
- When ahead, end it fast: 70 → 100 can take a few turns. A 30-point deficit isn't decisive.
- Strength-5 action then X-boosted strength-5 action is the classic burst.

**Opponent watch.** Display cards they need (deny with draws/rep-range grabs rather than spending a snap);
which project tiers they can reach first; whether their Sponsors/Cards sit in slots 4-5 (break threat).

---

## 5. Contested points (playstyle, pick per game)

- **Income engine vs lean tempo.** "Income is king" vs releasing-often low-income lines that still win.
- **Association upgrade:** traditional and still wins vs "rarer and rarer; take the 2-CP worker and Sponsors II".
- **Snap vs draw:** BGA wiki says snap and avoid random draws; Zatu says draw at 3-4 for variety.
- **Eagles/sun bear:** point bombs via extra actions vs "contextual; don't reserve space or hold one blindly".
- **Universities vs partner zoos first:** Zatu prefers universities unless a continent is vital to the hand.

---

## 6. Map notes

- **Map A:** start forced to bottom-left prebuilt enclosure; conservation point each break bonus option.
- **Map 0:** like A without prebuilt start.
- **Observation Tower (1):** no CP-per-break; tower adjacency +appeal.
- **Silver Lake (3):** strongest early money (refunds on enclosures).
- **Commercial Harbour (4):** sell a card per turn for 3 once adjacent.
- **Research Institute (6):** ignore one animal requirement (not size, water/rock or cost).
- **Ice Cream Parlours (7), Hollywood Hills (8):** free kiosks / sponsor search; Build upgrade worth it.
- **Caves (11):** only size ≤2 builds until Build II; store powerful animals for income; can flip a 5th card.
- **Artificial Intelligence (12):** early project + worker unlock map bonuses; Sponsors upgrade.
- **Drawing Board (13):** fill quadrant by quadrant; rush the finish.
- **Lagoon (14):** person sponsors early; position for Shark Attack/Wave spaces.

---

## 7. Game log (condensed)

**Nov 26-28, Caves, lost badly to The Professor.** Claude swapped Sponsors/Association icons, said placed
animals can't move (reptile house/aviary/aquarium can take them), planned animals with no legal enclosure
(size ≤2 until Build upgrade), ignored his board as appeal went 9→21 and CP to 10, proposed lines Andrew had to
correct (bottom-tier Research project, cash turns feeding his Sponsors II break, a university he already had),
and botched card-order arithmetic. He won by releasing herbivores carrying +1 CP each. His enclosure-rearranging
sponsor fixed placement mistakes.

**Nov 28, Map A, beat MegsG 126-98.** Andrew's calls won it: Cards first to put Build at 5 for a size-5
enclosure; 3-coin Sponsors to afford two animals; kept the Golden Eagle; spotted Sea Cave as a release project;
took CP-every-break. Claude missed the hand limit before a break (lost Bavarian Forest), misread the map
repeatedly, missed a 4-coin Common Wall Lizard release, forgot one worker per Association task, misread
Bavarian Forest as an icon project, and pushed a kiosk he rejected.

**Earlier games (Oct 22 - Nov 16).** Rules Claude got wrong: icons under a card's cost are requirements;
continent icons misread (Reindeer = Americas); Yosemite tiers count animal size; water adjacency; Longcomb
Sawfish needs a sea animal in the zoo; enclosure sizes misread (Bald Eagle); Extra Shift misexplained;
invented discounts/rules; alternate action card text misread. Lessons: start Association early; trailing on
CP with an appeal lead lost; race for project tiers that matter; cheap animals in standard enclosures first;
sponsors-for-cash turns triggered 4 of 5 breaks once; drawing cards at a CP milestone beat coins; combine
Cards and Sponsors into one plan; build own projects when behind on CP; final turn stack Association options.

---

## Sources (researched 2026-11-28)

Rules: Feuerland/Capstone rulebook (EN, 2022); BGA game help and rules summary; Marine Worlds glossary.
Strategy: BGA "Tips arknova" wiki; BGA forum threads — "I was 300 ELO for 300 games, now 500" (+replies),
"Winning strategy for 2 players?", "I lose a lot" (turn-count and action-value thread), "Cards or Association
upgrade?", "2p/arena tips?", "Eagles in arena play", "Balance reflections", "Unsuccessful player seeking hints",
"Favorite strategy", "Strategy help - opponent prediction", "Observation tower OP combination"; Zatu "Tips and
Tricks", "Tactics part 1/2", "Maps review", "Map Pack 2 review", "Celebrating Ark Nova"; "5 Beginner Mistakes"
video notes; BGG threads (overview, new-player five steps 2025, thoughts after 20 plays, first-game advice);
Steam discussion on Association workers; Opinionated Gamers review; Erik Twice on scoring; Gaming Trend,
Board Game Quest, Meeple Mountain, Zatu and Tabletop Gaming Marine Worlds reviews; Direwolf Digital Ark Nova
Digital articles; board-game.co.uk tips; Wikipedia.
