# The Hero's journey

The ports log where the player went and what happened on the way: each square entered, items gained and lost, kills, conversations, damage, deaths, teleports, saves and restores. The [Ultima Cartographer](https://github.com/KarlClinckspoor/UltimaCartographer) draws the logs over its maps of both games' levels.

## Where the logs are

A player's run writes `journeys/YYYYMMDD-HHMMSS.jsonl` in the port's home folder, under the same name as the session's folder in `recordings/`. The file is made when a game starts or is restored, so a session that only shows the menu leaves none. Unlike the recordings, of which the newest five are kept, the logs are all kept. A log holds one line of about 40 bytes for each square entered or event.

To turn logging off: the settings screen's Game tab ("Hero's journey log"), `journey=0` in the settings file, or `--no-journey` for one run.

`--journey FILE` writes the log to FILE, and works for a replay, so an old recording can be given one (from a build that replays it as it was played):

    uw1port --data GAME --home OUT --replay recordings/STAMP/RECORD.OUT --journey STAMP.jsonl

A log is never written over: if FILE exists, the port says so and stops.

## A replay is checked against the log

When a recording is replayed from `.../recordings/STAMP/RECORD.OUT` and `.../journeys/STAMP.jsonl` exists, the port compares each entry as it goes. At the end it says how many matched; at the first difference it prints both entries, and it exits with status 4. A replay that stops before the log's end still matches. A log made by another build is still checked, with a note saying so.

## The format

JSON lines. The first is a header:

    {"journey":1,"game":"uw1","build":"0123456789abcdef","fields":["event","level","x","y","z","clock","hp","a","b"]}

`build` is a hash of the program. Each other line is an array of the values named by `fields`:

| Field | Meaning |
|---|---|
| `event` | what happened, below |
| `level` | the level, from 1 |
| `x`, `y` | the tile, 0 to 63, y from the south |
| `z` | the player's height, in the units of a tile's floor height |
| `clock` | the game's clock, in seconds |
| `hp` | hit points |
| `a`, `b` | depend on the event; 0 where not listed |

| Event | When | `a` | `b` |
|---|---|---|---|
| `new`, `start` | a new game; a game already under way when logging began | | |
| `step` | the player is on another square, or at another height | | |
| `save`, `restore` | a game saved or restored | slot | |
| `teleport` | moved to another place on the level | | |
| `level` | arrived on another level | | |
| `get`, `lose` | an item gained, or lost or used up | item id | count |
| `hurt` | hit points lost | how many | |
| `levelup` | an experience level gained | the level | |
| `kill`, `talk` | the player killed a creature, or began a conversation | its item id | its `whoami`, 0 if unnamed |
| `death`, `resurrect` | died; brought back, at the silver tree (UW1) or by the blackrock gem (UW2) | | |
| `jail`, `dream`, `wake` | UW2: jailed by the guards; the dream of the Void begins and ends | | |
| `ending` | the game was finished | | |

Notes on `get` and `lose`: what the player carries is counted once a pass of the main loop, bags and the object on the cursor included, and compared with the last count. So moving things about in the pack logs nothing, and an item that changes into another is a `lose` and a `get`. Lighting a light or opening a bag is not a change. A rune in the rune bag counts as its stone.

## In the code

`src/port/sys/journey.c` makes the entries and `src/port/sys/journeylog.c` writes and checks them; both files are the same in the two games. The game calls them from port-only lines (`#ifndef __TURBOC__`), so the DOS programs are unchanged. The log only reads: nothing in it draws a random number, loads anything or reads the host's clock through the game, since any of those would make a replay leave its recording. `tools/journeycheck.py`, in `make test`, checks the log and the comparison; the repository's `tools/journeylogcheck.py`, which it runs, checks `journeylog.c` on its own.
