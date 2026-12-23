# How OG Enemy Skill works

A reference for modders. Facts below come from static analysis of the game executable (version 1.005, Epic and
Steam), the game's tables, 500 save files and the running game. [GAME-TEST.md](GAME-TEST.md) has what was tested.

## Parts

| File | Does |
| --- | --- |
| `native/src/dllmain.cpp` | The UE4SS C++ mod: the log, the settings, the test-only switch |
| `native/src/sites.hpp`, `scan.hpp` | Finds the three game functions by byte pattern in the running game |
| `native/src/game_thread.hpp` | Tells the game thread from the others (from Mastering Materia) |
| `native/src/learn.hpp` | Watches hits, checks the holder, calls the game's learn routine |
| `native/src/save.hpp` | Reads who has the Materia equipped and the learned list from the save block (read only) |
| `native/src/skills.hpp` | Generated from `data/skills.json` by `tools/gen_skills.py` |
| `tools/check_patterns.py` | Counts each pattern's matches in a game executable |
| `data/og-enemy-skill.json` | The new skills' table rows, as a DataBuilder spec |
| `tools/Build-OGEnemySkillPak.ps1` | Builds those rows into the pak `OGEnemySkill_P`, and installs or removes it |
| `tools/DataBuilder/` | Our table reader and writer (copied from FFVII-Modding, `SOURCE.txt` says which commit) |

## Where the game keeps learned skills

One list for every copy of the Materia: 100 int32 at offset 0x4471C of the resident save block (file offset 0x4472C),
each the UniqueId of a learned skill's BattleAbility row, in the order learned; 0 marks a free place. Nothing about
skills is kept per copy: in 500 save files, the Materia records of Enemy Skill held no data beyond the usual item,
AP, level and owner, whatever the list held.

## How the game learns a skill

The reward routine gives each item of a reward row. When an item is a row of the LearningSkill table, it calls a small
function (we call it LearnEnemySkill) instead of adding an item. That function:

1. looks the skill up in BattleAbility and returns false when the row is missing or the skill is already in the list;
2. writes the skill's UniqueId into the first free place and fires the game's notification;
3. marks the skill as new for the menus and rebuilds the list the Materia's command menu shows.

This is the only way to learn a skill left in the executable. Remake's learn-by-hit code is not in Rebirth's executable: no
function refers to its data, and the 60% chance rows in the tables are unused.

The mod calls LearnEnemySkill with the skill's row name, so a learned skill goes through the same steps as a
Biological Intel reward.

## Seeing the hit

Every hit of a fight calls the battle scene's `OnTakeDamage` event through `ProcessEvent`. Its parameters name the
attacker, the character hit and the ability (`AbilityId`, a BattleAbility row name such as `EN2216_00_MindBlast`).
Enemy abilities that target the enemy itself arrive the same way, with 0 damage. The mod compares the ability's name
with a table of the enemies' abilities, one integer compare per `ProcessEvent` call when it is not a hit.

Many hits arrive with no ability name (`AbilityId` None), only the damage row in `DamageSourceID`: missiles, blasts, areas. Seen
in the game on 2026-12-22: the Bomb's Self-Destruct (`EN2015_00_AtkBomb01`), the Pastel Amphidex's song, the Deathwheel's missiles,
Beta (`EB2010_00_Beta_FaceGuard`) and Doom. So the table also lists each attack's damage rows (`damage` in `data/skills.json`).
With `dev.txt` present the log shows each new pair of names that arrives.

For a matching hit, on the game thread:

- the game's own check (the menus' "not learned yet" function) says whether the skill is new;
- the character is found with `EndBattleAPI.GetCharaFromActorName` and matched against `GetPlayerCharacter` for each
  party member, so no character names are assumed;
- the Materia records say whether that character has an Enemy Skill copy equipped;
- LearnEnemySkill learns it. In a fight the game then shows its own "Learned" message, over the character being controlled. (The
  mod used to send one as well, with `EndMenuAPI.ShowDamagePopupMessage`, over the character hit: two messages whenever that was
  somebody else. Seen 2026-12-22, removed.)

## Finding the functions

No addresses are stored. Each function is found by a byte pattern that must match exactly once in the executable's
code; unknown displacements are wildcards. If any pattern fails, the mod stays off and says why in its log.
`tools/check_patterns.py` checks them offline.

