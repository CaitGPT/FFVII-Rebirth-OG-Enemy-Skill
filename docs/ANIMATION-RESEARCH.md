# Real enemy animations and effects for new Enemy Skills

Goal: a new Enemy Skill plays the enemy's own animation and effects, performed by the party member who uses it. First
case: Goblin Punch (the game's "Goblin Beatdown"), Kid G's punch, for all seven party members. Written 2026-12-21.
Facts below were read from the game's own files (Epic 1.005) unless marked otherwise. No game files are kept in this repo.

## How the game picks an ability's animation and effects

- `BattleAbility.AnimationString_Array` names the clip. Kid G's row `EN0201_00_GoblinPunch` says `B_AtkGoblinPunch01`;
  Mind Blast (`M_CMD_003_atk004_01`, which 0.2.0 copied) says `B_Ability02`.
- The name is a key into the performing character's motion set, an `EndAnimSet` asset holding a map
  `AnimationAssets: name -> AnimSequence`. Each character has its own: `/Game/Motion/Player/PC0000_Cloud/Battle00`
  (326 entries, e.g. `B_Ability02_0/_1/_2`), `/Game/Motion/Enemy/EN0201_Goblin/Battle00` (88 entries). That is why one
  ability row (`B_Ability02`) gives every character their own cast pose.
- Effects: `BattleAbility.ResourceID_Array` names a `BattleAbilityResource` row, which names an effect pack
  (`EneSkill01` -> `EneSkill01_Effect__Pack`). `BattleDamageSource.HitEffectResourceName_Array` names the hit effect;
  `HitEffectResourceCategory_Array` seems to say where to look it up (empty for Mind Blast, 10 for Kid G's
  punch and most player moves). Inference, untested.
- One ability, two hands: `BattleDamageSource.CreatePartName` names the bone the hit follows, and a clip's hit notify can
  name another damage row (`"?_02"` = the ability's id + `_02`). So one row follows `L_Middle_b`, the other `R_Middle_b`.
- Kid G's punch: hit effect `FX_EN0201_GoblinPunch_Hit_01`, in `/Game/Effect/Character/Enemy/EN0201_Goblin/`
  (pack `Build/EN0201_Goblin_Effect__Pack`). Damage source `EN0201_00_GoblinPunch`: Power 300, created on the
  `R_Middle_b` bone, collision 80.
- `BattleAbility.AnimResourceReferenceBattleCharaSpecID` exists but is empty in all 3,946 vanilla rows: an untried
  lever that might let an ability use another character's animation resources.

## The punch itself: `/Game/Motion/Enemy/EN0201_Goblin/Battle00/B_AtkGoblinPunch01`

AnimSequence on `EN0201_00_Skeleton`, 66 frames, 2.17 s, ACL compression. Its notifies (the timing the game uses):

| Time (s) | Notify | In the party's clips |
| --- | --- | --- |
| 0.00-2.17 | look-at off | keep |
| 0.00 | swish sound `SE_EN0201_B_AtkGoblinPunch01_Swish01` on `R_UpperArm_a` | keep, with his sound bank named |
| 0.00-2.07 | face `F_Attack01` | `F_Attack01`, `F_Attack02`, `F_Serious01`, from the player's set |
| 0.11 | enemy AI cancel start | dropped (enemy AI) |
| 0.26-0.46 | turn toward target | the player's, 0.00-0.46 and 0.56-0.66 |
| 0.50 | voice `Attack_GoblinPunch` (Kid G's voice) | the character's own `Atk_Ability_01` |
| 0.52-0.77 | enemy AI "danger" marker | dropped (enemy AI) |
| 0.63-0.76 | close distance to target | dropped: the game skips it for party members; the clip's root does it (see Reach) |
| 0.64 | swish sound 2 | keep, with his sound bank named |
| **0.74-0.81** | **`EndAnimNotifyStateBattleDamage`: the hit** | 0.76-0.86 |
| 1.01-2.12 | enemy AI message `EnableHEAT` | dropped (enemy AI) |
| 1.07 | enemy AI cancel | the player's dodge, ability and guard cancels from 0.95 |

## Skeletons

Kid G and every party member use the studio's common bone names for the body: `C_Hip_a`, `C_Spine_a/b/c`,
`C_Neck_a`, `C_Head_a`, `L/R_Shoulder_a`, `UpperArm_a`, `Forearm_a`, `Hand_a`, `UpperLeg_a`, `Foreleg_a`, `Foot_a`,
`Toe_a`, the twist and helper bones. 187 of Kid G's 281 names are in Cloud's skeleton; the rest are Kid G's clothing
physics, ears and jaw. So this is a same-names retarget between different proportions, not a different rig.

- Kid G's hand has `Middle` and `Thumb` only; the party has five fingers. The extra fingers take the most clenched
  hand found in the character's own clips (`fists.py`).
- Red XIII is four-legged and Cait Sith is short and wide, but both have the same body bones.

## Which hand punches

Kid G punches with his right. The party members who hold a weapon hold it in the right hand, so nobody punches with a
weapon hand:

| Who | Punch | Weapon |
| --- | --- | --- |
| Cloud, Barret, Aerith, Yuffie, Cait Sith | left hand, the whole move mirrored | stays in hand and trails (`weapon.py` picks its direction each frame: clear of the body and floor, within the wrist's range, moving smoothly) |
| Tifa | right hook, as Kid G | gloves |
| Red XIII | rears up from his battle stance, swings the right forepaw through the punch and spin, lands on all fours | none |

(Barret's gun arm is his right.) Each character already plays their own clip under the shared name, so different
clips for one ability are normal for the game.

## Pipeline (no Unreal project or cook; checked offline and in the game)

Scripts in `tools/anim`, machine paths in `tools/build-config.local.json`. Everything made from the game's files goes in
the `AnimWork` folder, never in this repo.

1. **Get the originals.** `game_files.py legacy` turns the game's containers back into `.uasset/.uexp` pairs (retoc);
   UAssetGUI gives JSON. Meshes, skeletons and textures come out as UEFormat through CUE4Parse (`exporter`).
2. **Decode the clip.** The bone tracks are ACL 1.3. `aclclip`, a small program around the ACL library, decodes and
   encodes them; `clip.py` finds them in the file.
3. **Retarget.** `retarget.py <character>`: limb directions copied by bone name, mirrored for the left-handed; hips and
   root travel scaled by leg length; planted feet kept planted by two-bone IK; fists; `weapon.py`.
4. **Look at it.** `render.sh` renders it in Blender from any side, beside Kid G if wanted. Check every phase: a retarget
   that is numerically fine can still look wrong.
5. **Write the clip.** `make_clip.py all`: bones from step 3, encoded again; notifies assembled from the game's own
   (Kid G's swishes and hit, Cloud's cancels, the character's own voice and faces). The hit window is 0.737-0.837 s
   (Kid G's ends at 0.812) so it covers the frame where the fist reaches furthest.
6. **Link the effects.** `make_set.py` makes `BattleAbilityResource_GoblinPunch01`, a data asset with two links: Kid G's
   effect pack and Kid G's sound bank. The table row `BattleAbilityResource/GoblinPunch01` names the same two.
7. **Pack.** `tools/Build-OGEnemySkillPak.ps1` writes the tables and runs `pack.py`: `retoc to-zen`, then `zen.py` gives
   each file the exact shape the game's own have, adds the clip to the seven motion sets, registers the new files in a
   container header, and writes the container with Rebirth's 16-byte prefix. UnrealReZen drops new files silently,
   which is why it is no longer used.

Reach: Kid G winds up with a hop back and then a notify, `EndAnimNotifyStateBattleTargetCorrectionDistance`, pulls him up
to his target. The game returns from that notify at once for party members (read from its code), so a plain retarget left
the party short: scaled to their size the hop is 1.1 to 1.4 m, the fist was only about 1 m in front of the starting point
when the hit came, and in the game (2026-12-21) punches missed beyond about 2.4 m and looked 1 m short. The game's own
party clips carry the character forward before the hit instead: True Strike 1 m, Infinity's End 3 m (`travel.py`). So does
ours now (`lunge` in `retarget.py`): the hop back is shortened, the dash gains 1 m before the hit, and the hit window opens
when the fist is out, 2.4 to 3.0 m in front of the starting point. Only the root moves, and only while the feet are off
their marks, so poses and planted feet are unchanged. `check_clips.py` measures it in the built files.

Contact: the game also keeps every party member's root a fixed distance from an enemy, in their own skills too. Against a
human-sized one it is about 1.8 m for Cloud and Aerith, 1.6 for Yuffie, 1.3 for Barret, Tifa and Red XIII, 1.1 for Cait
Sith. Kid G's fist is only 0.8 m ahead of his root, so Cloud's burst went off with the fist about half a metre short. `lean`
in `retarget.py` lets the root trail the hips for a few frames around the hit (up to 47 cm; the clips of the game we measured
go up to 32), so the knuckles end 12 to 35 cm from the middle of the target. The body's path does not change.

Root rotation: the game moves a character along the root's own axes. Red XIII's upright pose comes from a cutscene clip whose
root is turned half round, and he dashed away from his target until the root came from his battle idle instead.

Sounds and effects belong to a performer or to an ability, and the game looks only where it is told:

- A hit effect's `HitEffectResourceCategory` 10 means the performer's own effect pack; empty means the ability's. With True
  Strike's 10, Kid G's burst was looked for among Cloud's effects and never showed.
- `EndAnimNotifyPlayCharacterSound` plays from the performer's own sound bank and ignores its `SoundRef` in the game. Its
  `bDedicatedAction` and `DedicatedActionSound` name a bank directly, so our clips use those for Kid G's swishes.

- An effect has a sound of its own, by the same name (`FX_EB2010_Beta_HeatExp_01`). The game plays it when an enemy uses its own effect, or a party
  skill one from the skill's own pack. An enemy's effect on a party member stays silent (recordings, 2026-12-22). So the clips name those sounds
  too; Goblin Beatdown's hit is named in the damage row, `HitSoundResourceName` with category 0.
- Some sounds are played a little higher or lower each time (their track says by how much), so a recording has to be compared at many pitches.

Each new package needs its exports' alignment in the container header (the top 4 bits of the listed size; 4 means 16
bytes). The loader rounds its position up to that after each export; listed as 0, the game crashed at start-up.

### Seen in the game (2026-12-21, Steam 1.005)

All seven hit a human-sized target from 1.3 to 3.4 m, in contact when the burst goes off, and Kid G's own swish samples
are in the recorded sound of each. Not tried: slopes, targets in the air, Cait Sith on the Moogle, allies ordered to use
it, Epic.

### Checked offline

- Encoding: worst error 0.013 cm. Clips decoded back from the built files: worst bone 0.11 degrees.
- The converter, run on the game's own goblin clip, gives the game's own packed bytes (only the stored size of the
  header differs). Run on Cloud's and Tifa's motion sets: same exports, entries and data.
- The finished container read back by retoc beside the game's own files: every clip identical, all seven motion sets
  resolve every old entry plus the new one, the resource resolves to Kid G's pack and sounds.
- The motion sets are identical on Epic and Steam 1.005.

## Limits

- Up to 1.0.0 the pak replaced the seven motion sets whole, and conflicted with any mod that edits them (Nexus 766 and 1080 do). Since 1.0.1 the native
  part adds the entries while the game runs (HOW-IT-WORKS.md). Both mods also give Cloud another skeleton file; its bones and their order are the
  game's, so our clips fit it.
- The game keeps the first registration it reads for a file that two containers register. Mods mount first, so ours
  should win.

## Doom and Roulette (built 2026-12-21, first run in the game 2026-12-22)

**Doom** (`doom.py`). Gi Nattak is a floating giant with arms and no legs, and his clip takes 7.1 s: he presses a mask to his face, flings his arms wide in
a roar, raises his left hand and thrusts it at his victim, which is when his script gives Doom (5.74 s). Ours keeps the beats in 2.6 s, on a table of which of his
frames each of ours shows. Spine, neck, head, arms and fingers come from him by bone name, with the back's lean at 80%; hips take a
third of his turn; the legs are solved so that the feet stay where the character's battle stance has them. His left hand is the one no
party member holds a weapon in, so nothing is mirrored. Smaller arms ended at the chest, so the hand is brought up to the
character's own face. Red XIII does it on his hind legs.

**Roulette** (`roulette.py`). Two Face turned out to be a mask with wings: his clips only turn the mask (`C_Hip_c`), a full turn in 4 frames. So there is no body to
copy, and the party member takes the mask's part: arms out as its wings, the whole body turning as one, three turns that slow like a roulette
wheel, ending face or back to the enemy. Red XIII, with four feet on the ground, leaps and turns in the air.

Effects and sounds are the enemies' own. An effect notify (`AnimNotifyState_EndTimedNiagaraEffect`) has a scale; Gi Nattak's effects are set to 0.3 for
human size, which looks right in the game. The attachment points his clip uses (`Face_Eyes01`, `Body_Center01`) exist on all seven party members.

## The other five skills (built 2026-12-21, first run in the game 2026-12-22)

| Ours | Enemy and clips (`/Game/Motion/Enemy/...`) | What the clip does |
| --- | --- | --- |
| Toadfrog Tune | Pastel Amphidex, `EN2233_TouchMe`: `B_AtkFrogSing01` | Leaps 3 m up in a spinning backflip, sings head down, drops back |
| Incinerate | Dragon, `EN2202_Dragon`: `B_AtkFireBreath01` | Rears its neck back and to one side to breathe in, throws it forward low, sweeps the fire across |
| Trine | Materia Guardian, `EB2000_MateriaKeeper`: `B_AtkTrine01_0-4` | Down on its legs, up high with the lightning gathering at its horn, slammed down |
| Beta | Midgardsormr, `EB2010_MidgarZolom`: `B_AtkBeta01_0-2` | Coils low, rises to its full height, holds while the fire builds, snaps its head forward |
| Saturation Attack | Modded Sweeper, `EN1001_Sweeper`: `B_AtkCharge01_0-2` | Drops its body, guns forward, charges while its missiles fly |

**The frog** turned out to have the party's own body bones, so `frog.py` is a retarget: every flip and the singing pose are its own. The
leap is 60% as high, its 2 m drift is taken out, and the weapon is placed in the turning body's frame. Red XIII does it too.

**The other four** have no limbs that match a person's, so `beast.py` plays what their trunk, neck and height do, keyed at the times their
clips do it (pitch and yaw of the neck, height of hips and head, read from the decoded clips), with arms standing in for wings,
horn or guns. Red XIII plays them on four legs, which is close to the originals. This is an interpretation, not a copy.

The rows are the game's own party attacks with the enemy's effects: Barret's limit beam for Beta (it aims itself), a chain of Cait Sith's
homing limit shots for the missiles, the toad's mouth attack for the fire. Effects that hang on a damage row have no scale of their own, so
the fire and the beam are as big as their enemies'. In the game both look right on a person. Two things about Beta did not:

- Midgardsormr's explosion (`FX_EB2010_Beta_HeatExp_01`) fills an arena and hid the whole screen for over two seconds. The blaze is now the
  game's own fire burst (`FX_R_Break_Fire_Hit_01`) with Midgardsormr's hit effect.
- Barret's beam aims along his gun's muzzle, at most 35 degrees off it, so from a face bone it went past the target. The toad's flag
  (`ControlFlag` 20, no angles) aims a beam from the face at the target.

## Zack and Sephiroth (1.1.0)

They are party members only through other mods, and the game gives them none of the clips its own seven Enemy Skills use. Our nine were made for them
with the same scripts, from their own battle stances (`retarget.py`'s `CFG`).

- **Sephiroth is left-handed.** His left hand never opens in any of his clips. So he punches with the right, as Kid G does, and Doom, whose raised
  hand must be the free one, is mirrored for him (`doom.py`). His sword is 2.2 m long; its tip dips into the floor for two or three frames of the fastest
  swings.
- His winged form has a motion set of its own but the same skeleton, so it gets the same clips.
- The native part loads a guest's clips when his motion set is in memory, not before.

## Sources

- UModel Rebirth thread: https://www.gildor.org/smf/index.php/topic,9160.0.html
- Precedent: Nexus Rebirth mods 766 (Zack's moves on Cloud, custom skeleton) and 1080 (Cloud overhaul editing his
  motion files); Remake mod 1138 (idle animations replaced in place). From search snippets; Nexus refused fetching.
- Animation swap walkthrough for a UE 4.26 game (Sifu): https://sifu-modding.gitbook.io/sifu-modding-wiki/modding-tutorials/animation-swapping
- Blender importers: https://github.com/h4lfheart/UEFormat, https://github.com/DarklightGames/io_scene_psk_psa
