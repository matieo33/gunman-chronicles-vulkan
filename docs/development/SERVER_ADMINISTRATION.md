# Running a co-op server

How to host, set up, administer and protect a co-op server. How co-op works inside: [game server](../architecture/GAME_SERVER.md#co-op).

## Starting

- **From the game**: Multiplayer > Co-op campaign. The checkboxes are the most important settings below. Whoever hosts is the owner.
- **Dedicated**: `play_server.bat [map]` in the run folder, or `play_server.bat continue`. It reads `rewolf\coop.cfg`. `stage.ps1` writes that file
  once and never overwrites it, so an older one lacks newer settings: add them by hand, or delete the file and stage again.

## Settings

In `coop.cfg` or the server console. `admin set <setting> <value>` changes one until the server restarts; `admin settings` shows them all.

| Setting | Default | In the menu | Level to change | Effect |
|---|---|---|---|---|
| `coop_protect_friends` | 1 | Protect friendly NPCs | admin | Players cannot hurt friendly characters. One that fights a player is not protected |
| `coop_start_weapons` | 1 | New players get weapons | admin | A new player gets the kinds of weapons the team has; the first one what the campaign has given up to that map (nothing in `city1a`). 0: nothing |
| `coop_banned_weapons` | empty | | admin | Weapons nobody can have, for example `"weapon_dml weapon_minigun"`. `admin set coop_banned_weapons none` clears it |
| `coop_drop_weapon` | 0 | Lose a weapon on death | admin | A player who dies loses a weapon |
| `coop_respawn` | 1 | Respawn in the level | admin | 0: the dead watch a teammate and return in the next level |
| `coop_respawn_delay` | 0 | Seconds before respawning | admin | Seconds before a dead player can respawn |
| `coop_respawn_limit` | 0 | Respawns per level | admin | Per player and level; 0 is no limit |
| `coop_monster_health` | 0.5 | Tougher monsters per player | admin | How much more damage monsters withstand for every player after the first |
| `coop_unlag` | 1 | | admin | Shots hit monsters where the shooter saw them |
| `coop_empty_pause` | 1 | | admin | The campaign waits while nobody is there |
| `coop_cheats` | 0 | Everyone may cheat | owner | `give`, `god`, `noclip`, `impulse 101` and so on for every player |
| `sv_flood_protect` | 1 | Flood protection | owner | See [limits](#limits) |
| `sv_player_admins` | 1 | Allow player admins | console | 0: only the host and the server console have rights |

`sv_password "something"` lets in only those who know it. `sv_enttools_enable 1` adds the engine's `ent_*` commands for gamemasters; leave it 0.

## Levels

| Level | Can also |
|---|---|
| player | `help`, `players`, `settings` |
| moderator | `kick`, `mute`, `unmute`, `pause` |
| admin | `ban`, `unban`, `banid`, `bans`, `unbanid`, `map`, `restart`, `set` |
| gamemaster | `give`, `strip`, `heal`, `god`, `noclip`, `notarget`, `goto`, `bring`, `teleport`, `where`, `spawn`, `remove` |
| owner | `grant`, `revoke`, `admins`, `forget` |

Each level includes the ones above it. Nobody can act on a player of their own level or higher. The server console and `rcon` stand above all.

## Commands

`admin <command>` in the console, of the server or of a player, or `/<command>` in the chat. **`admin help`** lists what you may use with
usage and level, `admin help all` lists everything, `admin help <command>` explains one. A player is given by name or by number (`#2`).

| Example | |
|---|---|
| `admin grant Anna moderator` | Anna is a moderator from now on, also after a restart |
| `admin revoke Anna` | Takes it away. `admin admins` and `admin forget <number>` do it for someone who is not there |
| `admin kick Anna "reason"` | |
| `admin ban Anna 60` | Bans the address for 60 minutes; 0 is for ever. Refused if another player shares the address |
| `admin banid Anna 60` | Bans the computer instead, see [bans](#bans) |
| `admin set coop_banned_weapons "weapon_dml"` | |
| `admin give shotgun Anna` | `weapon_` can be left out |
| `admin map rust1` | Starts a new campaign at that map |

`pause` is the ordinary command, without `admin`.

**How a level is kept.** `admin grant` makes the player's game create a key pair. The secret half never leaves that computer: it is in
`rewolf\admin_keys.txt`, encrypted for the Windows account, so a copy of the folder on another computer or account has no rights. The server stores
only the public half, in `rewolf\admins.txt`. When the player connects, the server sends a random text and the game signs it. A name or a
`coop_id` proves nothing. A level has to be granted again when the address or port of the server changes, or after a new Windows installation.

### Bans

Start with `kick`. The two bans last 60 minutes unless you give a time; 0 is for ever.

| | `ban` | `banid` |
|---|---|---|
| Goes by | Network address | Hardware ID that the engine makes from disk, BIOS and network card |
| Also hits | Everyone behind the same router | Everyone on the same computer, and a later owner |
| Is escaped with | A new address | A modified game, which can send any ID |
| Kept in | `listip.cfg`, only bans for ever | `id_bans.txt`, all |
| Ended with | `admin unban <address>` | `admin bans`, then `admin unbanid <number>` |

The server never sees serial numbers, only a hash that depends on its own address. So the same player has another ID on another server, and the ID
bans stop working when the address of your server changes. Mutes go by this ID too. Against strangers, `sv_password` does more than any ban.

## Security

The server decides everything: weapons, ammo, health, positions of others, entities, progress. What it refuses to an ordinary player:

- `give`, `impulse 101`, `god`, `noclip`, `notarget`, `fov`, `ent_*`, `pause` and all admin commands above the level.
- Weapon customization that the player does not own or that is out of range.
- `sv_cheats`, rcon and server settings, which a client cannot reach. Developer mode (`-dev`) no longer switches `sv_cheats` on in multiplayer.

`logs\server.log` has every admin command, refusal, wrong key, wrong rcon password and flood. Search for `Admin:`, `Flood:` and `rcon`.

### Limits

| What | Limit per player |
|---|---|
| Console commands | 40 a second, 200 at once |
| Joining steps (`new`, `sendres`, `spawn`) | 2 a second, 20 at once |
| File requests | 20 a second, plus one pass over all files |
| Network packets | 1500 a second, 3000 at once |
| Chat | 5 lines at once, then one every 0.75 seconds |

What exceeds a limit is ignored; after 1000 ignored commands the player is kicked. `admin spawn` stops while 300 entities are still free. The engine
adds its own: a challenge before every connection, limits for queries, connections and rcon per address, `sv_connect_max_per_ip`, and checks of
packet and resource sizes.

### Recommendations

- Set `sv_password`. Leave `rcon_password` empty if you do not need rcon: it travels unencrypted. Admin levels are the better way.
- Grant the lowest level that does the job.
- Everyone needs the same game files, so set `sv_allowdownload 0`. Otherwise large files can be requested over and over within the limit.
- Open only UDP port 27015 on the router and run the server under an ordinary Windows account.

### Denial of service

The server can throw away malformed packets, floods from a connected player and floods of connection attempts cheaply. It **cannot** help when the
line itself is full: the packets have used up the bandwidth before the game sees them. That is the job of the network or the host:

- Among friends: a private network (VPN), or a firewall rule that lets in only their addresses. Then nobody else reaches the port.
- Public: a hosting provider with filtering for UDP game traffic. A limit of packets per address in its firewall helps against single senders.
- Do not publish the address of a home connection.

### Known limits

- Game traffic is not encrypted. Reading it gives nobody a level, but someone who can also change it on the way could tamper with the session of an
  admin, or put their own key in place while a level is granted. Only a VPN prevents that. `admin grant` again makes a new key.
- People who share a Windows account and a game folder share the level.
- Bans stop casual troublemakers, not somebody who changes the game: see [bans](#bans).
