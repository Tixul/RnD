# A relief one can read (VOLTIGE)

Four flying events over islands: high camera, few materials, one palette per tile chosen by material and distance.

![A relief one can read (VOLTIGE)](screenshot.png)

- **Status:** emulator only
- **Controls:** Title: UP / DOWN event, LEFT / RIGHT island, A or B start. Left alone, it plays by itself.
- **ROM:** [roms/voxel-readable.ngc](../../../roms/voxel-readable.ngc)
- **How it works:** [Voxel Terrain](../../../docs/Voxel-Terrain.md#6-a-material-engine-for-calm-flight)
- **Build:** run `build.ps1` here, or `python build_all.py voxel-readable` from the root

## The four events

| Event | Pad | Goal |
|---|---|---|
| AVION (plane) | D-pad turn, climb, dive; A throttle; B brake | rings in order, then land gently on the runway |
| DELTAPLANE (hang glider) | LEFT / RIGHT turn; UP dive; DOWN slow down; B brake | climb to 72 in the thermals (white chevrons), then land on the target |
| JETPACK | A climb; B hover; UP / DOWN forward, back; LEFT / RIGHT turn | burst the balloons, then land on the target |
| PARACHUTE | D-pad move; A open; B brake | rings in free fall, open, land on the target |

Points out of 100, 60 to pass. Nothing is saved.

## Files

| File | Role |
|---|---|
| `decor.py` | used by the generator |
| `epreuves.py` | used by the generator |
| `generate.py` | computes the tables, graphics and generated code |
| `outils_relief.py` | used by the generator |
| `son_lisible.py` | used by the generator |
| `src/` | C and assembly sources; the comment at the top of `main.c` describes the demo |
| `tools/` | build helpers and generators |
