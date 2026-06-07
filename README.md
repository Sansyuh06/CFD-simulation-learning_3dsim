# AeroSnap - 3D Aerodynamic Simulator & CFD Estimator

AeroSnap is an interactive, real-time 3D aerodynamic estimation tool designed to bridge the gap between high-fidelity, slow Computational Fluid Dynamics (CFD) solvers (such as OpenFOAM or ANSYS Fluent) and rapid conceptual design. By combining potential flow theory, boundary layer equations, compressibility corrections, and empirical drag breakdowns, AeroSnap estimates aerodynamic forces ($C_d$, $C_l$, forces in Newtons) and maps surface pressure distribution ($C_p$) directly onto 3D models (STL, OBJ, GLTF) in milliseconds.

---

## 1. Problem Statement
In traditional aerodynamic engineering (automotive, aerospace, drone design):
- **High Computational Latency**: Standard Navier-Stokes CFD solvers are computationally expensive. Setting up meshes, setting boundary conditions, and running simulations takes hours or days.
- **Workflow Bottlenecks**: Design iterations are slow. A designer making a small tweak to an airfoil, vehicle spoiler, or fuselage must wait for hours to get feedback on whether drag increased or lift decreased.
- **Set Up Complexity**: Industrial CFD tools have a steep learning curve, requiring expertise in volume meshing, inflation layers, turbulence modeling ($k-\omega$ SST, $k-\epsilon$), and solver convergence criteria.
- **Missing Intermediate Step**: There is no lightweight, interactive environment where students, hobbyists, or engineers can drop a 3D model, rotate it, change wind speed, and instantly see pressure gradients and approximate force coefficients.

---

## 2. Solution: AeroSnap
AeroSnap offers an interactive, real-time design loop:
- **Instantaneous Estimates**: Runs geometry and flow analysis in under a second using analytical approximations and potential flow solvers instead of solving full Navier-Stokes equations.
- **Interactive 3D Visualizer**: Powered by VTK, users can drag, drop, rotate, and scale their 3D models. The color-mapped surface pressure ($C_p$) updates dynamically based on the model's orientation relative to the wind flow.
- **Force & Heat Coefficient Breakdown**: Estimates skin friction drag, form drag, supersonic wave drag, lift coefficients, Oswald efficiency factor, and convective heat flux.
- **OpenFOAM Pipeline Bridge**: Includes a built-in skeleton generator to export the repaired geometry directly into a standard OpenFOAM case structure (`0/`, `constant/`, `system/`), making it ready for high-fidelity verification later.

---

## 3. Tech Stack
AeroSnap is built using a modern scientific Python stack:
- **Core Engine & Solver**:
  - `numpy`: Fast vectorized numerical operations for dot products, coordinate projections, and math equations.
  - `scipy`: Spatial indexing (`cKDTree`) for proximity queries, and grid interpolation (`griddata`) for boundary layer analysis.
  - `trimesh`: 3D mesh processing, normal computation, volume/area calculations, and mesh repair.
- **User Interface**:
  - `PyQt5`: Responsive control panels, parameters adjustments (wind speed, fluid density), and log consoles running on asynchronous background worker threads (`QThread`) to keep the UI smooth.
- **3D Visualization & Graphics**:
  - `vtk` (Visualization Toolkit): High-performance C++ backend binding for real-time 3D mesh rendering, scalar color-mapping (rainbow gradients for pressure), and vector arrows representing wind direction.
- **Reporting & Data Export**:
  - `reportlab`: Dynamically generates clean, printable PDF reports with aerodynamic results tables.
  - `json`: Structured results storage for downstream analysis or pipeline integration.

---

## 4. How AeroSnap Works (Under the Hood)
AeroSnap replaces full volume-mesh discretization with a boundary-surface analysis pipeline:

