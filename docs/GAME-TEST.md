# Tests in the game

The mod was tested in the running game, version 1.005, through our harness, which plays with real button presses. A test passed only
when the screen showed the result; the mod's log and the game's own numbers were compared with it. Ordinary enemies came from Custom
Training in our Simulator Upgrade mod, bosses through our Chapter Select Plus. Constant Max HP was on and Constant Max Damage off.

Version 1.2.0, the one without UE4SS, is at the end. The other results are from 1.0.0 to 1.1.0, which ran in UE4SS.

## Results (2026-12-21 and 22)

| What | Steam | Epic |
| --- | --- | --- |
| All eight new skills, used by all seven party members | Pass | All eight, by Cloud |
| Learned from the enemy: Goblin Beatdown (Kid G), Roulette (Two Face), Toadfrog Tune (Pastel Amphidex), Saturation Attack (Modded Sweeper), Incinerate (Dragon), Doom (Gi Nattak), Beta (Midgardsormr), Trine (Materia Guardian), Self-Destruct (Bomb), Rancid Breath (Great Malboro) | Pass | Incinerate |
| A skill used in the fight that taught it | Trine | not tried |
| One "Learned" message, also when someone you don't control is hit | Pass | Pass |
| Names, costs and help lines in the battle menu; choosing a skill with the keyboard and the pad | Pass | Pass (keyboard) |
| Settings page with reLink 2.0.3: a change with the keyboard and one with the pad, both in effect within two seconds | Pass | reLink not installed |
| The enemies' own sounds in every new skill (below) | Pass | Pass (Beta, Trine, Doom) |
| Beside Junon Colosseum, Simulator Upgrade, No Popups and Battle Meters | not tried | Pass |
| Beside Remake Weapons 1.3 and Remake Armor 1.2, on UE4SS 3.0.1 and 4.0.0: their gear stays in the equipment lists and in Set Materia | Pass | not tried |

**Doom by ATB**, on Steam, against bosses that resist death:

| Bars spent | Enemy | What came at zero |
| --- | --- | --- |
| 1 | Midgardsormr | 5,000: 9,999, halved by its resistance to fixed damage |
| 2 | Midgardsormr | 9,999, three times |
| 2, while a 1-bar Doom was counting | Midgardsormr | The count started again; 9,999 |
| 3, after United Refocus, no Genji Gloves | Midgardsormr | 99,999 on the screen. Its HP stayed at 41,461, where the fight was holding it; other hits did not move it either |
| 3, after United Refocus, no Genji Gloves | Moss-Grown Adamantoise | 50,000: it had cast Barrier, which halves damage as always |

Each cast took every full bar and left the rest. The menu shows one Doom.
An Ancient Dragon, which can die, died at zero from 12,042 HP: 22,094, all the HP it has at full.

On Epic, against a Stone Golem: 1 and 2 bars each used their own version, and the count ended once.

**Beta on a group**, on Steam: one cast hit four Nibel Wolves, up to 18,552 each. They are weak to fire.

**Sounds**, on Steam, with music and voices off. Each original sound was compared with the recording, wave against wave: 1.00 is the same
sound, and sounds that are not there score 0.10 to 0.20. Doom's hit 0.98, Beta's beam 0.89 and explosion 0.87, Trine's bolts 0.89,
Roulette's bomb 0.91 and mist 0.50, the frog's burst 0.97, Incinerate's fire 0.98, Saturation Attack's shot 0.50. On Epic: Beta's beam 0.90
and explosion 0.85, Trine's bolts 0.74, Doom's hit 0.84. Goblin Beatdown's hit was only measured with music and gunfire over it: 0.35 at the
moment of the hit, as much as the swing before it.

**Cost.** Sixty-second windows in the field and in a fight, with and without the mod: 30 fps and no stall in each. The first Trine ever
used held the game for 2.9 s; the next start of the game did not.

## 1.0.1 beside other mods (2026-12-23)

| What | Result |
| --- | --- |
| 1.0.0 alone: Combat Settings, Set Shortcuts, the whole abilities list, on four characters | No crash |
| 1.0.0 beside Cloud Unleashed 1.0.0: the same | "Fatal error!", as reported |
| 1.0.1 beside Cloud Unleashed 1.0.0: the same, Goblin Beatdown put on a shortcut | Pass |
| 1.0.1 beside Ultimate Soldier 2.5.2: the same for Cloud and Tifa, and again after loading another save | Pass |
| 1.0.1 beside Ultimate Soldier, against Titan: all eight new skills by Cloud, three each by Tifa and Aerith | Pass |
| 1.0.1 alone, against Titan: Goblin Beatdown, Roulette, Toadfrog Tune and Incinerate by Barret | Pass |
| 1.0.1 on Epic, beside Junon Colosseum, Simulator Upgrade, No Popups and Battle Meters: Goblin Beatdown put on a shortcut | Pass |

| The mod removed, a save with Goblin Beatdown learned: the same menu | Pass, on Epic |

Five starts on Steam and four on Epic were clean. One more, the first on Epic, ended by itself during start-up; we don't know why, and it did not happen
again. The Steam fights ran on the build before the last, which differs only in log lines.

The rows add 16 ms to the start of the game, once. The 63 animations take 0.1 to 0.3 s in all, within seconds of the start.

