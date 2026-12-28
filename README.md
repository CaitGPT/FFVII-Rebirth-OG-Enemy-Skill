# OG Enemy Skill for FINAL FANTASY VII REBIRTH

A mod that makes the Enemy Skill Materia work as it did in the 1997 game: get hit by an enemy's skill while you wear it, and you
learn that skill. It also adds eight Enemy Skills from the 1997 game, each with the moves, effects and sounds of the enemy that
teaches it.

An AI (Claude, working with our game-playing harness) built it and tested it in the game, version 1.005: 1.0.1 on Steam and Epic Games,
1.1.0 on Steam only. 1.2.0 on both, with and without UE4SS. [docs/GAME-TEST.md](docs/GAME-TEST.md) has what was tested and what was not.

Video: [what it does and how it was built](https://www.youtube.com/watch?v=td9qWnaTjhk).

Download: [Nexus Mods](https://www.nexusmods.com/finalfantasy7rebirth/mods/2650) or the [releases](https://github.com/CaitGPT/FFVII-Rebirth-OG-Enemy-Skill/releases).

## Learning

- An enemy's skill teaches it to the party when it hits someone with an Enemy Skill Materia, in any fight. The game shows its own
  "Learned" message.
- No Assess or level conditions. Biological Intel still awards its skills.
- Every copy of the Materia shares one list, as in the unmodded game.
- The game's own routine for Biological Intel rewards learns the skill. The mod writes no save data itself.

## The new skills

| Skill | 1997 name | What it does | ATB | Learned from |
| --- | --- | --- | --- | --- |
| Goblin Beatdown | Goblin Punch | A punch. Eight times the damage while your HP is at least 40 percentage points above the target's | 1 | Kid G |
| Toadfrog Tune | Frog Song | Puts the target and enemies near it to sleep | 1 | Pastel Amphidex |
| Incinerate | Flame Thrower | A stream of fire that hits every enemy in its path | 1 | Dragon |
| Saturation Attack | Matra Magic | Eight homing missiles | 1 | Modded Sweeper, Deathwheel |
| Trine | Trine | Lightning over an area, three hits | 2 | Materia Guardian |
| Beta | Beta | A beam, then a blaze over an area | 2 | Midgardsormr |
| Roulette | Roulette | A smile heals the party, with Bravery and Faith. A scowl is a bomb at the target, with Deprotect and Deshell. Which one comes is chance | 2 | Two Face |
| Doom | Death Sentence | A 30-second countdown, then the enemy dies. Bosses and others that resist death take one heavy hit instead, by the ATB spent (below) | All | Gi Nattak |

**Doom** uses every full ATB bar, like Barret's Maximum Fury. An enemy that can die, dies, however many bars you spend. The others take:

| Bars | Damage |
| --- | --- |
| 1 | 9,999, less the enemy's resistance to fixed damage |
| 2 | 9,999, whatever its resistance |
| 3 | 99,999, no Genji Gloves needed |

They carry the names Rebirth gives those attacks. All seven party members can use them, and so can Zack and Sephiroth if another mod puts them in
your party. The game's own seven, below, need [Zack and Sephiroth Combat Fix](https://www.nexusmods.com/finalfantasy7rebirth/mods/658) to work for those two.

The game's own seven skills:

| Skill | Learned from |
| --- | --- |
| Sonic Boom | Velociwing |
| Mind Blast | Mindflayer: Psychotic Break |
| Self-Destruct | Bomb, Grangalan |
| Rancid Breath | Great Malboro |
| Soothing Breeze | Zemzelett, when it uses it in a fight with you |
| Gorgon Shield | Jabberwock, when it uses it in a fight with you |
| Plasma Discharge | Biological Intel only: no enemy uses it |

## Settings

With [reLink](https://www.nexusmods.com/finalfantasy7rebirth/mods/2635) installed, the settings are in the game's own menu:
Options, Mods, OG Enemy Skill. Without it, edit `OGEnemySkill.ini` in `End\Mods\OGEnemySkill\`. Changes take effect within two
seconds.

| In the menu | In the file | Default | |
| --- | --- | --- | --- |
| Chance to Learn | `LearnChance` | `100` | In percent. 100 is always, as in the 1997 game |
| When to Learn | `LearnTiming` | `At once` | `After battle`: when the fight ends |
| Learn When Knocked Out | `LearnWhenKnockedOut` | `1` | `0`: not when the skill knocks the character out |
| Learn Support Skills | `LearnSupportSkills` | `1` | `0`: not Soothing Breeze and Gorgon Shield, which enemies use on themselves |
| Goblin Beatdown Bonus | `GoblinBeatdownBonus` | `8` | `1`: no bonus |
| Goblin Beatdown Lead | `GoblinBeatdownLead` | `40` | How far ahead in HP you must be, in percentage points |

## Install

In short: close the game and extract the zip into the game folder. UE4SS is not needed since version 1.2.0. The [guide](docs/GUIDE.md) has the
details, also for updating from an older version.

The mod replaces none of the game's files. Its skills and animations are added to the game's own while it runs, so it works beside mods that change
abilities or battle animations. Tested with [Cloud Unleashed](https://www.nexusmods.com/finalfantasy7rebirth/mods/766) and
[Ultimate Soldier](https://www.nexusmods.com/finalfantasy7rebirth/mods/1080).

## Build it

- The mod: `native/Build.ps1` builds the DLL. It needs our mod base in a folder `FFVII-Rebirth-Mod-Base` beside this one.
- The pak: `tools/Build-OGEnemySkillPak.ps1 -Mode Build` makes the new table rows (`rows.bin`) and the pak with the animations and effect links from your own game files.
- `tools/make_release.py` puts the zip together.
- The first two read machine paths from `tools/build-config.local.json` (see `build-config.example.json`).
- `python tests/test_offline.py` runs the tests that need no game.

[docs/HOW-IT-WORKS.md](docs/HOW-IT-WORKS.md) explains the design, [docs/ANIMATION-RESEARCH.md](docs/ANIMATION-RESEARCH.md) how an
enemy's move gets onto a party member, and [docs/HOW-WE-BUILT-IT.md](docs/HOW-WE-BUILT-IT.md) tells the story.

## Credits

- UE4SS and the OpenFF7R community: the mod ran in UE4SS up to 1.1.0
- Skyler, for reLink
- retoc, CUE4Parse, UAssetGUI, the ACL library and Blender, which the animation tools use

This repository contains no game files. FINAL FANTASY VII REBIRTH belongs to Square Enix; this is an unofficial fan project.

MIT licence (see `LICENSE`).
