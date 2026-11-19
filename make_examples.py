#!/usr/bin/env python3
"""
make_examples.py - synthetic test data for fiducial_fit.py, with known answers.

Writes into the examples/ folder next to this script:
  nominal_synthetic.txt       a simple nominal table (NOT the real PS sensor table)
  L1TOP_example.txt           3 modules, top face, new CMM convention
  L1BOT_example.txt           4 modules, bottom face, new CMM convention
  L1TOP_reversed_example.txt  top face measured with the plank reversed: must STOP

The modules are placed in the global frame with known deviations (devT, devB
below), then put on the CMM with a small arbitrary misalignment. Corner names
are module-local. Run, for example:
  fiducial_fit examples/L1TOP_example.txt --nominal examples/nominal_synthetic.txt
Expected (step 3): TOP rotZ = +1, -1, 0 mrad, centre Y = 0, +10, -10 um;
                   BOT rotZ = +1, 0, -1, 0 mrad, centre Y = -5, +15, -5, -5 um;
                   substitutes UR05 (TOP module 2) and LL06 (BOT module 3).
"""
import os
OUT = os.path.join(os.path.dirname(os.path.realpath(__file__)), 'examples')
os.makedirs(OUT, exist_ok=True)
import numpy as np, sys
w, h = 35.03, 97.8
corner = {'LL': (0, 0, 1, 1), 'LR': (w, 0, -1, 1), 'UR': (w, h, -1, -1), 'UL': (0, h, 1, -1)}
N = {'LL': 16, 'LR': 18, 'UR': 18, 'UL': 16}
nom = {}
for g, (x, y, sx, sy) in corner.items():
    for k in range(1, N[g] + 1):
        i, j = (k - 1) % 4, (k - 1) // 4
        nom[f"{g}{k:02d}"] = np.array([x + sx * i * 1.0, y + sy * j * 1.0, 0.0])
    nom[f"{g}circle"] = np.array([x + sx * 2.5, y + sy * 2.5, 0.0])
with open(os.path.join(OUT, 'nominal_synthetic.txt'), 'w') as f:
    for k, v in nom.items(): f.write(f"{k},{v[0]:.4f},{v[1]:.4f},{v[2]:.4f}\n")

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
        cen_local = np.array([w / 2, h / 2, 0])
        cpos = np.array([(m - 1) * 85.9 + dx, dy, 2.5 + dz])
        for g in corner:
            lab = f"{g}{(subs or {}).get((m,g),1):02d}"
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
