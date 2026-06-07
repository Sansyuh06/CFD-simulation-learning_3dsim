# ============================================================================
# FILE: core/io.py - Model import/export
# ============================================================================

import trimesh
import numpy as np
from pathlib import Path
import logging

logger = logging.getLogger(__name__)

def load_model(path: str) -> trimesh.Trimesh:
    """
    Load a 3D model from various formats and convert to triangular mesh.
    
    Supported formats: .stl, .obj, .glb, .gltf, .fbx
    
    Args:
        path: Path to the model file
        
    Returns:
        trimesh.Trimesh: Loaded and normalized mesh
        
    Raises:
        ValueError: If file format unsupported or mesh invalid
        FileNotFoundError: If file doesn't exist
    """
    path_obj = Path(path)
    
    if not path_obj.exists():
        raise FileNotFoundError(f"Model file not found: {path}")
    
    ext = path_obj.suffix.lower()
    logger.info(f"Loading model: {path} (format: {ext})")
    
    try:
        # Load mesh using trimesh (supports most formats)
        mesh = trimesh.load(path, force='mesh')
        
        # Convert to Trimesh if it's a Scene
        if isinstance(mesh, trimesh.Scene):
            # Merge all geometries in the scene
            meshes = [geom for geom in mesh.geometry.values() 
                     if isinstance(geom, trimesh.Trimesh)]
            if not meshes:
                raise ValueError("No valid meshes found in scene")
            mesh = trimesh.util.concatenate(meshes)
        
        if not isinstance(mesh, trimesh.Trimesh):
            raise ValueError(f"Loaded geometry is not a triangular mesh: {type(mesh)}")
        
        # Normalize units - assume input is in meters or scale to reasonable size
        # Target characteristic length around 1-10 meters
        bounds = mesh.bounds
        size = np.linalg.norm(bounds[1] - bounds[0])
        
        if size < 0.01:  # Too small, likely mm
            logger.info(f"Scaling mesh up (size={size:.4f}m)")
            mesh.apply_scale(1000.0)
        elif size > 1000:  # Too large
            logger.info(f"Scaling mesh down (size={size:.4f}m)")
            mesh.apply_scale(0.001)
        
        logger.info(f"Loaded mesh: {len(mesh.vertices)} vertices, {len(mesh.faces)} faces")
        
        return mesh
        
    except Exception as e:
        logger.error(f"Failed to load model: {e}")
        raise ValueError(f"Could not load model: {e}")


def export_stl(mesh: trimesh.Trimesh, path: str):
    """
    Export mesh to STL format.
    
    Args:
        mesh: Mesh to export
        path: Output file path
    """
    logger.info(f"Exporting mesh to: {path}")
    mesh.export(path)






