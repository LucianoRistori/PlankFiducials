#!/usr/bin/env python3
"""
fiducial_fit.py - module and circle positions on a populated plank.

Usage:  fiducial_fit.py MEASUREMENT_FILE [--nominal FILE] [--maxrms UM]

MEASUREMENT_FILE : Label, X, Y, Z  with labels LL<m>, LR<m>, UR<m>, UL<m> for module m.
                   The corner names refer to the module-LOCAL corners (local frame
                   of the nominal table), not to their position on the CMM screen.
                   The file name must start with L<n>TOP or L<n>BOT (n = 1, 2, 3):
                   layer and face are taken from it.
                   Header and other non-fiducial lines are ignored.
                   An optional point labelled ORG (normally first line) defines the
                   XYZ origin of the global system; otherwise the centroid of the
                   circles of all modules is used.
Nominal table    : Label, X, Y, Z (sensor frame), found in this order:
                   1. --nominal FILE
                   2. environment variable PLANK_NOMINAL
                   3. built-in default DEFAULT_NOMINAL (below)

Step 1: for each module, identify which fiducial was actually measured in each
        group (LL 1-16, LR/UR 1-18, UL 1-16) by a 2D rigid fit over all label
        combinations, then fit a 3D rigid transform nominal -> measured and
        compute the 3D positions of the 4 circles.
Step 2: global "mean" system: its axes are the mean orientation of the modules,
        rotated to the global convention by the nominal face rotation
        (identity for TOP, R_x(180) for BOT); origin at ORG (if present) or at
        the centroid of the circles. The analysis stops if this frame differs
        from the CMM frame by more than MAX_FRAME_ANGLE.
        See README, "The global reference system", for the reasons.
Step 3: transform circles and module poses to the mean system.
Step 4: superimpose the modules by X translations only (best match in the
        least-squares sense) and report the translations and the residuals.

Output: the report is printed and written to <measurement>_report.txt in the
current directory; an existing report is never overwritten (_report_2.txt, ...).
"""
import sys, os, itertools, re, subprocess, datetime
import numpy as np

GROUPS = {'LL': 16, 'LR': 18, 'UR': 18, 'UL': 16}
CIRCLES = ['LLcircle', 'LRcircle', 'URcircle', 'ULcircle']
DEFAULT_NOMINAL = ('~/Dropbox/Documents/CMS/CMM_Work/Planks/PopulatedPlanks/'
                   'PS_Fiducials/PSFiducials_nominal_20261203_symmetric.txt')

# Expected number of modules per (layer, face).  PROVISIONAL - to be checked.
# A different number in the file only gives a warning.
MODULES_EXPECTED = {(1, 'TOP'): 3, (1, 'BOT'): 4,
                    (2, 'TOP'): 4, (2, 'BOT'): 5,
                    (3, 'TOP'): 5, (3, 'BOT'): 6}

# Nominal rotation from the module local frame to the global (CMM) frame,
# for each face (see README, "Coordinate systems").  Each matrix is its own
# inverse.
#   TOP: local X, Y, Z the same as global                  -> identity
#   BOT: local X same as global X, Y and Z opposite        -> R_x(180)
FACE_ROT = {'TOP': np.diag([1.0, 1.0, 1.0]),
            'BOT': np.diag([1.0, -1.0, -1.0])}

# The global frame derived from the modules must agree with the CMM frame.
# A larger angle means a wrong setup (e.g. plank reversed) or wrong face.
MAX_FRAME_ANGLE = 0.050     # rad (about 3 degrees)


def read_table(path):
    """Read 'Label, X, Y, Z' lines; skip blank, comment, header and other
    non-numeric lines (e.g. ZONE3 template header text)."""
    d = {}
    for line in open(path):
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        p = [s.strip() for s in line.split(',')]
        if len(p) < 4:
            continue
        try:
            d[p[0]] = np.array([float(v) for v in p[1:4]])
        except ValueError:
            continue
    return d


