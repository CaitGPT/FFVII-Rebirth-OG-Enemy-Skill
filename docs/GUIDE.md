# OG Enemy Skill: player guide

## What you need

- FINAL FANTASY VII REBIRTH on Windows, version 1.005 (Steam or Epic Games).
- [RE-UE4SS FF7R](https://www.nexusmods.com/finalfantasy7rebirth/mods/267) (UE4SS 3.0.1) in `End\Binaries\Win64\ue4ss\`,
  with our [UE4SS fix](https://www.nexusmods.com/finalfantasy7rebirth/mods/2521) for 1.005.
- [reLink](https://www.nexusmods.com/finalfantasy7rebirth/mods/2635) if you want the settings in the game's menu. The mod
  works without it.

## Install

1. Close the game.
2. Extract the zip into your game folder, the one that contains `End`. It adds:
   - `End\Binaries\Win64\ue4ss\Mods\OGEnemySkill`: the mod.
   - `End\Content\Paks\~mods\OGEnemySkill_P`, three files: the new skills.
   - `End\Mods\OGEnemySkill`: its settings.

`mods.txt` needs no line.

## Learning a skill

1. Equip an Enemy Skill Materia.
2. Let the enemy hit that character with the skill. The game shows "Learned", over the character you are controlling.
3. The skill is in the Abilities list of everyone with the Materia at once, in the same fight.

The eight new skills carry the names Rebirth gives those attacks, and some differ from 1997:

| Skill | 1997 name | Learned from |
| --- | --- | --- |
| Goblin Beatdown | Goblin Punch | Kid G |
| Toadfrog Tune | Frog Song | Pastel Amphidex |
| Incinerate | Flame Thrower | Dragon |
| Saturation Attack | Matra Magic | Modded Sweeper, Deathwheel |
| Trine | Trine | Materia Guardian |
| Beta | Beta | Midgardsormr |
| Roulette | Roulette | Two Face |
| Doom | Death Sentence | Gi Nattak |

The [README](../README.md#the-new-skills) says what each one does.

Things to know:

- Guarding is fine. Being knocked out is fine too, unless you change the setting.
- **Two Face:** its spin hits nobody. What the face does to you next teaches Roulette.
- **Bomb:** it blows up when it has grown to its largest and is nearly beaten. Don't finish it too fast.
- **Gi Nattak, Midgardsormr and the Materia Guardian** use Doom, Beta and Trine late in their fights. A strong party can win before
  they do.
- **Midgardsormr's first Beta**, the one that starts his last phase, reaches nobody and teaches nothing. A later one does.
- Fights you have finished can be played again through Chapter Select.

## Using them

- **Goblin Beatdown** is strongest late: at full HP, against an enemy at 60% or less.
- **Doom** spends all the ATB you have. One bar is enough for an enemy that can die. Save up three for a boss: 99,999 damage instead of
  9,999 or less. A third bar comes from a Synergy Ability such as United Refocus (Cloud with Barret or Aerith, Barret with Tifa). Barrier
  still halves the damage, and a boss that has to survive until its next phase does. A stronger Doom replaces a weaker one on a boss and
  starts the count again.
- Doom works on enemies the game makes immune to it. The countdown stands still while the enemy has Stop.
- **Roulette** picks its face by chance, half and half.

## Settings

With reLink: Options, Mods, OG Enemy Skill. Without it, edit `End\Mods\OGEnemySkill\OGEnemySkill.ini`; every line is explained there
and in the [README](../README.md#settings). Changes take effect within two seconds.

## Uninstall

Delete the two `OGEnemySkill` folders and the three `OGEnemySkill_P` files in `~mods`. Skills of the game's own that you learned stay
learned.

## Troubleshooting

The mod writes `OGEnemySkill.log` in `End\Binaries\Win64\ue4ss\Mods\OGEnemySkill\`.

- No log: UE4SS is not running. Look for `UE4SS.log` in the `ue4ss` folder, and check the UE4SS fix.
- `NEW SKILLS OFF`: `rows.bin` is missing beside the log. Extract the zip again.
- `animation NOT FOUND`: the three `OGEnemySkill_P` files are missing from `~mods`.
- `NOT ADDED`: a table or motion set isn't as the mod expects, and the line says why. Please open an issue with the log.
- `functions: ... - ...`: the mod did not find a part of the game it needs and stays off. This is to be expected on a game version it
  doesn't know. Please open an issue with the log.

## Zack and Sephiroth

The mod doesn't put them in your party; other mods do. If one of them is there, he learns by being hit and uses the eight new skills like
everyone else. The game's own seven Enemy Skills (Sonic Boom and the rest) are another matter: the game has no animations of them for these two, so
they need a mod that adds some, such as [Zack and Sephiroth Combat Fix](https://www.nexusmods.com/finalfantasy7rebirth/mods/658).

## Other mods

It replaces none of the game's files, so it works beside mods that change abilities or battle animations. We tested it with Cloud Unleashed,
Ultimate Soldier and our own mods. Version 1.0.0 did replace some, and the game crashed in Combat Settings beside the first two: update to 1.0.1.
