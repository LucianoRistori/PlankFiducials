#!/usr/bin/env python3
"""
make_symmetric_table.py - keep only the fiducials that are symmetric under a
180-degree rotation of the sensor about its normal (local Z).

Usage:  make_symmetric_table.py NOMINAL_TABLE [OUTPUT_FILE] [--tol UM]

Why: on some modules the sensor is mounted rotated by 180 degrees. If only
symmetric fiducials are used, a rotated sensor looks exactly like a normal one,
so neither the CMM routine nor the analysis needs to know which sensors are
rotated. See README, "Sensors rotated by 180 degrees".

Rule: a fiducial is kept if, after a 180-degree rotation about the centre of
the 4 corner circles, it falls within TOL (default 2 um) of another fiducial of
the table. The circles are always kept (the program checks that they are
symmetric too). Excluded are the extra fiducials at the end of the 18-long
rows (no partner) and the off-grid fiducials whose partner is on the grid.

Output: same format as the input (Label, X, Y, Z), with comment lines (#) at
the top giving the source table, the tolerance and the excluded fiducials.
Default output: <input>_symmetric.txt next to the input. The input is not
modified.
"""
import sys, os, datetime
import numpy as np


def main():
    args = sys.argv[1:]
    tol = 0.002
    if '--tol' in args:
        i = args.index('--tol'); tol = float(args[i + 1]) / 1000; del args[i:i + 2]
    if len(args) not in (1, 2):
        sys.exit("usage: make_symmetric_table NOMINAL_TABLE [OUTPUT_FILE] [--tol UM]")
    src = os.path.abspath(os.path.expanduser(args[0]))
    out = (os.path.abspath(args[1]) if len(args) == 2
           else os.path.splitext(src)[0] + '_symmetric.txt')
    if os.path.exists(out):
        sys.exit(f"Output exists, not overwritten: {out}")
    lines, d = [], {}
    for line in open(src):
        p = [s.strip() for s in line.split(',')]
        if len(p) >= 4 and not line.lstrip().startswith('#'):
            try:
                d[p[0]] = np.array([float(v) for v in p[1:4]]); lines.append((p[0], line.rstrip('\n')))
            except ValueError:
                pass
    circ = [k for k in d if k.endswith('circle')]
    if len(circ) != 4:
        sys.exit(f"Expected 4 circles, found {len(circ)}")
    c = np.mean([d[k][:2] for k in circ], 0)
    fid = [k for k in d if k not in circ]
    P = np.array([d[k][:2] for k in fid])

    def partner(xy, pool, names):
        dd = np.linalg.norm(pool - (2 * c - xy), axis=1)
        j = dd.argmin()
        return names[j], dd[j]

    cpool = np.array([d[k][:2] for k in circ])
    for k in circ:
        n, dist = partner(d[k][:2], cpool, circ)
        if dist > tol:
            sys.exit(f"Circles not symmetric: {k} -> {n} off by {dist*1000:.1f} um")
    keep, drop = [], []
    for k in fid:
        n, dist = partner(d[k][:2], P, fid)
        (keep if dist <= tol else drop).append((k, n, dist))
    keepset = {k for k, _, _ in keep}

    hdr = [f"# Symmetric subset of {os.path.basename(src)}",
           f"# made by make_symmetric_table.py on {datetime.datetime.now():%Y-%m-%d %H:%M}",
           f"# rule: kept if its 180-degree partner (about the circle centre "
           f"{c[0]:.4f}, {c[1]:.4f}) is within {tol*1000:.1f} um of a fiducial",
           f"# kept {len(keep)} of {len(fid)} fiducials; circles always kept",
           "# excluded (nearest after rotation, distance um): "
           + ', '.join(f"{k}({n},{dist*1000:.0f})" for k, n, dist in drop)]
    with open(out, 'w') as f:
        f.write("\n".join(hdr) + "\n")
        for k, line in lines:
            if k in circ or k in keepset:
                f.write(line + "\n")
    print("\n".join(hdr))
    for g in ('LL', 'LR', 'UR', 'UL'):
        ks = sorted(k for k in keepset if k.startswith(g))
        print(f"{g}: {len(ks):2d} kept  {' '.join(ks)}")
    print(f"Written: {out}")


if __name__ == '__main__':
    main()
