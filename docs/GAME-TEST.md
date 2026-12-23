# Tests in the game

The mod was tested in the running game, version 1.005, through our harness, which plays with real button presses. A test passed only
when the screen showed the result; the mod's log and the game's own numbers were compared with it. Ordinary enemies came from Custom
Training in our Simulator Upgrade mod, bosses through our Chapter Select Plus. Constant Max HP was on and Constant Max Damage off.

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

## Not tested

- Learning Sonic Boom, Mind Blast, Soothing Breeze and Gorgon Shield from their enemies. They did not use those skills while we watched,
  or we did not meet them.
- `LearnTiming=After battle`, and a learn chance below 100, in the game.
- The skills on slopes, and Cait Sith on his Moogle.
- Japanese on the screen, and the other languages.
- A 3-bar Doom at its full 99,999 against a boss with that much HP left, and Doom with Genji Gloves.
- Every enemy and every story battle.
- Other people's mods that change the same tables.