def rigid2d(A, B):
    ca, cb = A.mean(0), B.mean(0)
    a, b = A - ca, B - cb
    th = np.arctan2((a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]).sum(), (a * b).sum())
    R = np.array([[np.cos(th), -np.sin(th)], [np.sin(th), np.cos(th)]])
    r = B - (A @ R.T + (cb - R @ ca))
    return np.sqrt((r ** 2).sum(1).mean())


def rigid3d(A, B):
    """Kabsch: B ~ R A + t"""
    ca, cb = A.mean(0), B.mean(0)
    U, S, Vt = np.linalg.svd((A - ca).T @ (B - cb))
    D = np.diag([1, 1, np.sign(np.linalg.det(Vt.T @ U.T))])
    R = Vt.T @ D @ U.T
    t = cb - R @ ca
    return R, t, B - (A @ R.T + t)


def identify(nom, B2):
    """Return (best labels, best rms, next-best rms) using 2D rigid fits.
    Only fiducials present in the nominal table are candidates (the symmetric
    table leaves some out)."""
    res = []
    cand = [[i for i in range(1, n + 1) if f"{g}{i:02d}" in nom]
            for g, n in GROUPS.items()]
    for combo in itertools.product(*cand):
        names = [f"{g}{i:02d}" for g, i in zip(GROUPS, combo)]
        A = np.array([nom[n][:2] for n in names])
        res.append((rigid2d(A, B2), names))
    res.sort(key=lambda x: x[0])
    return res[0][1], res[0][0], res[1][0]


