#!/usr/bin/env python3
"""
make_examples.py - synthetic test data for fiducial_fit.py, with known answers.

Uses the real nominal table (constant NOMINAL in fiducial_fit.py) and writes
into the examples/ folder next to this script:
  L1TOP_example.txt           3 modules, top face, new CMM convention
  L1BOT_example.txt           4 modules, bottom face, new CMM convention
  L1TOP_reversed_example.txt  top face measured with the plank reversed: must STOP

The modules are placed in the global frame with known deviations (devT, devB
below), then put on the CMM with a small arbitrary misalignment. Corner names
are module-local; the default fiducials are LL01, LR03, UR03, UL01. Run, e.g.:
  fiducial_fit examples/L1TOP_example.txt
Expected (step 3): TOP rotZ = +1, -1, 0 mrad, centre Y = 0, +10, -10 um;
                   BOT rotZ = +1, 0, -1, 0 mrad, centre Y = -5, +15, -5, -5 um;
                   substitutes UR05 (TOP module 2) and LL06 (BOT module 3).
"""
import os, sys, importlib.util
import numpy as np
HERE = os.path.dirname(os.path.realpath(__file__))
OUT = os.path.join(HERE, 'examples')
os.makedirs(OUT, exist_ok=True)
spec = importlib.util.spec_from_file_location('ff', os.path.join(HERE, 'fiducial_fit.py'))
ff = importlib.util.module_from_spec(spec); spec.loader.exec_module(ff)
nom = ff.read_table(os.path.expanduser(ff.NOMINAL))
corner = ['LL', 'LR', 'UR', 'UL']
DEFAULT = {'LL': 1, 'LR': 3, 'UR': 3, 'UL': 1}     # outermost symmetric fiducials

def Rxyz(a, b, c):  # small rotations about x, y, z (rad)
    Rx = np.array([[1,0,0],[0,np.cos(a),-np.sin(a)],[0,np.sin(a),np.cos(a)]])
    Ry = np.array([[np.cos(b),0,np.sin(b)],[0,1,0],[-np.sin(b),0,np.cos(b)]])
    Rz = np.array([[np.cos(c),-np.sin(c),0],[np.sin(c),np.cos(c),0],[0,0,1]])
    return Rz @ Ry @ Rx

F = {'TOP': np.eye(3), 'BOT': np.diag([1., -1, -1])}   # local -> global, per face
def make(name, face, nmod, dev, extra=np.eye(3), subs=None):
    lines = ["Header text,from template", "Name,X,Y,Z"]
    cmm = Rxyz(0.0005, -0.0003, 0.002)         # arbitrary small CMM alignment
    for m in range(1, nmod + 1):
        a, b, c, dx, dy, dz = dev[m - 1]
        Rd = Rxyz(a, b, c)
        cen_local = np.mean([nom[f"{g}circle"] for g in corner], axis=0)
        cpos = np.array([(m - 1) * 85.9 + dx, dy, 2.5 + dz])
        for g in corner:
            lab = f"{g}{(subs or {}).get((m, g), DEFAULT[g]):02d}"
            q = nom[lab] - cen_local
            p = extra @ (cmm @ (Rd @ F[face] @ q + cpos)) + np.array([100, 50, 0])
            lines.append(f"{g}{m},{p[0]:.4f},{p[1]:.4f},{p[2]:.4f}")
    open(os.path.join(OUT, name), 'w').write("\n".join(lines) + "\n")

# known deviations per module: (rotX, rotY, rotZ in rad, dX, dY, dZ in mm), in the GLOBAL convention
devT = [(0, 0, 0.001, 0, 0, 0), (0, 0, -0.001, 0, 0.010, 0), (0.0, 0, 0, 0, -0.010, 0)]
devB = [(0, 0, 0.001, 0, 0, 0), (0, 0, 0, 0, 0.020, 0), (0, 0, -0.001, 0, 0, 0), (0, 0, 0, 0, 0, 0)]
make('L1TOP_example.txt', 'TOP', 3, devT, subs={(2, 'UR'): 5})
make('L1BOT_example.txt', 'BOT', 4, devB, subs={(3, 'LL'): 6})
# must STOP: TOP measured with the cooling tubes on the right (plank reversed)
make('L1TOP_reversed_example.txt', 'TOP', 3, devT, extra=np.diag([-1., -1, 1]))
print(f"Examples written to {OUT}")