```
[ Upload STL/OBJ/GLTF ]
         │
         ▼
[ Mesh Repairing ] ──► Removes degenerate faces, fixes normal consistency, fills holes.
         │
         ▼
[ Geometric Properties ] ──► Calculates projected frontal area, aspect ratio, & sphericity (ψ).
         │
         ▼
[ Potential Flow Approximation ] ──► Solves Cp = f(normal · flow_dir) + local curvature scaling.
         │
         ▼
[ Aero / Boundary Layer Solver ]
   ├── Reynolds & Mach Regimes ──► Prandtl-Glauert compressibility correction & shock detection.
   ├── Boundary Layer Thick. (δ) ──► Establishes Laminar, Transitional, or Turbulent state.
   └── Drag Decomposition ──► Cd = Cd_form + Cd_friction + Cd_wave + Cd_interference + Cd_induced
         │
         ▼
[ Interactive VTK Rendering ] ──► Projects scalar color-coded pressure values on 3D vertices.
```

### Key Mathematical & Physical Modules
1. **Geometric & Mesh Preprocessing**
   - **Frontal Area Projection**: Computes the true cross-sectional area facing the incoming wind vector by summing the projected areas of all front-facing triangles:
     $$\text{Area}_{\text{frontal}} = \sum A_i \cdot \max(0, -\vec{n}_i \cdot \vec{v}_{\text{flow}})$$
   - **Sphericity ($\psi$)**: Measures how closely the shape resembles a sphere to scale base wake drag:
     $$\psi = \frac{\pi^{\frac{1}{3}} (6 V_{\text{mesh}})^{\frac{2}{3}}}{A_{\text{mesh}}}$$

2. **Modified Potential Flow Solver**
   - Estimates surface pressure coefficients ($C_p$) at each vertex based on its surface normal orientation. Stagnation points (facing directly into the flow) reach $C_p = 1.0$, while sides and rear faces experience negative coefficients representing suction and base wake pressures.
   - curvature adjustments penalize high-curvature areas to simulate local flow acceleration and suction peaks.

3. **Boundary Layer & Turbulence Modeling**
   - Determines the local flow state (Laminar, Transitional, Turbulent) by calculating the Reynolds number ($Re$) using characteristic length ($L_c = 4V/A$):
     $$Re = \frac{\rho V L_c}{\mu}$$
   - Calculates local skin-friction coefficients ($C_f$) and boundary layer thickness ($\delta$) to estimate viscous drag.
   - Computes convective heat flux ($q$) using Nusselt number ($Nu$) approximations and the recovery temperature ($T_{\text{recovery}}$) for high-speed flows.

4. **Aerodynamic Drag Breakdown**
   - Rather than providing a single generic drag coefficient, AeroSnap splits drag into components:
     $$C_d = C_{d,\text{form}} + C_{d,\text{friction}} + C_{d,\text{wave}} + C_{d,\text{interference}} + C_{d,\text{induced}}$$
     - **Form Drag**: Computed from base wake pressure and flow separation area.
     - **Friction Drag**: Viscous shear stress integrated over the wetted surface area.
     - **Wave Drag**: Applied at transonic/supersonic speeds ($Ma > 0.8$) to simulate shockwave pressure losses.
     - **Interference Drag**: Penalty based on geometric complexity and joint intersections.
     - **Induced Drag**: Calculated from lift-induced vortices ($C_d \propto C_l^2$).

---

## 5. Impacts
- **Rapid Prototyping**: Drastically speeds up initial design phases. A designer can try 20 different shapes in 5 minutes to find the best aerodynamic starting point before launching a production CFD job.
- **Educational Accessibility**: Complex aerodynamics concepts (e.g., lift/drag forces, stagnation points, boundary layer transitions, compressibility effects) become visible and interactive, making it an excellent learning tool for universities.
- **Sanity Checking**: Detects major design issues (e.g., massive frontal areas, excessive curvature, high wetted area) instantly, reducing failed CFD runs and cloud computing costs.
