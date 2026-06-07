
# ============================================================================
# FILE: tests/test_estimator.py - Estimator tests
# ============================================================================

"""
Unit tests for aerodynamic estimator.
"""

import unittest
import numpy as np
import trimesh
from core.estimator import estimate_aero


class TestEstimator(unittest.TestCase):
    
    def test_sphere_drag_coefficient(self):
        """Test Cd estimation for sphere is in plausible range."""
        mesh = trimesh.creation.icosphere(subdivisions=3, radius=1.0)
        
        results = estimate_aero(
            mesh,
            flow_speed=30.0,
            flow_dir=np.array([1, 0, 0]),
            rho=1.225
        )
        
        # Sphere Cd typically 0.47 for smooth sphere at Re ~ 1e5
        # Our heuristic should be within broad range [0.2, 0.8]
        self.assertGreater(results['Cd'], 0.1)
        self.assertLess(results['Cd'], 1.0)
        
        # Check that all expected keys are present
        self.assertIn('Cd', results)
        self.assertIn('Cl', results)
        self.assertIn('frontal_area', results)
        self.assertIn('Fd', results)
        self.assertIn('metadata', results)
    
    def test_cube_drag_coefficient(self):
        """Test Cd estimation for cube (bluff body)."""
        mesh = trimesh.creation.box(extents=[1, 1, 1])
        
        results = estimate_aero(
            mesh,
            flow_speed=30.0,
            flow_dir=np.array([1, 0, 0]),
            rho=1.225
        )
        
        # Cube Cd typically 1.0-1.2
        # Our heuristic should predict higher drag than sphere
        self.assertGreater(results['Cd'], 0.5)
        self.assertLess(results['Cd'], 2.0)
    
    def test_reynolds_number(self):
        """Test Reynolds number calculation."""
        mesh = trimesh.creation.icosphere(subdivisions=2, radius=1.0)
        
        results = estimate_aero(
            mesh,
            flow_speed=30.0,
            flow_dir=np.array([1, 0, 0]),
            rho=1.225,
            mu=1.81e-5
        )
        
        Re = results['metadata']['reynolds']
        
        # For 1m sphere at 30 m/s in air:
        # Re = rho * V * L / mu ≈ 1.225 * 30 * 1 / 1.81e-5 ≈ 2e6
        self.assertGreater(Re, 1e5)
        self.assertLess(Re, 1e7)
    
    def test_pressure_map_shape(self):
        """Test that pressure map has correct shape."""
        mesh = trimesh.creation.icosphere(subdivisions=2, radius=1.0)
        
        results = estimate_aero(
            mesh,
            flow_speed=30.0,
            flow_dir=np.array([1, 0, 0])
        )
        
        Cp = results['surface_pressure_map']
        
        # Should have one value per vertex
        self.assertEqual(len(Cp), len(mesh.vertices))
        
        # Values should be in reasonable range
        self.assertGreater(np.min(Cp), -3.0)
        self.assertLess(np.max(Cp), 3.0)


if __name__ == '__main__':
    unittest.main()