| Function | Pattern start |
| --- | --- |
| SaveData (from Mastering Materia) | `33 C9 48 39 0D ?? ?? ?? ?? 74 13 83 3D` |
| LearnEnemySkill | `48 89 4C 24 08 B8 28 00 00 00 E8` |
| SkillUnlearned | `B8 48 00 00 00 E8 ?? ?? ?? ?? 48 2B E0 48 8B 12` |

## New skills

A skill the game doesn't have needs rows in six tables (Doom in a seventh, for its status), plus the enemy's own animation, effects and sounds. The tables are
below; the animation side is in [ANIMATION-RESEARCH.md](ANIMATION-RESEARCH.md). `tools/Build-OGEnemySkillPak.ps1`
(DataBuilder, then `tools/anim/pack.py`) builds both into one pak:

| Table | Why |
| --- | --- |
| `LearningSkill` | The Enemy Skill Materia's list. The game builds the Materia's commands from these rows (7 in the game), and the learn routine takes a row name from here. Probability and flag are copied from Mind Blast's. |
| `BattleAbility` | The command itself: name, help, ATB cost, animation, effect resources and its damage source. Its `UniqueId` is what the learned list in the save stores. |
| `BattleDamageSource` | What a hit does: power, physical or magic, stagger, reach, hit effect. |
| `BattleAbilityResource` | The effect pack and sound bank the ability needs. |
| `BattleStatusChange` | Doom only: our four versions of the status. |
| `EnemyBookBattleAbility`, `EnemyBookBattleDamageSource` | Slim copies the game keeps of every Enemy Skill row (name, damage source, the damage's property), so ours are copied too. |

New rows in all but `BattleAbilityResource` loaded and worked in the game on 2026-12-21. The pak replaces the seven tables
and the party's seven battle motion sets whole, so another mod that replaces one of them conflicts with this one; none
of our own mods does.

The native part needs no pak. With the pak missing, the new skills' row names don't exist in the game, and the mod
logs "the game has no M_CMD_003_atk008_01" and skips the skill.

**Goblin Beatdown** (`M_CMD_003_atk008_01`), learned from Kid G's attack of the same name (`EN0201_00_GoblinPunch`):

- Its name is the game's own text: `$bt_Goblin_GoblinPunch` ("Goblin Beatdown", the name Kid G's attack already has).
- Its help line hints at the rule below: "Strike an enemy. Deal additional damage when you have them on the ropes." The mod
  answers for its key (`$OGEnemySkill_GoblinBeatdown_help`) in the text table's own lookup, which every reader ends in. The
  two routines above it are not enough: the menus' text widgets skip both, and showed nothing. No text table is replaced:
  they are replaced whole, so two mods that add text would conflict.
  English and Japanese have our line; other languages show the game's own "Finish off an enemy." in their language.
- The hit is Tifa's True Strike (one physical blow, 1 ATB, 350 cm range) without her combo bonus, with Kid G's power, 300.
- **The upper hand:** while the character who punches is at least 40 percentage points of HP ahead of the target (100% against
  60% or less, 70% against 30% or less), it does eight times the damage (power 2,400). The game's limit of 9,999 a hit still holds, or 99,999 for a character who can break it.
  `native/src/beatdown.hpp` explains how: the game works out every hit in one function, and the mod raises the row's
  `Power` there, for our rows only, for the length of one call.
  - `HitBonusType` and `HitBonusParameter` look like damage bonuses but are what a hit gives back: type 4 is ATB.
  - Checked outside the game by `native/test/rule_test.cpp`: ahead, level and behind, four threads at once, and the
    offsets read from the Epic and Steam 1.005 executables.
- Kid G's own punch, retargeted onto each party member, with his hit effect and swish sounds. `docs/ANIMATION-RESEARCH.md`
  explains how, and what the first game test of it found.
- `UniqueId` 1906008 and `SortId` 10099 are unused in every exported table (the game's BattleAbility UniqueIds stay
  below 2,000,000; its Enemy Skills sort 10090 to 10098).

**Doom** (`M_CMD_003_atk012_ATB_1` to `_3`), 1997's Death Sentence, learned from Gi Nattak.

