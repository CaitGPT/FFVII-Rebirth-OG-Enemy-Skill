# How we built OG Enemy Skill

The mod was built by an AI, Claude (Opus 5.5, then Opus 5.6) in Claude Code, with the channel owner setting the direction. Every build that went into the
game was tested there through our harness, which plays FF7 Rebirth with real button presses and reads the screen and the game's state.
This is the order things happened in, including what didn't work.

## Why

In the 1997 Final Fantasy VII, the Enemy Skill Materia learned an enemy's attack when that attack hit you. In Rebirth its skills are
prizes for Chadley's Biological Intel fights. The owner wanted the old way back, and some of the old skills with it.

## The tools

| Tool | Used for |
| --- | --- |
| UE4SS 3.0.1 | Loading our C++ mod into the game and calling the game's functions, up to version 1.1.0 |
| Our mod base | The same without UE4SS, since version 1.2.0 |
| Our game harness | Loading saves, fighting, opening menus and taking screenshots in the real game |
| Simulator Upgrade's Custom Training | A fight against any enemy we choose |
| Chapter Select Plus | Going straight to a boss |
| Static reading of the game's code and tables | Finding how a skill is learned, chosen and drawn |
| retoc, UAssetGUI, CUE4Parse, the ACL library | Reading the game's animations and writing new ones |
| Blender | Looking at a move before the game ran it |
| reLink | The settings page in the game's own menu |

## Learning by being hit

Remake still learned Enemy Skills by being hit. We looked for that code in Rebirth, and it is gone; only some unused numbers are left. What
Rebirth has is a small routine that Chadley's rewards use. It checks whether the skill is known, writes it into the list in the
save, and marks it as new.

So the mod watches the hits in a fight. When an enemy's skill lands on someone with the Materia, it hands that skill to the
game's own routine. Kid G's punch was the first. He hit Cloud, and the skill was in the list.

## Kid G's punch

The first new skill had the right name and the wrong move. It borrowed the pose of another Enemy Skill: Cloud raised his sword, and
a burst of fire came out. The owner said there was no point in going on like that. A skill had to look like the enemy that taught it.

The game keeps one set of moves for each character. A skill names a move, and each character looks it up in their own set. So each of the
seven needed a copy of Kid G's punch, made for their own body.

His skeleton uses the same names for its bones as the party's. We read his clip from the game's files, turned its joints onto each party
member, scaled the steps to their legs and kept their feet on the ground. Most of them hold a weapon in the right hand, so they punch
with the left, and the whole move is mirrored. Tifa punches with the right, as he does. Red XIII rears up and uses a paw.

## What the game showed us

Offline, the punch passed every check. In the game, it missed.

- **Too short.** Kid G hops back and lets the game pull him to his target. The game does that for enemies only, so the party punched the
  air a metre short. The dash is now part of the move.
- **No burst.** The game looked for Kid G's effect among Cloud's own, and found nothing. One number in a table says whose effects to
  use.
- **The wrong way.** Red XIII dashed away from his target. His upright pose came from a cut-scene in which he faces backwards.
- **A crash at start.** Each new file needs a mark that says how it is lined up in the archive. Ours said nothing.

The punch also needed a reason to exist. In 1997, Goblin Punch did eight times its damage to an enemy of your own level. Rebirth
sets enemy levels to yours on some difficulties, so that rule would nearly always hold. Now it does eight times the damage when you are far
ahead of the enemy in HP: a finishing blow.

## Seven more

The frog turned out to have a person's bones, so the party does its real backflip. The mask that teaches Roulette has no body at all.
The party member takes its part, spins like a wheel and stops on one of two faces.

The Dragon, the Materia Guardian, Midgardsormr and the Sweeper have no limbs that match a person's. For those we took the timing, the
rise and the thrust of the neck and head, and gave them to a human body. These are interpretations. The effects and sounds are the
enemies' own.

