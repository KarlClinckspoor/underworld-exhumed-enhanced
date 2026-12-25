# Mods

Some mods for the original games change bytes of the executable (`UW.EXE`, `UW2.EXE`), such as the level and square a new game starts on. The ports cannot take such an executable: they run their own compiled code, and they check that the executable is the GOG release's before reading its data (`src/port/mem/fardata.c`). So the ports take the same settings another way. They are port-only and off unless set; with nothing set, the game is exactly as before.

A mod's other files need nothing new. A file in the port's home folder is read in place of the game's own, so a mod's `DATA\LEV.ARK`, `DATA\STRINGS.PAK` or pictures go in `DATA` in a home folder of its own, started with `--home`. Its saved games stay there too.

## Start level and square

| Setting | Command line (this run only) | Settings file (`uw1port.cfg` / `uw2port.cfg`) | Values |
|---|---|---|---|
| Start level | `--start-level N` | `start-level=N` | 1 to 9 (UW1), 1 to 80 (UW2) |
| Start square | `--start-square X,Y` | `start-square=X,Y` | 1 to 62 each |

`off` (or nothing) is the game's own: level 1, square (32, 2) in UW1 and (19, 48) in UW2. Either can be set without the other, but a level set alone keeps the game's own square, which on another level may be solid rock, so give both.

- **The start is an arrival.** The game starts as it always does, and then its own level change (`new_player_pos`) takes the player to the level and square given, as a teleport would (`port_mod_start` in `src/ui/MAINMENU.C`). So whatever the game does on arriving at a level happens: UW1's level 7 takes the mana while the orb stands, for example. Level 1 is loaded first, and left as a player leaves it.
- **A square the player does not fit on** (a diagonal wall, say) gives way to one near it that can be reached from it, by the game's own search. The log says where the game started: `mods: a new game starts on level 10, square (30, 29)`.
- **With no room near the square the player dies at once**, as after any teleport into rock, and the log says so: `mods: level 7 has no room for the player at or near square (1, 1)`.
- **The level must have a map** in `LEV.ARK`: the game's, or a mod's in the home folder's `DATA`. UW2's has maps for 42 of its 80 levels: 1 to 5, 9 to 18, 25, 26, 33, 34, 41 to 52, 57 to 59, 65 to 69 and 71 to 73. A level without one stops the port with a message before the game starts.
- **Nothing else of the story is set.** The quests, conversations and everything a game changes on its way down are as at the start, so a mod that starts deeper sets up what it needs in its own `LEV.ARK`.

## Recordings

Both settings change play. A session played with either says so in its log (`mods: start level 2; start square (33, 5) (not as DOS)`), and its recording, `RECORD.OUT`, holds them, in a format of its own (7) that DOS refuses. So the recording alone is enough to replay the session. A replay never takes them from the settings file, and `--start-level` or `--start-square` with `--replay` is refused. A session without them is recorded as before.

The settings are read by Exhume's `runtime/port/sys/mods.c`, the same for both games. `tools/modcheck.py`, in `make test`, checks them.
