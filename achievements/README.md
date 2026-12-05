# Kirby Mass Attack achievements

This directory contains the original Recomp Achievements list and badges for
the Kirby Mass Attack recomp. It is a **starter set**, not a copy of another
service's set.

## Why the RetroAchievements set is not imported

RetroAchievements permits titles, descriptions and metadata to be referenced,
but its trigger logic is proprietary and its badge art is owned by the set's
contributors. Recomp Achievements also requires each set to be original. The
list and badges here were written for this project; the RA page was used only
as a coverage reference.

## Current set

| ID | Achievement | Points | Trigger |
|---:|---|---:|---|
| 1 | Fruitful Journey | 10 | `0xH30182C>=99` |
| 2 | Fruit Feast | 25 | `0xH30182C>=99_0xH301834>=99` |
| 3 | Every Last Medal | 10 | `0xH2FF65C=95` |
| 4 | Score Attack | 5 | `0xX2FE1F0>=50000` |
| 5 | High Score | 10 | `0xX2FE1F0>=100000` |
| 6 | Score Hunter | 25 | `0xX2FE1F0>=250000` |
| 7 | Score Master | 25 | `0xX2FE1F0>=500000` |
| 8 | Score Legend | 50 | `0xX2FE1F0>=1000000` |
| 9 | Titan | 10 | `0xH37A20A=129` |

The addresses are retrospective NDS main-RAM addresses minus `0x02000000`, as
used by rcheevos' Nintendo DS map. They come from the game's published
Action Replay codes for the USA release and were checked against a 100% save
RAM dump. Recomp Achievements reads them through the runner bridge:

- `0x0230182C` and `0x02301834`: stage fruit counters.
- `0x022FF65C`: current-stage medal byte (`0x5F` = all medals).
- `0x022FE1F0`: minigame score (32-bit little-endian).
- `0x0237A20A`: giant-Kirby state (`0x81` while active).

## Not mapped yet

Story bosses, island completion, the 100% medal/gold-star/checklist sweep, and
the individual minigame completion flags need their save/RAM fields identified.
They are intentionally absent rather than guessed. The RA page lists 95
achievements; this first set covers 9 verifiable variables and leaves the
story/completion layer for the next mapping pass.

The boss stage IDs are confirmed from the game's stage map:

| Boss | Stage ID |
|---|---|
| Whispy Woods | `0111` |
| Lady Ivy | `0212` |
| King Dedede | `0312` |
| Skullord | `0412` |
| Necrodeus | `0505` |

The Europe ROM builds and reaches file select/stage select with the USA 100%
save, but a stable "boss defeated" write has not been isolated yet. The stage
record buffer and the save's 0x1000 metadata block were inspected without a
reliable per-boss trigger. No guessed boss rules are published.

## Install / submit

Recomp Achievements hosts memory lists itself. To make this set live:

1. Claim `kirby-mass-attack-recomp` on RecompLauncher and open its Achievements
   page.
2. Import `kirby-mass-attack.json`, or copy its entries into the set editor.
3. Upload the matching badges from `badges/` (IDs map to the file prefixes).
4. Use the launcher's draft playtest to confirm the triggers in normal play.
   The memory addresses above are known variables, but they have not each been
   observed transitioning during a normal playthrough.
5. Publish when the set is checked.

The list's `copies` value is the verified USA ROM SHA-1
(`90052239cb1598da0a44ce70d516fb82bd1a83d5`). `versions` currently matches the
launcher's `0.2.0`; update it when the recomp version changes.

## Regions

The current list is USA-only. Europe (`TADP`, SHA-1
`384923366aac7f0722663c12a5fdbd5a420833f1`) builds and runs through the same
launcher path, but does not receive this list because its RAM addresses differ.
The published Europe Action Replay codes show a `0x9A0` offset for several
variables; that is not enough to publish the full set without checking the
Europe save/RAM layout. Keep the USA copy in this list until a Europe list is
mapped and tested, so Europe players do not receive rules that read the wrong
addresses.

## Badges

`badges/01-fruitful-journey.png` through `badges/09-titan.png`
are original 64x64 monochrome marks rendered by
`tools/render_achievement_badges.py`. `badges/set-icon.png` is the 96x96 set
icon. They contain no RetroAchievements or game artwork.

## Validation

The bridge was tested with a fake RecompLauncher named pipe:

- `hello` reports `console: "nds"`, `memory: true`, and the recomp id.
- The list loads with `list_ok` and `rules: 9`.
- Injecting each trigger's value produced unlocks for IDs 1-9.
- The channel also reports `save_loaded` and closes cleanly.

This validates the bridge, memory mapping, list syntax and rule evaluation. It
does not substitute for a normal-play trigger audit.