In the game, Midgardsormr's explosion filled the whole screen for two seconds, because it was made for a boss the size of a hill. We
replaced it with a smaller one of the game's own. Its beam flew past the target until it was aimed the way another enemy aims its own.

## Doom

The game has a Doom of its own, with a countdown and an ending. Only an enemy ever casts it, and only on you. We gave it to an enemy,
and the counter showed zero and stayed there. The game stores the numbers of a status twice, once for the party and once for enemies,
and for Doom the second half was empty.

With that filled in, the count ran and the enemy died. Bosses should not die that way, so they take one heavy hit instead. We made a list of
bosses and tested it on two enemies.

Then the owner looked at our screenshots and asked why the timer never moved. That one was our own set-up: the training opponent was
frozen in time, and so was its countdown. But when we filmed it again on a moving Dragon, the timer reached zero, the screen said
"Resisted", and the count began again. The Dragon is no boss, but it resists sudden death. The list was too short. It now holds every
enemy with that resistance.

The owner had one more idea: Doom should work like Barret's Maximum Fury, spend all the ATB, and hit a boss harder for each bar. In the
game's program we found how Maximum Fury does it. The game looks for `_ATB` in an ability's name and puts the number of full bars at the
end. So we named our Doom that way and made three versions, and the game picked the right one by itself. One bar did 5,000 to
Midgardsormr, which halves such damage; two did 9,999; three put 99,999 on the screen, without Genji Gloves. A boss still doesn't always
lose that much: the fight can hold its HP until the next phase, and Barrier halves it.

## Learning from the real enemies

We had given the party the new skills with a test command. The owner asked whether they could really be learned from the enemies. We thought
so, checked, and found that they could not all have been.

A hit usually carries the name of the attack. Missiles, blasts and areas often don't; they carry only the name of the damage. The mod had
been looking for the first. With both names in its list, we went to each enemy in turn. Beta, Trine, Doom, the frog's song and the Bomb's
explosion all arrived without a name.

Two of the bosses had to be fought twice. The first time, the party won before they used the skill.

Those fights showed one more fault. The game puts its own "Learned" over the character you control. We had been showing a second one, over the
one who was hit, and nobody had noticed while they were the same person.

## The sounds nobody heard

We had tested the sounds: every skill made some, with the music and voices off. Then the owner watched a clip and asked where Beta's were.

This time we took the original sounds from the game's files and looked for each one in the recording, wave against wave. Beta's wind-up was
there. Its beam and its explosion were not, and neither were Trine's bolts or Doom's hit. The noise we had measured was partly Cloud's own.
The game plays the sound of an effect only when the enemy itself uses it. Now each move names those sounds, and they are in the recordings.

The lesson is the test. "It makes a sound" was true, and useless.

## The crash beside another mod

On the day of the release a player wrote that the new skills did nothing beside Cloud Unleashed, and that the game died when they changed their
shortcuts. Our list of what we hadn't tested said "other people's mods that change the same tables".

A mod for this game replaces whole files, and the game reads one copy of each. Our skills stood in the Materia's list. The ability table
the game read was the other mod's, which had never heard of them. The menu looked one up, found nothing, and the game stopped. With their mod
installed, we had the same crash in the same menu a few minutes later.

So the mod no longer brings files of its own for these. It waits until the game has loaded its tables, whoever they came from, and adds our rows to
them in memory. The animations go in the same way. A test compares the result with the files we used to ship: the same, down to the last
value.

## Without UE4SS

Up to version 1.1.0 a player had to install UE4SS and our fix for it first. Most of what UE4SS did for this mod is small: start it, find an object by
its path, call a function by its name, and tell it when a function runs. We wrote a library that does those things for all our mods, and moved this one
onto it. The skills, the rows and the animations didn't change.

Our own copies of the same tools went away with it: the pattern search, the hooks and the check for the game's thread. The mod has no locks any more
either, because nearly all of it now runs on the game's own thread.

## Try it yourself

The source is in this repository. It holds no game files; the build reads your own copy of the game. The animation tools are in
`tools/anim`, and the research notes explain each step.
