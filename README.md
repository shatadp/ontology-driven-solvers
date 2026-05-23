\# bracket-3d



Parametric 3D clearance study of an L-bracket and a hydraulic line, using

CadQuery / OpenCASCADE. Computes exact B-rep clearance, mass properties,

simulates an ECN design change, and generates an interactive HTML 3D viewer.



\## Setup

&#x20;   python -m venv .venv

&#x20;   .venv\\Scripts\\Activate.ps1

&#x20;   pip install cadquery



\## Run

&#x20;   python bracket\_3d.py      # geometry engine + STEP export

&#x20;   python view\_3d.py         # generates bracket\_view.html

