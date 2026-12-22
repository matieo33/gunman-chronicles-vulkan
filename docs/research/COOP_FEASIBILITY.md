# Co-op campaign: feasibility study

Date: 2026-12-22. Research only: no code was changed and nothing described as "proposed" exists.

Labels used below:

- **[V]** verified: read in this repository's source or map data, or seen in a test run.
- **[R]** reported by a linked external page and not checked independently.
- **[H]** hypothesis or judgement.

Paths starting with `dlls/` are in `src/game/dlls`; paths starting with `engine/` are in `external/xash3d-fwgs/engine`. Line numbers are for the
tree at commit `dcd35eb`.

## 1. Executive summary

**A co-operative campaign is realistic, and most of it can be done in the game DLL.** The usual blocker, missing game source, does not apply:
this project already compiles the complete server and client DLLs from decompiled source.

**Recommended approach: D (hybrid), weighted heavily towards A.** Add a dedicated co-op rules class to the existing server DLL, fix the places that
assume one player, and adapt maps with server-side entity patches. Leave the engine alone until a prototype proves that something needs changing.

| Question | Answer |
|---|---|
| Is the engine able to host it? | Yes in principle: up to 32 clients, server-side movement and damage, map entity overrides [V] |
| Does co-op half-exist already? | The engine has a `coop` variable, but Gunman's DLL then uses its single-player rules [V] |
| Is a large part of the campaign ordinary? | 21 of 68 maps have none of the special entities that need individual work; 14 more have only narration [V] |
| What is hardest? | Level changes and persistent state, then cameras, scripted failures, the tank and the final maps |
| Is an engine fork needed? | Not for the prototype. Possibly small patches later |
| Do the renderers matter? | No. The server never learns which renderer a client uses [V] |
| Overall difficulty | Prototype: Moderate. Whole campaign at good quality: High |

**Three facts shape the design:**

1. In multiplayer the engine always performs a plain map change. Players, monsters and global state are not carried over [V]. The game DLL has to do this.
2. `coop 1` with today's DLL gives several clients under single-player rules. In headless tests 5 of 70 maps crashed that way (section 4) [V].
3. Multiplayer has never been tested in this project ([known issues](../project/KNOWN_ISSUES.md)). Ordinary two-player deathmatch should be tried before any co-op code is written.

## 2. The existing multiplayer

### What is there [V]

The multiplayer is Half-Life SDK deathmatch and teamplay with Gunman weapons and values.

| Part | Where | Notes |
|---|---|---|
| Rules selection | `dlls/gamerules.cpp:239` `InstallGameRules` | Tests `deathmatch` and `mp_teamplay`. Never tests `coop` |
| Deathmatch rules | `dlls/multiplay_gamerules.cpp` `CHalfLifeMultiplay` | `IsMultiplayer()` and `IsDeathmatch()` always return true |
| Team rules | `CHalfLifeTeamplay` | Used when `mp_teamplay` is set |
| Damage values | `RefreshSkillData`, line 89 | Replaces the single-player damage table |
| Starting equipment | `PlayerSpawn` | Fists, cooled minigun customization, gauss pistol |
| Respawning items | same file | Items after 30 s, weapons and ammo after 20 s |
| Monsters | `FAllowMonsters`, line 940 | Off unless `mp_allowmonsters 1` |
| Server variables | `dlls/game.cpp:28-45` | Time and frag limits, friendly fire, fall damage, flashlight and others |
| Maps | game data | `frontier`, `highnoon`, `meltdown`, `rusted`, `takeoff` |

### What can be reused

| Reusable | Needs change |
|---|---|
| Player connection, spawning, death, scoreboard, chat | Rules class, spawn selection |
| Weapons: they already have multiplayer branches and client prediction | Damage: co-op should use the single-player table |
| Weapon customization: `cust_*` commands go through the server (`dlls/client.cpp:385`, `dlls/player.cpp:3481`) | Nothing known; needs testing |
| Teams and friendly-fire checks | Make all players allies |
| Item respawn code | Different policy for a campaign |