def main():
    args = sys.argv[1:]
    maxrms = 0.030
    if '--maxrms' in args:
        i = args.index('--maxrms'); maxrms = float(args[i + 1]) / 1000; del args[i:i + 2]
    nominal = None
    if '--nominal' in args:
        i = args.index('--nominal'); nominal = args[i + 1]; del args[i:i + 2]
    if len(args) != 1:
        sys.exit("usage: fiducial_fit MEASUREMENT_FILE [--nominal FILE] [--maxrms UM]")
    # layer and face from the file name: it must start with L<n>TOP or L<n>BOT
    fm = re.match(r'L([1-3])(TOP|BOT)', os.path.basename(args[0]))
    if not fm:
        sys.exit(f"File name must start with L<n>TOP or L<n>BOT (n = 1, 2 or 3): "
                 f"{os.path.basename(args[0])}")
    layer, face = int(fm.group(1)), fm.group(2)
    if nominal:
        source = '--nominal'
    elif os.environ.get('PLANK_NOMINAL'):
        nominal, source = os.environ['PLANK_NOMINAL'], 'PLANK_NOMINAL'
    else:
        nominal, source = DEFAULT_NOMINAL, 'built-in default'
    nominal = os.path.expanduser(nominal)
    if not os.path.isfile(nominal):
        sys.exit(f"Nominal table not found: {nominal}  (from {source})\n"
                 "Give it with --nominal FILE or set PLANK_NOMINAL.")
    mfile = args[0]
    if not os.path.isfile(mfile) and os.path.isfile(mfile + '.txt'):
        mfile += '.txt'                     # allow the name without .txt
    if not os.path.isfile(mfile):
        sys.exit(f"Measurement file not found: {os.path.abspath(args[0])}")
    args[0] = mfile
    nom = read_table(nominal)
    meas = read_table(args[0])
    args = [nominal, os.path.abspath(args[0])]
    # report file, never overwritten: <measurement>_report.txt, _report_2.txt, ...
    base = os.path.abspath(os.path.splitext(os.path.basename(args[1]))[0] + '_report')
    name, n = base + '.txt', 1
    while os.path.exists(name):
        n += 1; name = f"{base}_{n}.txt"
    org = meas.pop('ORG', None)
    # keep only fiducial points LL<m>, LR<m>, UR<m>, UL<m>; ignore anything else
    # (e.g. circle lines from the ZONE3 circle block)
    meas = {k: v for k, v in meas.items() if re.fullmatch(r'(LL|LR|UR|UL)\d+', k)}
    # Bring the measured fiducials to the module-local orientation with the
    # nominal face rotation F (exact, no error), so that the fits of step 1
    # (2D identification and 3D fit) compare like with like.  Results are
    # brought back to measurement coordinates after the fit.
    F = FACE_ROT[face]
    meas = {k: F @ v for k, v in meas.items()}
    allmods = sorted({k[2:] for k in meas}, key=lambda s: (len(s), s))
    # a module with a missing corner fiducial is skipped (clear message, analysis goes on)
    skipped = {m: [g + m for g in GROUPS if g + m not in meas] for m in allmods}
    skipped = {m: miss for m, miss in skipped.items() if miss}
    mods = [m for m in allmods if m not in skipped]
    for m, miss in skipped.items():
        print(f"WARNING: module {m} skipped - missing {', '.join(miss)}", file=sys.stderr)
    if not mods:
        sys.exit("No module has all 4 fiducials (LL, LR, UR, UL): nothing to analyse.")
    nexp = MODULES_EXPECTED[(layer, face)]
    count_note = ''
    if len(allmods) != nexp:
        count_note = (f"   <- WARNING: {len(allmods)} modules in the file, "
                      f"{nexp} expected for L{layer}{face}")
        print("WARNING:" + count_note.split('WARNING:')[1], file=sys.stderr)

    out = []
    pr = out.append
    pr(f"Analysis date : {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    pr(f"Code version  : fiducial_fit {code_version()}")
    pr(f"Nominal table : {args[0]}  (from {source})")
    pr(f"Measurement   : {args[1]}")
    pr(f"Layer / face  : L{layer} {face}  (from the file name){count_note}")
    pr(f"Report file   : {name}")
    pr(f"Quality cut   : XY fit RMS < {maxrms*1000:.1f} um")
    pr(f"Modules       : {', '.join(mods)} analysed"
       + (f";  SKIPPED: " + '; '.join(f"{m} (missing {', '.join(v)})" for m, v in skipped.items())
          if skipped else '') + "\n")

    # ---------------- Step 1 ----------------
    pr("STEP 1 - per-module fits (measurement coordinates, mm)")
    M = {}
    for m in mods:
        B = np.array([meas[g + m] for g in GROUPS])
        names, rms2, next2 = identify(nom, B[:, :2])
        A = np.array([nom[n] for n in names])
        R, t, r = rigid3d(A, B)
        rms = np.sqrt((r[:, :2] ** 2).sum(1).mean())      # XY quality
        warp = np.abs(r[:, 2]).mean()                     # z non-planarity of the 4 points
        # back to measurement coordinates: points p = F q; module orientation
        # expressed in the global convention: F R F (= identity for a module
        # placed exactly as designed)
        r = r @ F
        circ = {c: F @ (R @ nom[c] + t) for c in CIRCLES}
        R = F @ R @ F
        t = F @ t
        good = rms < maxrms
        M[m] = dict(names=names, R=R, t=t, r=r, rms=rms, warp=warp, circ=circ, good=good)
        pr(f"\nModule {m}:  {'OK' if good else 'FLAGGED (XY fit RMS above cut)'}")
        for g, n in zip(GROUPS, names):
            sub = '' if n == f"{g}01" else '   <- substitute'
            pr(f"   {g}{m:<3s} identified as {n}{sub}")
        pr(f"   identification: best 2D RMS {rms2*1000:.1f} um, next best {next2*1000:.0f} um")
        pr(f"   3D fit: XY RMS {rms*1000:.1f} um;  z non-planarity (mean |dz|) {warp*1000:.1f} um")
        pr(f"   residuals (dx,dy,dz) um:")
        for g, rr in zip(GROUPS, r):
            pr(f"      {g}{m:<3s} {rr[0]*1000:7.1f} {rr[1]*1000:7.1f} {rr[2]*1000:7.1f}")
        for c in CIRCLES:
            p = circ[c]; pr(f"   {c:9s} {p[0]:10.4f} {p[1]:10.4f} {p[2]:9.4f}")

    goodm = mods          # all modules enter the global system; flags are informational

    # ---------------- Step 2 ----------------
    # Orientation of the global system = mean orientation of the modules:
    # the rotation closest (least squares) to all module rotations R_m,
    # i.e. the orthogonal part of sum(R_m)  (X, Y, Z = mean local x, y, normal).
    P = np.array([M[m]['circ'][c] for m in goodm for c in CIRCLES])
    cen = P.mean(0)
    U, S, Vt = np.linalg.svd(sum(M[m]['R'] for m in goodm))
    Rmean = U @ np.diag([1, 1, np.sign(np.linalg.det(U @ Vt))]) @ Vt
    X, Y, n = Rmean[:, 0], Rmean[:, 1], Rmean[:, 2]
    G = np.vstack([X, Y, n])          # rows = global axes in measurement coords
    # the derived frame must agree with the CMM frame
    frame_angle = np.arccos(np.clip((np.trace(Rmean) - 1) / 2, -1, 1))
    if frame_angle > MAX_FRAME_ANGLE:
        sys.exit(f"STOP: the frame derived from the modules is rotated by "
                 f"{np.degrees(frame_angle):.1f} degrees from the CMM frame "
                 f"(limit {np.degrees(MAX_FRAME_ANGLE):.1f}).\n"
                 f"Check the setup on the CMM (cooling tubes on the left; Y away "
                 f"for TOP, toward you for BOT) and that the file name ({face}) "
                 f"matches the face measured.")
    O = org if org is not None else cen
    to_g = lambda p: G @ (p - O)

    pr("\nSTEP 2 - global mean system (in measurement coordinates)")
    pr(f"   modules used : {', '.join(goodm)}")
    pr(f"   face rotation: {'identity' if face == 'TOP' else 'R_x(180)'} (local -> global)")
    pr(f"   angle between this frame and the CMM frame: {frame_angle*1000:.3f} mrad"
       f"  (limit {MAX_FRAME_ANGLE*1000:.0f} mrad)")
    pr(f"   origin       : {'ORG point' if org is not None else 'centroid of circles'}"
       f"  ({O[0]:.4f}, {O[1]:.4f}, {O[2]:.4f})")
    for lab, v in zip('XYZ', G):
        pr(f"   {lab} axis       : ({v[0]: .6f}, {v[1]: .6f}, {v[2]: .6f})")
    rz = np.arctan2(X[1], X[0]); tilt = np.arccos(np.clip(n[2], -1, 1))
    pr(f"   rotation of X about measurement z: {rz*1000:.3f} mrad;  tilt of Z from measurement z: {tilt*1000:.3f} mrad")
    spread = [np.arccos(np.clip((np.trace(Rmean.T @ M[m]['R']) - 1) / 2, -1, 1)) for m in goodm]
    pr(f"   RMS angle of the modules from the mean orientation: {np.sqrt(np.mean(np.square(spread)))*1000:.3f} mrad")
    pr(f"   circle RMS distance from the global XY plane through the centroid: "
       f"{np.sqrt((((P-cen)@n)**2).mean())*1000:.1f} um")

    # ---------------- Step 3 ----------------
    pr("\nSTEP 3 - results in the global mean system (mm, angles in mrad)")
    pr("   module  status   centre X    centre Y    centre Z   rotZ     tiltX    tiltY")
    for m in mods:
        d = M[m]
        Rg = G @ d['R']                       # local axes in global frame (columns)
        c = to_g(np.mean([d['circ'][k] for k in CIRCLES], 0))
        rotz = np.arctan2(Rg[1, 0], Rg[0, 0])
        tiltx = np.arctan2(Rg[1, 2], Rg[2, 2])   # rotation about global X
        tilty = np.arctan2(-Rg[0, 2], Rg[2, 2])  # rotation about global Y
        d['g'] = {k: to_g(p) for k, p in d['circ'].items()}
        pr(f"   {m:6s}  {'OK  ' if d['good'] else 'FLAG'}  {c[0]:10.4f}  {c[1]:10.4f}  {c[2]:9.4f}"
           f"  {rotz*1000:7.3f}  {tiltx*1000:7.3f}  {tilty*1000:7.3f}")
    pr("\n   Circle positions:")
    pr("   module  circle         X          Y          Z")
    for m in mods:
        for k in CIRCLES:
            p = M[m]['g'][k]
            pr(f"   {m:6s}  {k:9s} {p[0]:10.4f} {p[1]:10.4f} {p[2]:9.4f}")

    # ---------------- Step 4 ----------------
    # Superimpose the modules by X translations only. Least squares over all
    # circles: the best shift of a module is the mean X of its 4 circles
    # (defined up to a common constant, fixed by this choice). The reference
    # rectangle is the average of the shifted circles of all modules.
    shift = {m: np.mean([M[m]['g'][k][0] for k in CIRCLES]) for m in mods}
    ref = {k: np.mean([M[m]['g'][k] - [shift[m], 0, 0] for m in mods], 0) for k in CIRCLES}
    pr("\nSTEP 4 - superposition of the modules by X translations (mm, residuals um)")
    pr("   X translation of each module = mean X of its 4 circles")
    pr("   module  status   X translation   step from previous module")
    prev = None
    for m in mods:
        if prev is None:
            step = ''
        else:
            step = f"{shift[m] - shift[prev]:14.4f}   (from module {prev})"
            if int(m) - int(prev) != 1:
                step += "  <- spans a skipped/missing module"
        pr(f"   {m:6s}  {'OK  ' if M[m]['good'] else 'FLAG'}  {shift[m]:12.4f}   {step}")
        prev = m
    pr("\n   Reference rectangle (average of the shifted circles of all modules):")
    for k in CIRCLES:
        p = ref[k]; pr(f"   {k:9s} {p[0]:10.4f} {p[1]:10.4f} {p[2]:9.4f}")
    pr("\n   Residuals after the X translation (shifted circle - reference), um:")
    pr("   module  circle        dX       dY       dZ")
    allr = []
    for m in mods:
        rr = []
        for k in CIRCLES:
            d = (M[m]['g'][k] - [shift[m], 0, 0] - ref[k]) * 1000
            rr.append(d); allr.append(d)
            pr(f"   {m:6s}  {k:9s} {d[0]:8.1f} {d[1]:8.1f} {d[2]:8.1f}")
        rr = np.array(rr)
        pr(f"   {m:6s}  RMS       {np.sqrt((rr[:,0]**2).mean()):8.1f} {np.sqrt((rr[:,1]**2).mean()):8.1f}"
           f" {np.sqrt((rr[:,2]**2).mean()):8.1f}")
    allr = np.array(allr)
    pr(f"   all     RMS       {np.sqrt((allr[:,0]**2).mean()):8.1f} {np.sqrt((allr[:,1]**2).mean()):8.1f}"
       f" {np.sqrt((allr[:,2]**2).mean()):8.1f}")

    pr(f"\n   SUMMARY - residuals of all {len(allr)} circles after the X translation (um)")
    pr("                 MIN       MAX       RMS")
    for j, lab in enumerate(('dX', 'dY', 'dZ')):
        v = allr[:, j]
        pr(f"   {lab}      {v.min():9.1f} {v.max():9.1f} {np.sqrt((v**2).mean()):9.1f}")

    text = "\n".join(out) + "\n"
    print(text)
    open(name, 'w').write(text)
    print(f"Report written to {name}")


def code_version():
    """git commit of this script's repository, with a warning for local changes."""
    d = os.path.dirname(os.path.realpath(__file__))
    try:
        h = subprocess.run(['git', '-C', d, 'rev-parse', '--short', 'HEAD'],
                           capture_output=True, text=True, timeout=5).stdout.strip()
        dirty = subprocess.run(['git', '-C', d, 'status', '--porcelain', '--untracked-files=no'],
                               capture_output=True, text=True, timeout=5).stdout.strip()
    except Exception:
        return 'unknown (git not available)'
    if not h:
        return 'unknown (not a git repository)'
    return h + ('  (WARNING: uncommitted changes in the code)' if dirty else '')


if __name__ == '__main__':
    main()
