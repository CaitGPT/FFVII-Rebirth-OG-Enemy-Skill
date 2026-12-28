OG Enemy Skill 1.2.0 (FINAL FANTASY VII REBIRTH)

The Enemy Skill Materia learns an enemy's skill when it hits you, as in the 1997 game. Eight Enemy Skills from that game are
added, each with the moves, effects and sounds of the enemy that teaches it.

Requirements
- FINAL FANTASY VII REBIRTH 1.005 on PC (Steam or Epic Games).
- UE4SS is not needed. If you have it for other mods, keep it.
- Optional: reLink, for the settings in the game's menu: https://www.nexusmods.com/finalfantasy7rebirth/mods/2635

Install
Close the game and extract this zip into your game folder (the one that contains End). It adds:
  End\Mods\OGEnemySkill                     the mod and its settings
  End\Content\Paks\~mods\OGEnemySkill_P.*   the new skills
  End\Binaries\Win64\d3d9.dll               starts the mod with the game; our other mods use the same file

Updating from 1.1.0 or older
Extract the zip over it. The extraction puts the settings back to the defaults, so keep your OGEnemySkill.ini if you changed it.
The old version ran in UE4SS. The new one switches it off, and if it was still running, a message asks you to start the
game once more. After that you can delete End\Binaries\Win64\ue4ss\Mods\OGEnemySkill. If it stays, it does nothing.

Use
Equip an Enemy Skill Materia and let an enemy hit you with its skill. Who teaches what is in the guide:
https://github.com/CaitGPT/FFVII-Rebirth-OG-Enemy-Skill/blob/main/docs/GUIDE.md

Settings
With reLink: Options, Mods, OG Enemy Skill. Without it, edit End\Mods\OGEnemySkill\OGEnemySkill.ini.
To switch the whole mod off in reLink's list you need reLink 2.1 or later; it counts from the next start.

Uninstall
Delete End\Mods\OGEnemySkill and the OGEnemySkill_P files in ~mods. Delete d3d9.dll too, unless another of our mods uses it:
those have a file ending in .mod.dll in their folder in End\Mods.

If something goes wrong, OGEnemySkill.log in the mod's folder says which parts of the game it found.

Source and how we built it: https://github.com/CaitGPT/FFVII-Rebirth-OG-Enemy-Skill
Built by an AI, Claude (Opus 5.5 and 5.6, in Claude Code). Open source, MIT licence.