**`IsMultiplayer()` carries two meanings** in this code: "several clients are connected" and "use deathmatch balance". Co-op needs the first without the
second, so every use has to be reviewed. This is a main reason to add a rules class instead of setting variables.

### Existing co-op leftovers [V]

- `respawn()` in `dlls/client.cpp:132` already respawns the player when `coop` is set.
- `EntSelectSpawnPoint` in `dlls/player.cpp:3059` has a co-op branch: `info_player_coop`, then `info_player_start`. It does not call
  `IsSpawnPointValid`, so players can appear inside each other. It is only reached when the rules report `IsCoOp()`, which the single-player rules do not.
- No map contains `info_player_coop`. Of the campaign maps, 37 have one `info_player_start`, 24 have two, 6 have three and 1 has four.

## 3. Source, SDK and binaries

| Item | State |
|---|---|
| Server and client DLL source | **Available**: decompiled from the retail DLLs, compiles for x64, in `src/game` [V] |
| Engine and renderer source | **Available**: w23's `vulkan` branch at `c3c8dad5`, protocol 49 [V] |
| Map geometry | Compiled BSP only. The entity text inside is readable and editable [V] |
| Original map sources, official Gunman SDK | Not found. Some repositories have "SDK" in their name; that does not make them official |
| Retail binaries | 32-bit. This 64-bit engine cannot load them [V] |

**What decompiled source means here.** It can be read and changed like ordinary source, so little new reverse engineering is needed. It has never been compared with
the 32-bit game in multiplayer, and a decompilation mistake would look like a co-op bug [H].

### Legal position

This is not legal advice. See [DEPENDENCIES.md](../project/DEPENDENCIES.md).