## Not tested

- Learning Sonic Boom, Mind Blast, Soothing Breeze and Gorgon Shield from their enemies. They did not use those skills while we watched,
  or we did not meet them.
- A learn chance below 100, in the game. (`LearnTiming=After battle` did not work before 1.2.0; see below.)
- The skills on slopes, and Cait Sith on his Moogle.
- Japanese on the screen, and the other languages.
- A 3-bar Doom at its full 99,999 against a boss with that much HP left, and Doom with Genji Gloves.
- Every enemy and every story battle.
- 1.0.1: learning from a real enemy (the code for it is 1.0.0's), and the skills cast on Epic.
- Removing the mod while one of its skills is on a shortcut.
- Other mods that change the same tables, besides the two above, and a mod manager such as Vortex.

## 1.1.0 with Zack and Sephiroth (2026-12-24)

On Steam, from a save that had Cloud, Zack and Sephiroth in the party, in the game's own Combat Simulator (Titan, and Corel Battle Intel: Sand Slitherers).

| What | Result |
| --- | --- |
| Beside Party Mod Manager 1.1.0 and Zack and Sephiroth Combat Fix 3.0: all eight new skills by each of the two | Pass |
| A Deathwheel's missiles hit Sephiroth, who alone had Enemy Skill equipped: Saturation Attack learned, with the game's "Learned" | Pass |
| Without either mod: Goblin Beatdown by both, Beta by Sephiroth | Pass |
| Goblin Beatdown by Zack, 10 m from a small enemy | He ran up and hit it: 9,999 |
| Without the Combat Fix, the game's own Plasma Discharge by Sephiroth | He stands still and nothing happens: the game has no animation of it for him |
| The usual party: Zack's and Sephiroth's animations are not loaded; Cloud's Doom | Pass |

Some hits on Titan did no damage to its HP: its barrier, Earthen Aegis, was up.

Not tried: Epic, a hit on Zack that teaches, Sephiroth's winged form, and putting the two in the party with Party Mod Manager's own menu. In an earlier
test of another mod its option lists crashed the game on our PC, with that mod switched off as well; we don't know why.

## 1.2.0 without UE4SS (2026-12-25 to 28)

The fights in the table ran beside UE4SS 3.0.1, because our harness read the game through it. On 27 December we repeated the main steps without
UE4SS, together with our other mods. Steam: a skill learned from an enemy's hit, shown in the list, used, and it lands. Epic: the same with Goblin Beatdown, learned by
a test file instead of a hit. The released file differs from that build in how reLink starts it and in its log. We started it on both stores, and on Steam also with
reLink 2.2.0 and beside UE4SS 4.0.0, and did not repeat the skills.

| What | Steam | Epic |
| --- | --- | --- |
| Start to the title without UE4SS, and beside 4.0.0: the mod finds the game's code and adds its rows and animations | Pass | Pass |
| Over 1.1.0: the first start still runs 1.1.0, switches it off and shows the message; the second runs 1.2.0 only | Pass | not tried |
| All eight new skills cast by Cloud | Pass | Doom |
| Cast by others | Tifa: Goblin Beatdown, Roulette. Zack and Sephiroth: Goblin Beatdown, Saturation Attack, Doom, Incinerate | Yuffie and Red XIII: Goblin Beatdown, Trine, Incinerate |
| Goblin Beatdown's bonus | Cloud, x8: 3,240 on Titan's barrier | Yuffie, x8: a Deathwheel defeated |
| Doom on a boss: the count, then one 9,999 at zero | Pass | the count |
| Doom on an ordinary enemy (Sandspitter) | not tried | The count starts; the party beat it before zero |
| Saturation Attack learned from a Deathwheel's missiles, at once, with the game's "Learned" | Pass | not tried |
| The same with When to Learn on After battle: learned when the fight was left | Pass, after the fix below | Pass |
| A change in the settings file while the game runs | Pass | Pass |
| Settings page in reLink 2.1.0, one change with the keyboard and two with the pad | Pass | not tried |
| Beside Cloud Unleashed: Set Shortcuts, the whole abilities list; Goblin Beatdown put on a shortcut | Pass | not tried |
| Beside Party Mod Manager and the Combat Fix: Zack's and Sephiroth's animations | Pass | not tried |
| Beside Junon Colosseum, Simulator Upgrade, No Popups and Battle Meters | not tried | Pass |
| Beside Remake Weapons 1.3 and Remake Armor 1.2, on UE4SS 3.0.1 and 4.0.0: their gear stays in the equipment lists and in Set Materia | Pass | not tried |

**Fault found: After battle.** Up to 1.1.0 the mod waited for an event of the battle scene that ordinary fights never send, so nothing was learned. 1.2.0 asks
the game twice a second, only while a skill is waiting, whether the fight is over.

**Cost**, on Steam: 30 fps in the field and in a fight, and no stall over 50 ms. This time we did not measure without the mod as well.

Not tried in 1.2.0: a skill beside UE4SS 4.0.0; reLink on Epic; Linux or Steam Deck; an ordinary enemy dying of Doom at zero; a fight ended by winning, with After battle; learning
an enemy's support skill; skills cast by Barret, Aerith and Cait Sith.
