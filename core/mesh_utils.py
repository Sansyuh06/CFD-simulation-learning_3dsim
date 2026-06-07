
# ============================================================================
# FILE: core/mesh_utils.py - Mesh processing utilities
# ============================================================================

import trimesh
import numpy as np
import logging

logger = logging.getLogger(__name__)

def repair_mesh(mesh: trimesh.Trimesh) -> trimesh.Trimesh:
    """
    Repair mesh by filling holes, fixing normals, removing degenerate faces.
    
    Args:
        mesh: Input mesh
        
    Returns:
        Repaired mesh
    """
    logger.info("Repairing mesh...")
    
    # Remove degenerate faces (zero area)
    mesh.update_faces(mesh.nondegenerate_faces())
    
    # Remove duplicate faces
    mesh.update_faces(mesh.unique_faces())
    
    # Remove unreferenced vertices
    mesh.remove_unreferenced_vertices()
    
    # Fix normals to be consistent
    mesh.fix_normals()
    
    # Fill small holes if not watertight
    if not mesh.is_watertight:
        logger.warning("Mesh is not watertight, attempting to fill holes")
        try:
            mesh.fill_holes()
        except:
            logger.warning("Could not fill all holes")
    
    logger.info(f"Mesh repaired: watertight={mesh.is_watertight}")
    
    return mesh


def compute_frontal_area(mesh: trimesh.Trimesh, flow_dir: np.ndarray) -> float:
    """
    Compute frontal area (projected area perpendicular to flow direction).
    
    Algorithm: For each triangle, compute projected area = area * max(0, dot(normal, -flow))
    Only count faces facing the flow (negative dot product).
    
    Args:
        mesh: Input mesh
        flow_dir: Flow direction vector (will be normalized)
        
    Returns:
        Frontal area in m²
    """
    flow_dir = flow_dir / np.linalg.norm(flow_dir)
    
    # Get face normals and areas
    face_normals = mesh.face_normals
    face_areas = mesh.area_faces
    
    # Compute dot product: negative because we want faces opposing flow
    cos_angles = -np.dot(face_normals, flow_dir)
    
    # Only positive projections (faces facing flow)
    positive_projections = np.maximum(cos_angles, 0.0)
    
    # Sum projected areas
    frontal_area = np.sum(face_areas * positive_projections)
    
    logger.info(f"Computed frontal area: {frontal_area:.4f} m²")
    
    return frontal_area


def compute_surface_area(mesh: trimesh.Trimesh) -> float:
    """Compute total surface area of mesh."""
    return mesh.area


def compute_bounding_box(mesh: trimesh.Trimesh) -> tuple:
    """
    Compute axis-aligned bounding box.
    
    Returns:
        (min_point, max_point) as numpy arrays
    """
    return mesh.bounds[0], mesh.bounds[1]


def compute_sphericity(mesh: trimesh.Trimesh) -> float:
    """
    Compute sphericity: ψ = (π^(1/3) * (6V)^(2/3)) / A
    
    Sphericity = 1 for perfect sphere, lower for other shapes.
    
    Args:
        mesh: Input mesh
        
    Returns:
        Sphericity value (0 to 1)
    """
    volume = abs(mesh.volume)  # abs in case normals are inconsistent
    area = mesh.area
    
    if area == 0 or volume == 0:
        return 0.0
    
    sphericity = (np.pi ** (1/3)) * ((6 * volume) ** (2/3)) / area
    
    # Clamp to [0, 1] (sphere = 1)
    sphericity = min(sphericity, 1.0)
    
    logger.info(f"Computed sphericity: {sphericity:.4f}")
    
    return sphericity


def sample_surface_normals(mesh: trimesh.Trimesh, N: int = 5000) -> tuple:
    """
    Uniformly sample points on mesh surface with their normals.
    
    Sampling is weighted by triangle area.
    
    Args:
        mesh: Input mesh
        N: Number of samples
        
    Returns:
        (points, normals) - arrays of shape (N, 3)
    """
    # Sample points uniformly on surface (weighted by area)
    points, face_indices = trimesh.sample.sample_surface(mesh, N)
    
    # Get normals at those faces
    normals = mesh.face_normals[face_indices]
    
    return points, normals