- The engine is GPL-3.0-or-later. Distributing an engine binary means offering its source.
- The Half-Life SDK licence limits use to non-commercial work on Valve games.
- Gunman's own code, maps, models and sounds belong to their owners. The origin and licence of the decompiled source are not established.
- Distribute entity **changes** as small patches where possible, and require everyone to own the game. A complete `.ent` file contains the map's original entity text.
- The combination of GPL engine and SDK-derived game DLL is a known open question in this ecosystem. Get advice before publishing binaries.
- TWHL forum users say the Sven Co-op team could not officially convert Gunman without the original developers' consent [R]
  ([thread](https://twhl.info/thread/view/19779); only a search excerpt could be read).

## 4. What Xash3D FWGS provides

### Useful capabilities [V]

| Capability | Where | Use |
|---|---|---|
| `coop` turns `deathmatch` off | `engine/server/sv_init.c:828`, `:1006`, `:1020` | Mode selection. Passed to the DLL in `gpGlobals->coop` |
| Dedicated and listen servers | `-dedicated`; dedicated servers use 4 to 32 slots | Hosting |
| **Entity override** | `SV_ReadEntityScript`, `engine/server/sv_game.c:831` | A `maps/<name>.ent` newer than the BSP replaces its entities |
| Entity export | `SV_WriteEntityPatch`, `sv_game.c:782`, command `entpatch` | Starting point for a patch |
| Per-map configuration | `maps/<map>_load.cfg`, `sv_init.c:975` | Server variables for one map |
| Map check ignores entities | `CRC32_MapFile`, `engine/common/mod_bmodel.c:4040` | Entity patches do not trigger a "map differs" error |
| Optional physics interface | `Server_GetPhysicsInterface`, `engine/server/sv_phys.c:2105` | DLL control over entity loading, without an engine change |
| Fake clients | `SV_FakeConnect`, `engine/server/sv_client.c:564` | Automated tests |
| Voice, downloads from a web server, rcon, bans | engine | Hosting |

### Limits that affect co-op [V]

| Limit | Where | Consequence |
|---|---|---|
| No smooth transitions with more than one slot | `sv_game.c:750` | The landmark is dropped and the next map starts fresh |
| Global state is reset on such a change | `engine/server/sv_save.c:2193` | `env_global` values are lost |
| "Can't save multiplayer games" | `IsValidSave`, `sv_save.c:513` | No engine saves; co-op needs its own checkpoints |
| 1200 entities by default | `common/defaults.h:203`, configurable up to 8192 | Enough: the highest count seen after loading was 686 (`demo7`) |
| Lag compensation is off | `AllowLagCompensation` returns 0, `dlls/client.cpp:1630` | Aiming at fast monsters suffers at high ping. Can be enabled later |

### Test: the campaign under `coop 1` with the unmodified DLL

The build was staged to a scratch folder. Each of 70 maps (68 campaign maps plus `mayan1` and `mayan3a`) ran for 17 seconds on a dedicated server with
`coop 1`, four slots and **no player connected**.

| Result | Maps |
|---|---|
| Still running | 65 |
| Crashed (0xC0000005) | 5: `city1a`, `city1b`, `rebar2a`, `rebar2b`, `west1` |

- For the first four, the log shows the same crash: `CDirectSentence::PlaySound`, `dlls/speakers.cpp:368`. It plays narration on entity 1 without checking that a player exists there.
- The `west1` log ended before the stack trace. The same entity type, `player_speaker`, had fired there too, so the cause is probably the same [H].
- No surviving map fired a `player_speaker`.

This shows that maps load and run with no player. It does **not** show that they can be played: no client was connected.

## 5. Proposed architecture

Everything in this section is a proposal.

```
 maps/<map>.ent patches ----+
 co-op map data file -------+--> CCoopRules (server DLL)
                                 |- players: join, spawn, death, spectate, reconnect
                                 |- progress: level changes, globals, checkpoints
                                 |- scripts: cameras, narration, fade, "fail" events
                                 |- balance: damage table, monster health, items
                                 v
                       existing Gunman entities, monsters and weapons
                                 v
                        unmodified Xash3D networking --> clients (GL or Vulkan)
```

**`CCoopRules`** returns `IsMultiplayer()` true, `IsDeathmatch()` false and `IsCoOp()` true. `InstallGameRules` selects it when `coop` is set.
Single-player and deathmatch keep their classes.

### Player management

| Need | Proposal |
|---|---|
| Spawning | Rank candidates: active checkpoint, landmark, `info_player_start`, near a living team-mate. Reject any that fail a hull trace |
| Blocking each other | Allies do not collide, or are pushed apart. This changes `pm_shared`, so client and server must match |
| Death | First version: respawn after a delay at the checkpoint. Later: optional survival mode |
| All dead | Restart the map from its entry checkpoint |
| Late join | Spawn at the team's latest checkpoint with a defined minimum loadout |
| Reconnect | Keep health, ammo and weapons for a few minutes under a random token given to the client; do not rely on the name |

### Progression and level changes

This is the most important subsystem. `CChangeLevel::ChangeLevelNow` (`dlls/triggers.cpp:1547`) only checks whether **player 1** is in the transition volume (`:1566`).

1. A player touches the exit. The server starts a vote or countdown, or waits for a configurable share of living players.
2. The DLL stores each player's inventory, the campaign globals, the landmark offset and the next map. DLL memory survives a map change because the engine keeps
   the library loaded [V].
3. The engine performs its plain map change.
4. The DLL restores globals before entities act on them, then places players relative to the landmark or at a start point.
5. It writes a small checkpoint file: map, entry point, globals and inventories.

**Going back.** Most campaign links are two-way, but a revisited map would restart with all its monsters. Block return travel by default. The exception is the `rebar2*`
section, a hub with branches that use the global states `event2` and `blowup`. It needs explicit flags for what has been completed.

### AI

Much of the monster code already handles several players [V]. `CBaseMonster::Look` (`dlls/monsters.cpp:321`) collects every visible client and
`BestVisibleEnemy` (`:2611`) chooses by relationship, then distance.

Places that take the first player or entity 1 need a "nearest", "activator" or "all players" rule [V]:

| Group | Locations in `dlls/` |
|---|---|
| Narration, music, effects | `speakers.cpp:366`; `triggers.cpp:783`, `:864`; `effects.cpp:1803`, `:2073` |
| Movement and progress | `triggers.cpp:1565` (exit), `:2049` (teleport), `:2480` (camera) |
| Player state | `player.cpp:5149`, `:5184`, `:5229` (HUD, strip, equipment) |
| Monsters and allies | `talkmonster.cpp:510`, `:550`, `:1281`; `schedule.cpp:1066`, `:1348`; `aigirl.cpp:162`; `cricket.cpp:251`, `:406`; `gunner.cpp:1549`; `camera.cpp:301` |
| Vehicles | `vehicletank.cpp:267`; sound only: `chopper.cpp:608`, `rustflier.cpp:616` |

`apache.cpp`, `osprey.cpp` and `gman.cpp` contain the same pattern but are not compiled, so they can be ignored.

Scale monster **health** by player count first. Extra monsters are riskier: scripts count deaths and squads have fixed sizes.

### Scripts and events

`trigger_once` and `trigger_multiple` already fire once however many players touch them. The special entities need a policy each. Counts are for the 68 campaign maps [V].

| Entity | Count | Problem | Proposal |
|---|---:|---|---|
| `player_speaker` | 72 in 27 maps | Removes itself in multiplayer (`speakers.cpp:350`), otherwise plays on entity 1 | Play to everyone |
| `trigger_camera` | 37 in 9 maps | Controls one player | Shared view, everyone frozen and protected, vote to skip |
| `player_loadsaved` | 15 in 11 maps | Runs `reload` on the server unless in deathmatch | One player's mistake: respawn that player. Mission failure: restart from the checkpoint |
| `trigger_autosave` | 167 in 59 maps | Engine saves are unavailable | Use the positions as checkpoint candidates |
| `trigger_gunmanteleport` | 8 | Moves player 1 | Move the activator or the whole team, chosen per map |
| `player_weaponstrip`, `player_giveitems` | 5, 1 | Fall back to player 1 | Apply to everyone, and to later joiners |
| `player_togglehud` | 15 | Falls back to player 1 | Apply to everyone, and to later joiners |
| `env_global` | 7 | Reset by the engine | Store in the DLL |
| `vehicle_tank` | 3 | One driver, no passengers | See below |

Doors that close behind one player also need attention. They cannot be found reliably from entity data; each map has to be played. A "teleport to team" command
is a cheap safety net.

**The tank** (`city3a`, `west5b`, `end1`). Entering it hides the player and makes them non-solid (`UseVehicle`, `dlls/vehicletank.cpp:1337`). First version: one driver,
others follow on foot or teleport to the tank at checkpoints. Passenger seats are a later feature. The final boss fires different targets depending on whether a tank has a driver
(`dlls/endboss.cpp:135-150`), so `end1` needs its own pass.

### Weapons and combat

- Use the single-player damage table, not `CHalfLifeMultiplay::RefreshSkillData`.
- Friendly fire off by default.
- Pickups: each player may take each weapon once; ammo and health respawn slowly or are given per player.
- Check every multiplayer branch in the weapons for deathmatch values.

### Networking

Clients send input; the server runs movement, weapons, damage and scripts [V]. That is already the right model. Add only a few messages: checkpoint reached, exit countdown,
camera state, team status. No new protocol is needed for these: the DLL can register its own user messages.

## 6. Renderer and configuration compatibility

`ref_gl` and `ref_vk` are client modules. OpenGL and Vulkan players should therefore be able to share a server [H: follows from the code, not tested].

| Category | Contents | Policy |
|---|---|---|
| **A. Presentation only** | Renderer, ray tracing, resolution, FOV, HUD scale, post-processing, texture replacements, subtitles, music, key binds | Never checked, never a reason to refuse |
| **B. Affects play** | Client DLL version (movement and weapon prediction), player hitbox size | Same co-op build required |
| **C. Required content** | Map geometry, models, sounds, sprites | Map checksum by the engine; missing files reported or downloaded |

- Some items in A can give a small advantage, for example bright textures. In co-op this is acceptable.
- Entity patches stay on the server and need no client copy.
- Other players are drawn by the engine's own model code in both renderers; the client DLL has no custom player renderer [V].
- Replacement models with different bounds or animation timing belong in B. Only the server's model decides hits, but the difference looks like bad hit detection.

## 7. Security and integrity

**Goal:** a fair, stable community server, not a competitive anti-cheat.

| Can be enforced by the server | Can be detected by heuristics | Cannot be guaranteed |
|---|---|---|
| Position, speed, health, ammo, damage, inventory, progress | Speed-up of the client clock | That the client program is unmodified |
| Protocol version | Implausible aim or reaction | That a reported file hash is true |
| Map geometry of an honest client | Command flooding | Absence of wallhacks or aim assistance |

**Already in the engine [V]:** connection challenges, rate limits per address, `sv_connect_max_per_ip` (`engine/server/sv_main.c:158`), command checks in
`SV_ParseClientMove` (`sv_client.c:3423`), clock checks in `SV_CheckCmdTimes` (`sv_main.c:249`) with `sv_speedhack_kick`, passwords, bans, logs and file consistency
(`engine/server/sv_custom.c:83-243`).

**Limits of the consistency check [V]:** the client reports its own hash and the server compares four bytes of it. It catches accidental mismatches, not a determined cheater.

**Proposed for the first version:**

1. Refuse a different co-op build, with a message naming the needed version. This handshake has to be written.
2. Keep the map checksum. Check only a short list of gameplay files, never textures or HUD files.
3. Validate every client command that touches progress: votes, teleport, checkpoint restart, skip.
4. Make skip, restart and return to checkpoint votes with cooldowns, so one player cannot disrupt the game.
5. Password, kick and ban for hosts. Keep rcon off unless needed.
6. Treat DLLs as executable code: never deliver them through in-game downloads.

Griefing (blocking doors, rushing exits, wasting items) is more likely in co-op than cheating. Items 3 and 4 and non-colliding allies address it.

## 8. Comparison of approaches

| | A. Extend the game DLL | B. Reconstruct the logic | C. Extend the engine | D. Hybrid |
|---|---|---|---|---|
| Idea | Co-op rules in `src/game/dlls` | Rewrite Gunman's logic, or script it on another base | Multiplayer transitions and saves in Xash3D | A, plus entity patches, plus engine patches only if proven necessary |
| Feasibility | High | Technically possible, poor value | Possible | **High** |
| Source access | Complete | Not needed again | Complete | Complete |
| Reverse engineering | Little | Very large | Little | Little |
| Complexity | Moderate to High | Very High | High | Moderate to High |
| Maintenance | Own code only | Whole game | Conflicts on every engine update | Low while engine patches are few |
| Compatibility | Any matching build | New content base | Needs this engine on the server, perhaps on clients | As A |
| Security | Server decides | Depends on the base | Larger attack surface in network code | As A |
| Performance | No concern seen | Unknown | Saving with many clients could stall | As A |
| Main limitation | Map quirks need data | Loses exact behaviour | Does not solve single-player scripts | Two places to look: code and map data |
| Conventional time | 5 to 8 months full-time | Years | 2 to 4 months, on top of A | **5 to 9 months full-time** |

**B has a public precedent.** [SvenCoop-GC](https://github.com/MisterCalvin/SvenCoop-GC) rebuilds Gunman's weapons and monsters in Sven Co-op scripts. It describes itself as
mostly incomplete and includes only a few campaign maps. This project already has the logic that such a port must recreate.

**C is not justified now.** The engine's refusal to carry state between maps can be handled in the DLL; the projects in section 15 do so. Reconsider it only if
DLL-side transitions prove unreliable.

## 9. Sven Co-op case study

### How it is built

| Layer | Contents | Source status |
|---|---|---|
| Engine | Customized GoldSrc under a Valve licence, with raised limits [R] | Closed |
| Game DLLs | Co-op rules, monsters, weapons, entities | Closed |
| AngelScript | Map scripts and server plugins | Interface documented; many community scripts are public |
| Maps | Half-Life campaign rebuilt for co-op | Distributed as compiled maps |

Raised limits listed in the [5.0 change log](https://wiki.svencoop.com/Change_log/5.0) include entities from 900 to 8192 and map coordinates from ±4,096 to ±131,072 [R].
Gunman's original maps do not need these: the sweep stayed under 700 entities.

### History

- First public version on 19 January 1999, by Daniel Fearon [R].
- Standalone release, version 5.0, on Steam on 22 January 2016 [R].
- 5.0 brought the custom engine, AngelScript and a re-ported Half-Life campaign [R].

Dates of individual features before 5.0 were not established.

### How it adapted a single-player campaign

According to the [change log](https://svencoop.com/manual/changelog.html) and wiki [R]:

- The Half-Life maps were ported again and merged by chapter, which **removes** many level changes.
- Inventory carries over through `keep_inventory` on `trigger_changelevel`.
- Exits can require a percentage of players.
- [Survival mode](https://wiki.svencoop.com/Setting_Up_Survival_Mode) adds checkpoints and turns off normal respawning.
- [Scripts](https://wiki.svencoop.com/Running_Scripts) come as map scripts and server plugins. [Hooks](https://wiki.svencoop.com/Hooks) cover game, player, monster and weapon events.

**Lesson:** even with engine control, the team treated it as map work. It did not find a general switch that makes single-player maps co-operative.

### Comparison

| Area | Architectural similarity | Code compatibility |
|---|---|---|
| Engine | Both descend from the GoldSrc design | None. Sven's engine is closed |
| Game DLL | Both descend from the Half-Life SDK | None usable. Source is closed; Gunman's entities differ |
| Entity text | Same format and many shared names | Partial. Sven-only keys do nothing in Gunman |
| Scripts | Similar needs | None. AngelScript would need a host and bindings for every Gunman class |
| Maps | Both use BSP version 30 | Not useful: Sven has no Gunman logic |
| Network | Similar model | None. Clients of one cannot join the other |

### Principles to transfer

| Principle | Recommendation |
|---|---|
| Dedicated co-op mode | **Now**: `CCoopRules` |
| Server decides progression | **Now** |
| Per-map compatibility patches | **Now**: `.ent` files, kept as differences |
| Inventory across maps | **Now** |
| Configurable respawn and checkpoints | **Now**, simple version |
| Mission definitions | **Now**, small: a data file with next map, exit rule, checkpoint and camera policy |
| Co-op AI | **Later**, except the entity 1 fixes |
| Survival mode | **Later** |
| Map-specific scripting | **Postpone**: C++ handlers are enough for a few special maps |
| Server plugins | **Postpone**: a public interface has to be maintained |
| Merged maps | **Avoid**: there are no map sources |

## 10. Obstacles and unknowns

| Obstacle | Severity | Comment |
|---|---|---|
| Level changes and persistent state | High | Core of the project; well understood |
| `rebar2*` hub | High | Non-linear, uses global states |
| Cameras and cutscenes | High | 37 cameras in 9 maps |
| `end1`, `end2` | High | Tank, boss, teleports and five scripted failures together |
| Train opening, `city1a` to `city2a` | Moderate | One moving train continues across three maps, so everyone must stay aboard |
| Tank for several players | Moderate; High with passengers | |
| Geometry that traps players | Moderate | Found only by playing |
| Quality of basic multiplayer | **Unknown** | Never tested. Highest-value unknown |
| Listen server | **Unknown** | GravGunMod says its co-op does not work correctly on non-dedicated builds [R] |
| Bandwidth in monster-heavy maps | **Unknown** | Needs measurement with real clients |
| Rights to the decompiled source | **Unknown** | Affects distribution, not private play |

## 11. Difficulty and time

### Assumptions

- **Developer time** is for one person who knows the Half-Life SDK, working conventionally. Double it for someone new to it.
- **With Claude** is my own working time if I write the code here, including builds and automated runs. It excludes waiting for people.
- **Play testing** is hours of a session with at least two people. No tool replaces it, and it sets the calendar.
- All figures are estimates [H]. The likely error is a factor of two.

| Subsystem | Difficulty | Developer | With Claude | Play testing |
|---|---|---:|---:|---:|
| Baseline: test existing multiplayer | Low to Moderate | 2 to 4 days | under 1 h | 2 to 4 h |
| Rules, spawning, death, damage | Moderate | 1 to 2 weeks | 1 to 2 h | 3 to 5 h |
| Transitions, inventory, checkpoints, reconnect | High | 3 to 5 weeks | 2 to 4 h | 8 to 15 h |
| Entity 1 and single-player fixes | Moderate | 1 to 2 weeks | 1 to 2 h | 4 to 6 h |
| Cameras, narration, scripted failures | High | 2 to 4 weeks | 2 to 3 h | 8 to 12 h |
| Tank | High | 1 to 3 weeks | 1 to 3 h | 4 to 8 h |
| Hub, train, final maps | High | 3 to 5 weeks | 2 to 4 h | 10 to 15 h |
| Entity patches for ordinary maps | Moderate | 3 to 5 weeks | 2 to 4 h | 20 to 35 h |
| Interface, messages, host options | Moderate | 1 to 2 weeks | 1 to 2 h | 2 to 4 h |
| Version handshake, vote protection | Moderate | 1 week | about 1 h | 1 to 2 h |
| Balance | Moderate | 1 to 2 weeks | 1 to 2 h | 10 to 20 h |
| **Total** | **High** | **about 5 to 9 months full-time** | **about 15 to 28 h** | **about 70 to 125 h** |

The full-time figure includes about 25% for integration and bug fixing. No subsystem is rated "potentially infeasible", because the source is available.
Seated tank passengers and full simulation of revisited maps would be Very High; neither is needed.

## 12. Minimum viable prototype

**Route: `rust1` → `rust2a` → `rust2b` → `rust3a` → `rust4a`.** These five consecutive maps have none of the special entities from section 5. They have 13 to 28 monsters in four
maps and 11 in the last, up to 20 scripted sequences each, and 18 autosave triggers to reuse as checkpoints [V].

**Included:** two to four players on a dedicated server; `CCoopRules`; safe spawning; allies; respawn; exits that wait for the team; inventory across maps; reconnect.

**Excluded:** cameras, tank, hub, menu pages, balance, late-join polish.

**Done when:**

1. Two players, one on OpenGL and one on Vulkan, finish the route twice without a crash or a console command.
2. Weapons, ammo, health and customization survive all four level changes.
3. A player who dies, or disconnects and returns, can continue.
4. Single-player still starts, saves, loads and changes level.

**Stop and reconsider if** two clients cannot complete ordinary deathmatch, or if DLL-side transitions fail repeatedly.

### Minimum files and tools

| File | Purpose |
|---|---|
| `dlls/gamerules.cpp`, `gamerules.h` | Select and declare the rules |
| new `dlls/coop_gamerules.cpp` | Rules and campaign state |
| `dlls/player.cpp`, `client.cpp` | Spawn, death, reconnect |
| `dlls/triggers.cpp`, `speakers.cpp` | Exits, triggers, narration |
| `dlls/CMakeLists.txt` | Add the new file |

Tools: the existing `scripts/build.ps1`, `stage.ps1 -RunDir` and `test.ps1`; the engine's `entpatch` command; a text editor; two computers. No disassembler is needed to begin.

**Save files:** these changes will almost certainly make existing single-player saves unloadable ([why](../porting/64BIT_PORTING.md#save-files)).

## 13. Roadmap

| Stage | Content | Exit condition |
|---|---|---|
| 0. Baseline | Two-client deathmatch; mixed renderers; dedicated and listen server | Known list of basic faults |
| 1. Prototype | Section 12 | Its four conditions |
| 2. Ordinary maps | The 21 maps with no special entities, then the 14 with only narration | Each passed by two players |
| 3. Campaign services | Checkpoint file, late join, votes, scripted failures, version handshake | A session can stop and resume on another day |
| 4. Special maps | Cinematics, train, hub, tank, then `end1` and `end2` | Campaign finished from start to end |
| 5. Quality | Balance, latency, interface, host guide | Finished by groups that did not build it |
| 6. Optional | Survival mode, passengers, scripting | Decide from player feedback |

Keep co-op behind the rules class at every stage, so single-player behaviour does not change.

## 14. Testing plan

| Can be automated | Needs people |
|---|---|
| Build, ABI, DLL loading: `scripts/test.ps1` | Fun, pacing, difficulty |
| Load every campaign map headless; fail on a crash (the section 4 sweep took about 2 minutes) | Doors and lifts that trap someone |
| Entity patch check: exits, landmarks and spawn points exist | Cameras and narration for every player |
| Fake clients: join, spawn, die, respawn, disconnect | Weapon feel with latency |
| Inventory and globals before and after a level change | Tank and boss fights |
| Single-player regression: load, save, change level | Mixed OpenGL and Vulkan display |

Fake clients do not use the real network path or client DLL. They cannot replace two real clients.

**For each map, two players check:** arrive; split up; one dies in a fight; one stays behind at each door; one disconnects and returns; both reach the exit; next map starts correctly.
Also test with 100 to 150 ms of added delay and some packet loss. See [TESTING.md](../development/TESTING.md).

## 15. References

### Projects to study

| Project | Why |
|---|---|
| [tyabus/hlsdk-xash3d](https://github.com/tyabus/hlsdk-xash3d) (GravGunMod, archived) | **Closest precedent**: co-op on Xash3D. See `dlls/coop.cpp` and `coop_util.h` for level changes, checkpoints and own save files |
| [wootguy/SevenKewp](https://github.com/wootguy/SevenKewp) | Active Sven-like server DLL in C++. See `dlls/triggers/CChangeLevel.cpp` and `dlls/hooks/PluginHooks.h` |
| [MisterCalvin/SvenCoop-GC](https://github.com/MisterCalvin/SvenCoop-GC) | Unfinished Gunman port to Sven Co-op |
| [eukara/freegunman](https://github.com/eukara/freegunman) | Clean-room Gunman logic in QuakeC |
| [FWGS/xash3d-fwgs](https://github.com/FWGS/xash3d-fwgs) | Upstream engine |

Check each licence before copying code. Studying the design is the safe default.

### Sven Co-op

[Change log 5.0](https://wiki.svencoop.com/Change_log/5.0) · [full change log](https://svencoop.com/manual/changelog.html) ·
[scripts](https://wiki.svencoop.com/Running_Scripts) · [hooks](https://wiki.svencoop.com/Hooks) · [AngelScript](https://wiki.svencoop.com/Angelscript) ·
[survival mode](https://wiki.svencoop.com/Setting_Up_Survival_Mode) · [server variables](https://wiki.svencoop.com/Console/Variables)

### In this repository

[Server code](../architecture/GAME_SERVER.md) · [client code](../architecture/GAME_CLIENT.md) · [shared code](../architecture/SHARED_CODE.md) ·
[engine integration](../architecture/ENGINE_INTEGRATION.md) · [known issues](../project/KNOWN_ISSUES.md) · [dependencies and licences](../project/DEPENDENCIES.md)

### Limits of this study

- No client was connected and no two-player session was run. Statements about play with several people come from reading code.
- The TWHL page refused automated access; only a search excerpt was seen. Sven Co-op details come from its public documentation.
- Entity counts come from parsing the text inside the installed game's 75 maps. They do not reveal geometry problems.
