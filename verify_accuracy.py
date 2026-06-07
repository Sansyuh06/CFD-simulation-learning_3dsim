
import numpy as np
import trimesh
import logging
from core.estimator import estimate_aero

# Setup logging
logging.basicConfig(level=logging.INFO)

def create_sphere(radius=1.0, subdivisions=3):
    return trimesh.creation.icosphere(subdivisions=subdivisions, radius=radius)

def verify_sphere_flow():
    print("Creating sphere mesh...")
    mesh = create_sphere(subdivisions=3) # ~1280 faces
    
    flow_speed = 100.0
    flow_dir = np.array([1.0, 0.0, 0.0])
    
    print("Running aerodynamic estimation...")
    results = estimate_aero(mesh, flow_speed, flow_dir)
    
    Cp = results['surface_pressure_map']
    
    # Theoretical Cp for sphere: 1 - 4 * sin^2(theta)
    # theta is angle from stagnation point (0 at nose, 90 at equator)
    # cos(theta) = dot(normal, flow_dir)
    # sin^2(theta) = 1 - cos^2(theta)
    # Cp_theoretical = 1 - 4 * (1 - cos^2(theta)) = 1 - 4 + 4*cos^2(theta) = 4*cos^2(theta) - 3
    
    vertex_normals = mesh.vertex_normals
    cos_theta = np.dot(vertex_normals, flow_dir)
    Cp_theoretical = 1.0 - 2.25 * (1.0 - cos_theta**2) # Potential flow is 1 - 2.25 sin^2 theta for sphere? 
    # Wait, potential flow over sphere: V_theta = 1.5 * V_inf * sin(theta)
    # Cp = 1 - (V/V_inf)^2 = 1 - 2.25 * sin^2(theta)
    # Cp = 1 - 2.25 * (1 - cos^2(theta)) = 1 - 2.25 + 2.25 * cos^2(theta) = 2.25 * cos^2(theta) - 1.25
    
    Cp_theoretical = 2.25 * cos_theta**2 - 1.25
    
    # Compare
    error = np.abs(Cp - Cp_theoretical)
    mae = np.mean(error)
    rmse = np.sqrt(np.mean(error**2))
    
    with open("verification_results.txt", "w") as f:
        f.write(f"Mean Absolute Error (Cp): {mae:.4f}\n")
        f.write(f"RMSE (Cp): {rmse:.4f}\n")
        f.write(f"Min Cp (Solver): {Cp.min():.4f} (Theory: -1.25)\n")
        f.write(f"Max Cp (Solver): {Cp.max():.4f} (Theory: 1.0)\n")
        
        if mae < 0.3:
            f.write("SUCCESS: Solver accuracy is within acceptable limits for a panel method.\n")
        else:
            f.write("WARNING: Solver accuracy deviation is high. Check mesh resolution or formulation.\n")
            
    print("Verification complete. Results written to verification_results.txt")

if __name__ == "__main__":
    verify_sphere_flow()
