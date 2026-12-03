# PlankFiducials

**Author:** Luciano Ristori
**Date:** November-December 2026

---

## Overview

Python tools to analyse OGP CMM (ZONE3) measurements of fiducials on silicon
sensor modules mounted on a populated plank.

Each module is measured at 4 fiducials, one near each corner (LL, LR, UR, UL).
The default fiducials are LL01, LR03, UR03, UL01 (the outermost fiducials that
are symmetric under a 180-degree rotation of the sensor, see
make_symmetric_table.py), but any fiducial of the table along the same row may
be used instead when the default one is hidden, for example by encapsulant. The
analysis recognises substitutes automatically.

The workflow has two steps:

1. `make_nominal_table.py` builds, once, the table of nominal positions of all
   fiducials and corner circles on a sensor, from a CMM measurement of one sensor
   (best: the average of several runs).
   `make_symmetric_table.py` then keeps only the fiducials that are symmetric
   under a 180-degree rotation; this is the table used for planks.
2. `fiducial_fit.py` analyses each plank measurement using that table.

`make_examples.py` writes synthetic test files with known answers (see
"Examples and tests").

Requires Python 3 with numpy.

---

## Installation

Clone the repository and link the two scripts into `~/bin` (which must be on
the shell's search path), so they can be run from any directory:

    git clone https://github.com/LucianoRistori/PlankFiducials.git ~/code/CMM/PlankFiducials
    chmod +x ~/code/CMM/PlankFiducials/*.py
    ln -s ~/code/CMM/PlankFiducials/fiducial_fit.py ~/bin/fiducial_fit
    ln -s ~/code/CMM/PlankFiducials/make_nominal_table.py ~/bin/make_nominal_table
    ln -s ~/code/CMM/PlankFiducials/make_symmetric_table.py ~/bin/make_symmetric_table

The links point to the files in the repository, so any change (or `git pull`)
takes effect immediately; nothing needs to be reinstalled. Check with
`which fiducial_fit`. If numpy is missing: `pip3 install numpy`.

Once installed, the commands below can be called without `python3` and without
the `.py` extension, e.g. `fiducial_fit MEASUREMENT_FILE`.

---

## make_nominal_table.py

    python3 make_nominal_table.py RAW_SENSOR_FILE [OUTPUT_FILE] [--cut UM]

Input: a CMM measurement of all fiducials of one sensor (`Label, X, Y, Z` per
line): the 4 corner circles (LLcircle, LRcircle, URcircle, ULcircle) and the
fiducial rows LL01-LL16, LR01-LR18, UR01-UR18, UL01-UL16, in a sensor frame with
LLcircle at the origin and LRcircle on the x axis. It may also be the average
of several runs of the same sensor (same labels, one line per point); the
current table was made this way, from 10 runs with the sensor moved between
them.

What it does:

- Fits an exact 1.000 mm grid to the fiducials (the pattern is lithographic, so
  the grid is exact). Outliers (default cut 4 um) are excluded from the fit.
  With correct finder settings in the ZONE3 routine there are none: in
  December 2026 all 68 fiducials fitted the grid within about 1 um. Earlier
  outliers of 12-110 um turned out to be wrong Centroid thresholds in
  individual routine steps, not real features; an outlier is a reason to check
  that step's finder.
- Idealises the circles to an exact rectangle (mean measured width and height).
- Centres the fiducial grid on the circle rectangle, with rows exactly parallel
  to x and y.
- Outliers keep their own measured offset from the grid, so the table describes
  what the CMM actually sees on them.
- Z = 0 for all points.

Output: `Label, X, Y, Z` per line (default name `PSFiducials_nominal.txt`).

---

## make_symmetric_table.py

    make_symmetric_table NOMINAL_TABLE [OUTPUT_FILE] [--tol UM]

On some modules the sensor is mounted rotated by 180 degrees. This has no
effect on the sensitive area, but the fiducial pattern is not fully symmetric.
The program keeps only the fiducials whose 180-degree partner (rotation about
the centre of the 4 corner circles) falls within TOL (default 2 um) of another
fiducial of the table; the circles are always kept. With this table neither the
CMM routine nor the analysis needs to know which sensors are rotated.

With the December 2026 table, 64 of the 68 fiducials are kept; excluded are
LR01, LR02, UR01, UR02 (the extra fiducials at the ends of the 18-long rows).
The input table is not modified; comment lines (#) at the top of the output give
the source, the tolerance and the excluded fiducials.

---

## fiducial_fit.py

    fiducial_fit MEASUREMENT_FILE [--nominal FILE] [--maxrms UM]

Example, from any directory:

    fiducial_fit L1TOP_Plank012_20261201101500.txt

### Which nominal table is used

The nominal table is not given on the command line in normal use. The program
looks for it in this order and uses the first one that applies:

1. `--nominal FILE` on the command line, if given (for an occasional
   different table).
2. The environment variable `PLANK_NOMINAL`, if it is set, e.g. in
   `~/.bash_profile`:

        export PLANK_NOMINAL=~/Dropbox/Documents/CMS/CMM_Work/Planks/PopulatedPlanks/PS_Fiducials/PSFiducials_nominal_20261203_symmetric.txt

3. The built-in default (constant `DEFAULT_NOMINAL` in `fiducial_fit.py`):
   `~/Dropbox/Documents/CMS/CMM_Work/Planks/PopulatedPlanks/PS_Fiducials/PSFiducials_nominal_20261203_symmetric.txt`

Old measurements taken at fiducials that are not in the symmetric table (for
example the October 2026 L1 bottom runs, measured at LR01 and UR01) need the
full table: `--nominal .../PS_Fiducials/PSFiducials_nominal_20261203.txt`.

The first line of every report states which table was used and where it came
from (`--nominal`, `PLANK_NOMINAL` or `built-in default`). If the file does not
exist, the program stops with an error saying which path it tried.

### Input and options

The `.txt` extension of the measurement file may be omitted.

A module with a missing corner fiducial (one of LL, LR, UR, UL absent from the
file) is **skipped**: a warning is printed, the report lists it under
"SKIPPED" with the missing points, and the analysis goes on with the other
modules. A skipped module takes no part in the global reference system or in
the superposition. In step 4, a step between two modules that are not
consecutive (because a module in between was skipped) is marked as such, since
it spans two module spacings.

Input: a ZONE3 fiducial file with lines `Name,X,Y,Z`, names LL1, LR1, UR1, UL1,
LL2, ... (corner + module number). Header text and non-fiducial lines (for
example circles) are ignored. An optional point named `ORG` defines the origin
of the global coordinate system.

- **File name.** It must start with `L<n>TOP` or `L<n>BOT`, where n = 1, 2 or 3
  is the layer (for example `L1TOP_Plank012_20261201101500.txt`). The layer
  and the face are taken from the name; any other name stops the program at
  once. The face decides how the data are interpreted (see "Coordinate systems
  and CMM setup").
- **Corner names are module-local.** LL, LR, UR, UL refer to the corners of the
  module in its own local frame (the frame of the nominal table), not to where
  the corner appears on the CMM screen. On the top face, for example, the local
  LL corner appears at the upper right of the CMM view.
- **Number of modules.** The expected number for each layer and face is in the
  table `MODULES_EXPECTED` in `fiducial_fit.py` (provisional: L1 3/4, L2 4/5,
  L3 5/6 for TOP/BOT). A different number only gives a warning, so a partly
  populated plank can still be analysed.

What it does:

1. **Per module:** identifies which fiducial was actually measured in each
   corner (searching every position in the row), fits a 3D rigid transform from
   the nominal table to the 4 measured points, and computes the 3D positions of
   the 4 corner circles. A module is flagged when its XY fit RMS exceeds the cut
   (default 30 um); the z non-planarity of the 4 points is reported separately.
2. **Global "mean" system:** its axes are the mean orientation of the modules,
   rotated to the global convention by the nominal face rotation (identity for
   TOP, R_x(180) for BOT); the origin is the `ORG` point if present, otherwise
   the centroid of all circles. All modules are used; flags are informational.
   The report gives the angle between this frame and the CMM frame, and the
   program **stops** if it exceeds `MAX_FRAME_ANGLE` (50 mrad, about 3
   degrees): that means a wrong setup on the CMM or a wrong face in the file
   name. See "Coordinate systems and CMM setup" and "The global reference
   system" below.
3. **Results:** circle positions and module poses (centre, rotation about Z,
   tilts about X and Y) in the mean system.
4. **Superposition by X translations:** each module is shifted along X only,
   so that the circles of all modules match as well as possible (least
   squares). The best shift of a module is simply the mean X of its 4 circles;
   the report gives these translations, the step between consecutive modules,
   the reference rectangle (average of the shifted circles of all modules) and,
   for every circle, the residual (dX, dY, dZ) from the reference, with RMS
   values per module and for the whole plank, and a summary table with the
   MIN, MAX and RMS of dX, dY and dZ over all circles. On a perfect plank all these
   residuals are zero, so they are the raw material for figures of merit.

Output: the report is printed and written to the current directory as
`<measurement>_report.txt`. An existing report is never overwritten: a second
analysis of the same file gives `<measurement>_report_2.txt`, then `_3`, and so on.
The report header records the analysis date and time, the code version (git
commit, with a warning if the code had uncommitted changes), the full paths of
the nominal table, the measurement file and the report file itself, and the
quality cut, so different reports of the same input can be compared.

---

## Examples and tests

`make_examples.py` writes synthetic files with known answers into `examples/`:

- `nominal_synthetic.txt`: a simple nominal table (not the real sensor table).
- `L1TOP_example.txt` (3 modules) and `L1BOT_example.txt` (4 modules): modules
  placed with known rotations and shifts, put on the CMM according to the
  convention below, with a small arbitrary CMM misalignment and one substitute
  fiducial per face.
- `L1TOP_reversed_example.txt`: a top face measured with the plank reversed.

Run, for example:

    cd ~/code/CMM/PlankFiducials/examples && fiducial_fit L1TOP_example.txt --nominal nominal_synthetic.txt

Expected results (step 3): TOP rotZ = +1, -1, 0 mrad and centre Y = 0, +10,
-10 um; BOT rotZ = +1, 0, -1, 0 mrad and centre Y = -5, +15, -5, -5 um;
substitutes UR05 (TOP module 2) and LL06 (BOT module 3). The reversed file
must stop with a frame angle of about 180 degrees. Rerun these after any change
to the code.

---

## Coordinate systems and CMM setup

### The frames

- **Global frame (one for both faces).** X along the plank, with the cooling
  tubes at small X; Y across the plank; Z normal to the plank, pointing from
  the bottom face towards the top face. It is right-handed. Seen from above
  the top face: X to the right, Y away, Z up. Seen with the bottom face up
  (plank turned over about X): X to the right, Y toward the viewer, Z down.
- **Module local frame.** The frame of the nominal fiducial table, attached to
  the sensor; local Z is the outward normal of the module face (away from the
  plank). Modules are mounted so that:
  - **TOP:** local X, Y and Z are the same as global X, Y and Z: the
    nominal fiducial positions appear "straight" in the measurement.
  - **BOT:** local X = global X, local Y and Z opposite to global Y and Z.
    Local = global rotated by 180 degrees about X: **R_x(180)**. In the X-Y
    plane the measured pattern appears "flipped" (mirror image in Y).

  A bottom module is a top module turned by 180 degrees about global X. On
  both faces the orientation arrow on the sensor points to -X; it sits at the
  +Y edge of the module on the top face and at the -Y edge on the bottom face.
  Each module is held by three screws, one on the arrow side and two on the
  opposite side; their positions are rigid with respect to the arrow. Top and bottom modules are staggered along X on
  purpose (full coverage, with overlaps used for alignment in situ).

### Measuring on the CMM

The plank always lies with the **cooling tubes on the left** and X running
along the plank to the right. The CMM alignment is set so that its axes are
the global axes:

- **TOP face up:** X to the right, **Y away** from the operator, Z up.
- **BOT face up:** X to the right, **Y toward** the operator, Z down (into
  the table), so that the frame stays right-handed and equal to the global
  frame.

The corner points are named by the module-local corners (see "Input and
options"). Each face is analysed on its own; only relative positions within
a face are measured, and no attempt is made to relate the TOP and BOT frames.

### How the program uses this

The face (from the file name) gives the nominal face rotation F (identity for
TOP, R_x(180) for BOT). Before any fit, the measured fiducials are rotated by
F into the module-local orientation. This is exact (F is the identity or a
180-degree rotation, it adds no error), and on the bottom face it matters: fiducial identification is a 2D fit in the module
plane, and on the bottom face the measured X-Y pattern is the mirror image of
the nominal one (the 180-degree rotation about X reverses Y in the plane). No
2D rotation can match a mirror image, so without this step identification
would fail or pick wrong substitutes. After the fit, every result is brought
back to measurement coordinates, and each module orientation is expressed in
the global convention (identity for a module placed exactly as designed).

The mean module orientation then gives the global frame. Since the CMM
already measures in the global frame, the two must agree to within the CMM
alignment (a few mrad). The program reports the angle between them and stops
if it exceeds `MAX_FRAME_ANGLE`. A plank measured the wrong way round, or a
file named TOP that contains a bottom face, gives about 180 degrees and is
caught at once.

---

## The global reference system

### What it is for

The results are meant to rank the mechanical quality of each plank. The idea
is simple: on a perfectly built plank, measured without errors, the 4 corner
circles of every module would form exactly the same rectangle, and the
rectangles of different modules would differ only by a shift along X. Any
deviation from that picture, after the X shifts, is a construction (or
measurement) error, and figures of merit can be built from it.

For this to work, the global reference system must be chosen so that it does
not absorb construction errors into its own definition.

### Definition used

- **Orientation.** Each module has its own orientation, given by the 3D fit of
  its fiducials: its local x axis (along the fiducial rows), local y axis and
  normal. The global axes are the **mean orientation of the modules**: the
  rotation that is closest, in the least-squares sense, to all module
  rotations (the orthogonal part of their sum), **rotated to the global
  convention** by the nominal face rotation (identity for TOP, R_x(180) for
  BOT; see "Coordinate systems and CMM setup"). In practice global X, Y and Z
  are the average module axes, made exactly perpendicular to each other and
  pointing as the global axes do. The face rotation is exact, so it adds no
  error and does not change the property explained below.
- **Origin.** The `ORG` point if it is in the measurement file, otherwise the
  centroid of all circles of all modules. The origin only shifts all
  coordinates together and does not change any relative quantity.

The module centres play no part in defining the orientation.

### Alternatives considered

1. **Axes from the module centres.** X along the best-fit line through the
   module centres, Z normal to the best-fit plane through all circles. (The
   first version of the program used the plane through all circles for Z.)
2. **Axes from external references on the plank,** for example the CMM
   alignment or dedicated reference points. This would require reference
   features that are not yet measured, and would mix the quality of the
   module placement with the quality of those references.

### Why the module orientations

Consider a plank where every module is rotated by the same small angle about
Z with respect to the line through the module centres: a "staircase".

- With the **module-based axes** (our choice), global X follows the modules.
  The modules come out unrotated, but their centres step in Y by about
  angle x pitch from one module to the next. After the X shifts the circle
  rectangles do **not** superimpose: the defect is visible.
- With **axes from the centres**, global X follows the line of centres. Every
  module comes out rotated by the same angle, and after the X shifts the
  rotated rectangles superimpose perfectly: the defect is **invisible**.

The same holds for a staircase in height (every module tilted by the same
angle about Y, centres at the same height). This is why Z is also taken from
the modules (their mean normal) and not from a plane fitted through all
circles: such a plane follows the module centres and would hide the tilt.

In short, a reference system built from the module centres absorbs any error
that is common to all modules; a system built from the mean module orientation
turns it into residuals, which is what a figure of merit needs.

### Things to keep in mind when reading the report

- The rotation and tilts of each module (rotZ, tiltX, tiltY) are measured with
  respect to the **average module**, so they average to about zero over the
  plank. A rotation or tilt common to all modules appears instead as a steady
  trend of the centre Y or Z with X.
- Module angles are measured over short distances (about 35 mm between the
  fiducials along x, about 98 mm along y). An angle error is multiplied by the
  distance from the centre of the plank, so measurement errors are amplified
  towards the ends of the plank, by a factor of order a few. Averaging over the
  modules reduces this.
- All modules, including flagged ones, enter the mean orientation. A badly
  measured module can therefore tilt the whole system; the report gives the
  RMS angle of the modules from the mean orientation as a check.
- Because each module gets its own X shift, errors in the spacing of the
  modules along the plank are not tested by this comparison. If the spacing
  matters, it needs a separate figure of merit (or fixed shifts equal to the
  design pitch).

---

## Data locations

Nominal table, the raw sensor measurement it comes from, plank measurements
and results are kept in Dropbox, not in this repository:

    ~/Dropbox/Documents/CMS/CMM_Work/Planks/PopulatedPlanks/
        PS_Fiducials/PSFiducials_20261203*.txt                  10 raw sensor runs (3 Dec 2026)
        PS_Fiducials/PSFiducials_avg10_20261203.txt             their average
        PS_Fiducials/PSFiducials_nominal_20261203.txt           nominal table (all 68 fiducials)
        PS_Fiducials/PSFiducials_nominal_20261203_symmetric.txt symmetric table (default for planks)
        PS_Fiducials/old_tables/                                November 2026 tables (reference only)
        results/                                      analysis results