- The game has a whole Doom status, `BSC_DeathSentence`: icon, countdown, and an ending in the damage row `SYS_Declaration_Of_Death`
  (`DamageType` 11, instant death). No damage row gives it. Gi Nattak's clip sends his script a message, `AssignDoom`; that the script then
  uses the call for scripts, `EndBattleAPI.AddStatusChangeID`, is our inference.
- 449 of the 498 enemies in the resident table resist it completely (`StatusChangeResist_Array[10]` = 5), so a row that names the status would do
  nothing. The mod makes the same call with `ignoreResist` set when our hit lands (`native/src/doom.hpp`).
- **It spends all ATB** by the game's own rule for Barret's Maximum Fury. In every list of commands the game looks for `_ATB` in an ability's
  name and changes the number at the end of it to the caster's full bars. So `M_CMD_003_atk012_ATB_1`, `_2` and `_3` are three abilities that cost 1, 2 and 3 bars, and
  only the first is in the Materia's list. Each has its own damage row, which tells the native mod how many bars were spent.
- Our status rows are clones that count 30 seconds instead of 60. `BSC_OGES_Doom` ends in 100% of the enemy's HP, whatever was spent.
  The three `BSC_OGES_DoomBoss` rows end in fixed damage, for the 405 enemies with any `RateDamageResist` (bosses have level 4). An instant
  death goes by that too: a Dragon (level 3) took 10% of its HP, "Resisted", and the count began again (seen 2026-12-22).
  `tools/gen_bosses.py` lists them, regions included.
- The three heavy hits: 1 bar, `PowerType` 1 (fixed) at 9,999, which an enemy's `FixDamageResist` lowers (Midgardsormr's is 2, and he takes
  5,000). 2 and 3 bars, `PowerType` 17 at 9,999 and 99,999: the game's list of types calls it `ConstantIgnoreResist_BurstFont`, and no row of the game uses it.
- Gear doesn't count, because the final hit has no attacker. The game limits a hit to 9,999 when a party member deals or takes it, and to 99,999
  otherwise or with Genji Gloves (read from the last step of the damage formula).
- A status row holds its values twice, first for a party member, then for an enemy: `EffectParameter_Array` in two groups of four,
  `EffectParameterName_Array` one name each. The game's Doom row fills in only the party's half, because only enemies cast it. An
  enemy given that row shows a count of 0 and nothing ever happens. Ours fill in both halves (the count is 1,000 a second, in 5 digits).
- When the count ends, the game starts it again and creates the ending hit without an attacker. So the ending can't use the caster's
  strength (power 3,000 did nothing); `PowerType` 1, the fixed amount of the game's items, works without one. A boss lives
  through it, so the mod then takes the status away: one hit for one cast.
- `GetBattleCharaSpec_DataTableID` answers None unless a fight gave the enemy another row than its own, so the boss check falls back
  to `GetCharaSpecName`, less its `CharaSpec_`.
- The count stands still while the enemy has Stop.
- The hit itself does light magic damage, so that the hit event surely comes.
- Learning: his attack reaches everyone as a hit of 0 damage with the damage row `EB2140_00_Doom`, like any other. (The battle
  scene's `OnAddStatusChangeID` event, which the mod also watched at first, never came, not even when Doom landed.)

**Roulette** (`M_CMD_003_atk013_01`), learned from Two Face.

- `AnimationSelectType` 2 makes the game pick one of the ability's listed clips with its own random generator, evenly (read from its code; no
  party ability in the game uses it). Our two clips spin alike and end differently, and each names its own damage row.
- Smile, `atk013_01_02`: Soothing Breeze's healing row, once, over 30 m, with Bravery and Faith. Scowl, `atk013_01`: Mind Blast's
  row at power 750 over 4.5 m around the target, with Two Face's explosion, Deprotect and Deshell.
- Two Face's own Roulette hits nobody; it only turns him. So what the face that shows does next (`EN2226_00_*_ToPlayer`, and his last act)
  teaches it.

**Help lines.** `beatdown.hpp` holds all three. In languages without ours, Doom shows the game's word for the status, Roulette its "Take a Gamble".

## Still open

- Whether Soothing Breeze and Gorgon Shield arrive as hits on the enemy, as other self-buffs do.
- A second copy of the learned list sits at file offset 0x7B585C in some saves; its purpose is unknown.
