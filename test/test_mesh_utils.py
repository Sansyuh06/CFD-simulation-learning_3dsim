

# ============================================================================
# FILE: tests/test_mesh_utils.py - Unit tests
# ============================================================================

"""
Unit tests for mesh utilities.
"""

import unittest
import numpy as np
import trimesh
from core.mesh_utils import (
    compute_frontal_area,
    compute_sphericity,
    compute_bounding_box
)


class TestMeshUtils(unittest.TestCase):
    
    def test_frontal_area_cube(self):
        """Test frontal area of a cube facing flow."""
        # Create 1m x 1m x 1m cube
        mesh = trimesh.creation.box(extents=[1, 1, 1])
        
        # Flow in +X direction
        flow_dir = np.array([1, 0, 0])
        
        # Expected frontal area = 1 m² (1m x 1m face)
        area = compute_frontal_area(mesh, flow_dir)
        
        # Allow 5% tolerance
        self.assertAlmostEqual(area, 1.0, delta=0.05)
    
    def test_frontal_area_sphere(self):
        """Test frontal area of a sphere."""
        # Create sphere with radius 1m
        mesh = trimesh.creation.icosphere(subdivisions=3, radius=1.0)
        
        flow_dir = np.array([1, 0, 0])
        
        # Expected frontal area = π * r² ≈ 3.14159
        area = compute_frontal_area(mesh, flow_dir)
        expected = np.pi * 1.0**2
        
        # Allow 10% tolerance due to discretization
        self.assertAlmostEqual(area, expected, delta=0.3)
    
    def test_sphericity_sphere(self):
        """Test that sphere has sphericity near 1.0."""
        mesh = trimesh.creation.icosphere(subdivisions=3, radius=1.0)
        psi = compute_sphericity(mesh)
        
        # Sphere should have sphericity very close to 1
        self.assertGreater(psi, 0.95)
        self.assertLessEqual(psi, 1.0)
    
    def test_sphericity_cube(self):
        """Test that cube has lower sphericity than sphere."""
        mesh = trimesh.creation.box(extents=[1, 1, 1])
        psi = compute_sphericity(mesh)
        
        # Cube should have sphericity less than sphere
        self.assertLess(psi, 0.9)
        self.assertGreater(psi, 0.5)
    
    def test_bounding_box(self):
        """Test bounding box computation."""
        mesh = trimesh.creation.box(extents=[2, 3, 4])
        bbox_min, bbox_max = compute_bounding_box(mesh)
        
        dims = bbox_max - bbox_min
        
        self.assertAlmostEqual(dims[0], 2.0, delta=0.01)
        self.assertAlmostEqual(dims[1], 3.0, delta=0.01)
        self.assertAlmostEqual(dims[2], 4.0, delta=0.01)

    def test_surface_area(self):
        """Test surface area calculation for a known shape (cube)."""
        mesh = trimesh.creation.box(extents=[1, 2, 3])
        # Surface area of a rectangular box: 2*(ab + bc + ca)
        expected = 2 * (1*2 + 2*3 + 3*1)
        area = compute_surface_area(mesh)
        self.assertAlmostEqual(area, expected, delta=0.1)

    def test_sample_surface_normals(self):
        """Ensure sampling returns correct number of points and normals shape."""
        mesh = trimesh.creation.icosphere(subdivisions=2, radius=1.0)
        points, normals = sample_surface_normals(mesh, N=500)
        self.assertEqual(points.shape, (500, 3))
        self.assertEqual(normals.shape, (500, 3))
        # Normals should be unit vectors (approximately)
        norms = np.linalg.norm(normals, axis=1)
        self.assertTrue(np.allclose(norms, 1.0, atol=1e-2))

    def test_repair_mesh(self):
        """Test that repair_mesh returns a watertight mesh for a simple open mesh."""
        # Create a mesh with a missing face (open box)
        mesh = trimesh.creation.box(extents=[1, 1, 1])
        # Remove one face to make it non-watertight
        mesh.update_faces(np.arange(len(mesh.faces)-1))
        self.assertFalse(mesh.is_watertight)
        repaired = repair_mesh(mesh)
        self.assertTrue(repaired.is_watertight)
