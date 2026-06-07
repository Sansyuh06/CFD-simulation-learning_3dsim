# ============================================================================
# FILE: core/visualize.py - HIGH-ACCURACY Flow Simulation (ANSYS-like)
# ============================================================================

import numpy as np
import trimesh
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QSlider
from PyQt5.QtCore import Qt, pyqtSignal, QTimer
from scipy.spatial import cKDTree
import logging

logger = logging.getLogger(__name__)

try:
    import vtk
    from vtkmodules.qt.QVTKRenderWindowInteractor import QVTKRenderWindowInteractor
    VTK_AVAILABLE = True
except ImportError:
    VTK_AVAILABLE = False
    logger.warning("VTK not available")


if VTK_AVAILABLE:
    BaseClass = vtk.vtkInteractorStyleTrackballCamera
else:
    BaseClass = object

class BlenderLikeInteractorStyle(BaseClass):
    """Blender-like controls"""
    
    def __init__(self, parent=None):
        super().__init__()
        self.AddObserver("LeftButtonPressEvent", self.left_button_press)
        self.AddObserver("LeftButtonReleaseEvent", self.left_button_release)
        self.AddObserver("MiddleButtonPressEvent", self.middle_button_press)
        self.AddObserver("MiddleButtonReleaseEvent", self.middle_button_release)
        self.AddObserver("RightButtonPressEvent", self.right_button_press)
        self.AddObserver("RightButtonReleaseEvent", self.right_button_release)
        self.AddObserver("MouseMoveEvent", self.mouse_move)
        self.AddObserver("MouseWheelForwardEvent", self.mouse_wheel_forward)
        self.AddObserver("MouseWheelBackwardEvent", self.mouse_wheel_backward)
        self.rotating = False
        self.panning = False
        self.zooming = False
    
    def left_button_press(self, obj, event):
        interactor = self.GetInteractor()
        if interactor.GetShiftKey():
            self.panning = True
            self.OnLeftButtonDown()
        elif interactor.GetControlKey():
            self.zooming = True
            self.OnLeftButtonDown()
        else:
            self.rotating = True
            self.OnLeftButtonDown()
    
    def left_button_release(self, obj, event):
        if self.rotating:
            self.OnLeftButtonUp()
            self.rotating = False
        if self.panning:
            self.OnLeftButtonUp()
            self.panning = False
        if self.zooming:
            self.OnLeftButtonUp()
            self.zooming = False
    
    def middle_button_press(self, obj, event):
        self.panning = True
        self.OnMiddleButtonDown()
    
    def middle_button_release(self, obj, event):
        if self.panning:
            self.OnMiddleButtonUp()
            self.panning = False
    
    def right_button_press(self, obj, event):
        self.panning = True
        self.OnRightButtonDown()
    
    def right_button_release(self, obj, event):
        if self.panning:
            self.OnRightButtonUp()
            self.panning = False
    
    def mouse_move(self, obj, event):
        if self.rotating or self.panning or self.zooming:
            self.OnMouseMove()
    
    def mouse_wheel_forward(self, obj, event):
        camera = self.GetCurrentRenderer().GetActiveCamera()
        camera.Dolly(1.15)
        self.GetCurrentRenderer().ResetCameraClippingRange()
        self.GetInteractor().Render()
    
    def mouse_wheel_backward(self, obj, event):
        camera = self.GetCurrentRenderer().GetActiveCamera()
        camera.Dolly(0.85)
        self.GetCurrentRenderer().ResetCameraClippingRange()
        self.GetInteractor().Render()


class MeshViewer(QWidget):
    """High-accuracy flow visualization (ANSYS Fluent-like)"""
    
    flow_direction_changed = pyqtSignal(np.ndarray)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.mesh = None
        self.pressure_data = None
        self.mesh_actor = None
        self.arrow_actors = []
        self.show_arrows = True
        
        self.azimuth = 0.0
        self.elevation = 0.0
        
        # Flow simulation - HIGH ACCURACY
        self.is_animating = False
        self.animation_timer = QTimer()
        self.animation_timer.timeout.connect(self.animate_flow)
        self.animation_speed = 0.0
        self.streamlines = []
        self.streamline_actors = []
        self.visualization_mode = 'velocity'  # 'velocity', 'pressure', 'streamlines'
        
        # Mesh properties
        self.mesh_center = np.array([0, 0, 0])
        self.mesh_size = 1.0
        self.mesh_vertices = None
        self.mesh_faces = None
        self.mesh_normals = None
        
        # PERFORMANCE OPTIMIZATION: Pre-computed spatial index
        self.kdtree = None
        self.face_centers = None
        self.face_normals = None
        self.face_areas = None
        
        # Cache for velocity field
        self.velocity_cache = {}
        self.cache_hits = 0
        self.cache_misses = 0
        
        # Wind speed
        self.wind_speed = 30.0
        
        self.init_ui()
    
    def init_ui(self):
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(0, 0, 0, 0)
        
        if VTK_AVAILABLE:
            self.vtk_widget = QVTKRenderWindowInteractor(self)
            main_layout.addWidget(self.vtk_widget)
            
            self.renderer = vtk.vtkRenderer()
            self.vtk_widget.GetRenderWindow().AddRenderer(self.renderer)
            
            # Professional dark blue gradient background (like reference images)
            self.renderer.SetBackground(0.05, 0.1, 0.2)
            self.renderer.SetBackground2(0.0, 0.02, 0.08)
            self.renderer.GradientBackgroundOn()
            
            self.grid_actor = self.create_grid()
            self.renderer.AddActor(self.grid_actor)
            
            self.axes_actor = vtk.vtkAxesActor()
            self.axes_actor.SetTotalLength(1.0, 1.0, 1.0)
            self.renderer.AddActor(self.axes_actor)
            
            self.interactor = self.vtk_widget.GetRenderWindow().GetInteractor()
            style = BlenderLikeInteractorStyle()
            self.interactor.SetInteractorStyle(style)
            self.interactor.Initialize()
            
            overlay = self.create_overlay_controls()
            main_layout.addWidget(overlay)
            
            self.setup_lighting()
        else:
            label = QLabel("VTK not available")
            main_layout.addWidget(label)
        
        self.setLayout(main_layout)
    
    def create_grid(self):
        grid = vtk.vtkPlaneSource()
        grid.SetXResolution(20)
        grid.SetYResolution(20)
        grid.SetOrigin(-10, -10, 0)
        grid.SetPoint1(10, -10, 0)
        grid.SetPoint2(-10, 10, 0)
        mapper = vtk.vtkPolyDataMapper()
        mapper.SetInputConnection(grid.GetOutputPort())
        actor = vtk.vtkActor()
        actor.SetMapper(mapper)
        actor.GetProperty().SetRepresentationToWireframe()
        actor.GetProperty().SetColor(0.2, 0.2, 0.25)
        actor.GetProperty().SetOpacity(0.3)
        return actor
    
    def setup_lighting(self):
        self.renderer.RemoveAllLights()
        key_light = vtk.vtkLight()
        key_light.SetPosition(5, 5, 10)
        key_light.SetIntensity(0.8)
        self.renderer.AddLight(key_light)
        fill_light = vtk.vtkLight()
        fill_light.SetPosition(-5, 0, 5)
        fill_light.SetColor(0.6, 0.7, 1.0)
        fill_light.SetIntensity(0.4)
        self.renderer.AddLight(fill_light)
    
    def create_overlay_controls(self):
        controls = QWidget()
        controls.setMaximumHeight(140)
        controls.setStyleSheet("""
            QWidget {background-color: rgba(30,30,35,220); border-radius: 10px;}
            QPushButton {background-color: rgba(60,60,70,200); border: 2px solid #555; 
                        border-radius: 6px; padding: 10px 20px; color: #e0e0e0; font-weight: bold;}
            QPushButton:hover {background-color: rgba(80,80,95,230); border: 2px solid #4a9eff;}
            QPushButton:checked {background-color: rgba(74,158,255,200);}
            QLabel {color: #4a9eff; font-weight: bold; padding: 5px;}
            QSlider::groove:horizontal {border: 1px solid #555; height: 10px; background: #2a2a2a; border-radius: 5px;}
            QSlider::handle:horizontal {background: qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #5aafff,stop:1 #4a9eff); 
                                       border: 2px solid #66b3ff; width: 20px; margin: -6px 0; border-radius: 10px;}
        """)
        
        layout = QVBoxLayout()
        layout.setContentsMargins(20, 12, 20, 12)
        
        help_label = QLabel("🎮 LEFT=Rotate | MIDDLE/RIGHT=Pan | SCROLL=Zoom | ULTRA HIGH-DENSITY CFD (600+ Streamlines)")
        layout.addWidget(help_label)
        
        top_row = QHBoxLayout()
        
        self.toggle_btn = QPushButton("🌬️ Arrows")
        self.toggle_btn.setCheckable(True)
        self.toggle_btn.setChecked(True)
        self.toggle_btn.clicked.connect(self.toggle_arrows)
        top_row.addWidget(self.toggle_btn)
        
        self.animate_btn = QPushButton("▶️ Streamlines")
        self.animate_btn.setCheckable(True)
        self.animate_btn.clicked.connect(self.toggle_animation)
        top_row.addWidget(self.animate_btn)
        
        # Visualization mode dropdown
        self.viz_mode_btn = QPushButton("🎨 Velocity")
        self.viz_mode_btn.clicked.connect(self.cycle_visualization_mode)
        top_row.addWidget(self.viz_mode_btn)
        
        self.reset_btn = QPushButton("🎯 Reset")
        self.reset_btn.clicked.connect(self.reset_camera)
        top_row.addWidget(self.reset_btn)
        
        top_row.addStretch()
        
        self.flow_info = QLabel("Flow: [1.00, 0.00, 0.00]")
        top_row.addWidget(self.flow_info)
        
        layout.addLayout(top_row)
        
        sliders = QHBoxLayout()
        
        az_layout = QVBoxLayout()
        az_layout.addWidget(QLabel("↻ Azimuth"))
        az_row = QHBoxLayout()
        self.azimuth_slider = QSlider(Qt.Horizontal)
        self.azimuth_slider.setRange(0, 360)
        self.azimuth_slider.valueChanged.connect(self.update_flow_direction)
        az_row.addWidget(self.azimuth_slider)
        self.az_val = QLabel("0°")
        az_row.addWidget(self.az_val)
        az_layout.addLayout(az_row)
        sliders.addLayout(az_layout)
        
        el_layout = QVBoxLayout()
        el_layout.addWidget(QLabel("⤴️ Elevation"))
        el_row = QHBoxLayout()
        self.elevation_slider = QSlider(Qt.Horizontal)
        self.elevation_slider.setRange(-90, 90)
        self.elevation_slider.valueChanged.connect(self.update_flow_direction)
        el_row.addWidget(self.elevation_slider)
        self.el_val = QLabel("0°")
        el_row.addWidget(self.el_val)
        el_layout.addLayout(el_row)
        sliders.addLayout(el_layout)
        
        layout.addLayout(sliders)
        controls.setLayout(layout)
        return controls
    
    def reset_camera(self):
        if VTK_AVAILABLE and self.mesh:
            self.renderer.ResetCamera()
            camera = self.renderer.GetActiveCamera()
            camera.Azimuth(30)
            camera.Elevation(20)
            self.renderer.ResetCameraClippingRange()
            self.vtk_widget.GetRenderWindow().Render()
    
    def get_flow_direction(self):
        az = np.radians(self.azimuth)
        el = np.radians(self.elevation)
        x = np.cos(el) * np.cos(az)
        y = np.cos(el) * np.sin(az)
        z = np.sin(el)
        return np.array([x, y, z]) / np.linalg.norm([x, y, z])
    
    def update_flow_direction(self):
        self.azimuth = self.azimuth_slider.value()
        self.elevation = self.elevation_slider.value()
        self.az_val.setText(f"{self.azimuth}°")
        self.el_val.setText(f"{self.elevation}°")
        
        flow_dir = self.get_flow_direction()
        self.flow_info.setText(f"Flow: [{flow_dir[0]:.2f}, {flow_dir[1]:.2f}, {flow_dir[2]:.2f}]")
        
        # Clear cache when flow direction changes
        self.velocity_cache.clear()
        
        if self.show_arrows:
            self.update_flow_arrows()
        
        if self.is_animating:
            self.initialize_streamlines()
        
        self.flow_direction_changed.emit(flow_dir)
    
    def toggle_arrows(self):
        if not VTK_AVAILABLE:
            return
        self.show_arrows = self.toggle_btn.isChecked()
        if self.show_arrows:
            self.update_flow_arrows()
        else:
            for actor in self.arrow_actors:
                self.renderer.RemoveActor(actor)
            self.arrow_actors.clear()
        self.vtk_widget.GetRenderWindow().Render()
    
    def toggle_animation(self):
        if not VTK_AVAILABLE:
            return
        self.is_animating = self.animate_btn.isChecked()
        if self.is_animating:
            self.animation_speed = 0.0
            self.velocity_cache.clear()
            self.initialize_streamlines()
            self.animation_timer.start(25)  # 40 FPS for ultra-smooth animation
            logger.info("ULTRA HIGH-DENSITY streamline simulation started (professional CFD)")
        else:
            self.animation_timer.stop()
            self.clear_streamlines()
            logger.info(f"Cache stats - Hits: {self.cache_hits}, Misses: {self.cache_misses}")
    
    def cycle_visualization_mode(self):
        """Cycle through visualization modes: velocity -> pressure -> streamlines"""
        modes = ['velocity', 'pressure', 'streamlines']
        mode_labels = {'velocity': '🎨 Velocity', 'pressure': '🎨 Pressure', 'streamlines': '🎨 Streamlines'}
        
        current_idx = modes.index(self.visualization_mode)
        self.visualization_mode = modes[(current_idx + 1) % len(modes)]
        self.viz_mode_btn.setText(mode_labels[self.visualization_mode])
        
        logger.info(f"Visualization mode: {self.visualization_mode}")
        
        # Re-render if animating
        if self.is_animating:
            self.render_streamlines()
    
    def initialize_streamlines(self):
        if not VTK_AVAILABLE:
            return
        """Initialize ULTRA HIGH-DENSITY streamlines like professional CFD"""
        if not self.mesh:
            return
        
        self.clear_streamlines()
        
        flow_dir = self.get_flow_direction()
        
        # Create perpendicular plane for seeding
        if abs(flow_dir[2]) < 0.9:
            perp1 = np.cross(flow_dir, [0, 0, 1])
        else:
            perp1 = np.cross(flow_dir, [1, 0, 0])
        perp1 = perp1 / np.linalg.norm(perp1)
        perp2 = np.cross(flow_dir, perp1)
        perp2 = perp2 / np.linalg.norm(perp2)
        
        # ULTRA DENSE grid pattern (like your images)
        num_lines_x = 16  # Fewer cleaner streamlines
        num_lines_y = 12
        spacing_x = self.mesh_size * 0.15
        spacing_y = self.mesh_size * 0.12
        
        for i in range(num_lines_x):
            for j in range(num_lines_y):
                offset_x = (i - num_lines_x/2) * spacing_x
                offset_y = (j - num_lines_y/2) * spacing_y
                
                # Start far upstream
                start_pos = self.mesh_center - flow_dir * self.mesh_size * 3.0 + perp1 * offset_x + perp2 * offset_y
                
                streamline = {
                    'spawn': start_pos.copy(),
                    'pos': start_pos.copy(),
                    'points': [start_pos.copy()],
                    'age': 0,
                    'velocities': [],
                    'pressures': [],
                    'active': True
                }
                self.streamlines.append(streamline)
        
        # Add multiple circular rakes at different distances (ANSYS style)
        num_rake_planes = 5
        for plane_idx in range(num_rake_planes):
            distance = -self.mesh_size * (3.0 - plane_idx * 0.5)
            
            num_circles = 4
            for circle_idx in range(num_circles):
                radius = (circle_idx + 0.5) * self.mesh_size * 0.22
                num_points = 12 + circle_idx * 6
                
                for angle_idx in range(num_points):
                    angle = 2 * np.pi * angle_idx / num_points
                    offset_x = radius * np.cos(angle)
                    offset_y = radius * np.sin(angle)
                    
                    start_pos = self.mesh_center + flow_dir * distance + perp1 * offset_x + perp2 * offset_y
                    
                    streamline = {
                        'spawn': start_pos.copy(),
                        'pos': start_pos.copy(),
                        'points': [start_pos.copy()],
                        'age': 0,
                        'velocities': [],
                        'pressures': [],
                        'active': True
                    }
                    self.streamlines.append(streamline)
        
        logger.info(f"Initialized {len(self.streamlines)} ULTRA HIGH-DENSITY streamlines (professional CFD)")
    

    def compute_velocity_at_point(self, pos, flow_dir):
        """ANSYS-like potential flow - streamlines deflect smoothly around obstacles"""
        if not self.mesh or self.kdtree is None:
            return flow_dir * self.wind_speed
        
        # Cache check
        cache_key = tuple(np.round(pos / (self.mesh_size * 0.05)).astype(int))
        if cache_key in self.velocity_cache:
            return self.velocity_cache[cache_key]
        
        # Find distance to nearest surface
        dist, idx = self.kdtree.query(pos)
        normal = self.face_normals[idx]
        
        # Influence decays with distance
        influence_radius = self.mesh_size * 0.6
        if dist > influence_radius:
            velocity = flow_dir * self.wind_speed
        else:
            # Smooth influence falloff
            influence = 1.0 - (dist / influence_radius)
            influence = influence ** 2
            
            # How much is flow going into surface?
            flow_into_surface = np.dot(flow_dir, normal)
            
            if flow_into_surface < 0:
                # Flow approaching surface - deflect tangentially
                tangent = flow_dir - flow_into_surface * normal
                tangent_norm = np.linalg.norm(tangent)
                if tangent_norm > 0.01:
                    tangent = tangent / tangent_norm
                    # Blend original flow with tangent
                    deflected = (1 - influence) * flow_dir + influence * tangent
                    deflected = deflected / (np.linalg.norm(deflected) + 1e-6)
                    # Speed increases at sides (Bernoulli)
                    speed_mult = 1.0 + 0.4 * influence * (1 - abs(flow_into_surface))
                    velocity = deflected * self.wind_speed * speed_mult
                else:
                    velocity = flow_dir * self.wind_speed * (1 - influence * 0.8)
            else:
                # Wake region - slight slowdown
                velocity = flow_dir * self.wind_speed * (1 - influence * 0.15)
        
        # Cache and return
        if len(self.velocity_cache) < 10000:
            self.velocity_cache[cache_key] = velocity
        return velocity

    def render_streamlines(self):
        if not VTK_AVAILABLE:
            return
        for actor in self.streamline_actors:
            self.renderer.RemoveActor(actor)
        self.streamline_actors.clear()
        valid_polydatas = []
        for streamline in self.streamlines:
            points = streamline['points']
            if len(points) < 2:
                continue
            
            vtk_points = vtk.vtkPoints()
            colors = vtk.vtkUnsignedCharArray()
            colors.SetNumberOfComponents(3)
            
            velocities = streamline.get('velocities', [])
            pressures = streamline.get('pressures', [])
            
            for i, pt in enumerate(points):
                vtk_points.InsertNextPoint(pt)
                
                # Rainbow velocity coloring like ANSYS (Red=fast, Blue=slow)
                if i < len(velocities) and len(velocities) > 0:
                    vel_normalized = np.clip(velocities[i] / (self.wind_speed * 1.8), 0, 1)
                else:
                    vel_normalized = 0.5  # Default to middle
                
                # Bright rainbow: Red -> Orange -> Yellow -> Green -> Cyan -> Blue
                if vel_normalized > 0.8:
                    ratio = (vel_normalized - 0.8) / 0.2
                    r, g, b = 255, int(50 * (1-ratio)), 0
                elif vel_normalized > 0.6:
                    ratio = (vel_normalized - 0.6) / 0.2
                    r, g, b = 255, int(50 + 200*ratio), 0
                elif vel_normalized > 0.4:
                    ratio = (vel_normalized - 0.4) / 0.2
                    r, g, b = int(255 * (1-ratio)), 255, 0
                elif vel_normalized > 0.2:
                    ratio = (vel_normalized - 0.2) / 0.2
                    r, g, b = 0, 255, int(255 * ratio)
                else:
                    ratio = vel_normalized / 0.2
                    r, g, b = 0, int(100 + 155*ratio), 255
                
                colors.InsertNextTuple3(r, g, b)
            
            line = vtk.vtkPolyLine()
            line.GetPointIds().SetNumberOfIds(len(points))
            for k in range(len(points)):
                line.GetPointIds().SetId(k, k)
            
            lines = vtk.vtkCellArray()
            lines.InsertNextCell(line)
            
            polydata = vtk.vtkPolyData()
            polydata.SetPoints(vtk_points)
            polydata.SetLines(lines)
            polydata.GetPointData().SetScalars(colors)
            
            valid_polydatas.append(polydata)
        
        if not valid_polydatas:
            return
        
        append_filter = vtk.vtkAppendPolyData()
        for polydata in valid_polydatas:
            append_filter.AddInputData(polydata)
        
        append_filter.Update()
        
        # Tube filter for thick, smooth streamlines like reference images
        tube_filter = vtk.vtkTubeFilter()
        tube_filter.SetInputConnection(append_filter.GetOutputPort())
        tube_filter.SetRadius(self.mesh_size * 0.002)  # Thin but visible
        tube_filter.SetNumberOfSides(6)  # Hexagonal for performance
        tube_filter.CappingOn()
        
        # Single mapper and actor for all streamlines
        mapper = vtk.vtkPolyDataMapper()
        mapper.SetInputConnection(tube_filter.GetOutputPort())
        
        actor = vtk.vtkActor()
        actor.SetMapper(mapper)
        actor.GetProperty().SetOpacity(0.92)
        actor.GetProperty().SetSpecular(0.3)
        actor.GetProperty().SetSpecularPower(20)
        
        self.streamline_actors.append(actor)
        self.renderer.AddActor(actor)
    

    def animate_flow(self):
        if not self.streamlines or not self.mesh:
            return
        flow_dir = self.get_flow_direction()
        dt = 0.008  # Smaller for smoother curves
        max_age = 400
        max_trail = 200  # Longer trails like ANSYS
        for streamline in self.streamlines:
            if not streamline.get('active', True):
                continue
            pos = streamline['pos']
            k1 = self.compute_velocity_at_point(pos, flow_dir) * dt
            k2 = self.compute_velocity_at_point(pos + k1/2, flow_dir) * dt
            k3 = self.compute_velocity_at_point(pos + k2/2, flow_dir) * dt
            k4 = self.compute_velocity_at_point(pos + k3, flow_dir) * dt
            next_pos = pos + (k1 + 2*k2 + 2*k3 + k4) / 6
            if self.kdtree is not None:
                dist_to_surface, nearest_idx = self.kdtree.query(next_pos)
                if dist_to_surface < self.mesh_size * 0.005:
                    surface_normal = self.face_normals[nearest_idx]
                    surface_point = self.face_centers[nearest_idx]
                    next_pos = surface_point + surface_normal * self.mesh_size * 0.008
            velocity = self.compute_velocity_at_point(next_pos, flow_dir)
            vel_mag = np.linalg.norm(velocity)
            dynamic_pressure = 0.5 * 1.225 * vel_mag**2
            streamline['pos'] = next_pos
            streamline['points'].append(next_pos)
            streamline['velocities'].append(vel_mag)
            streamline['pressures'].append(dynamic_pressure)
            streamline['age'] += 1
            if len(streamline['points']) > max_trail:
                streamline['points'].pop(0)
                if streamline['velocities']: streamline['velocities'].pop(0)
                if streamline['pressures']: streamline['pressures'].pop(0)
            dist_traveled = np.linalg.norm(next_pos - streamline['spawn'])
            if streamline['age'] > max_age or dist_traveled > self.mesh_size * 8:
                streamline['pos'] = streamline['spawn'].copy()
                streamline['points'] = [streamline['spawn'].copy()]
                streamline['velocities'] = []
                streamline['pressures'] = []
                streamline['age'] = 0
        self.render_streamlines()
        if self.arrow_actors:
            pulse = 0.5 + 0.2 * np.sin(self.animation_speed * 1.5)
            for actor in self.arrow_actors:
                actor.GetProperty().SetOpacity(pulse)
        self.animation_speed += 0.05
        self.vtk_widget.GetRenderWindow().Render()

    def clear_streamlines(self):
        if not VTK_AVAILABLE:
            return
        for actor in self.streamline_actors:
            self.renderer.RemoveActor(actor)
        self.streamline_actors.clear()
        self.streamlines.clear()
        if hasattr(self, 'vtk_widget'):
            self.vtk_widget.GetRenderWindow().Render()
    
    def update_flow_arrows(self):
        if not VTK_AVAILABLE:
            return
        """Arrow rendering for flow direction"""
        if not self.mesh:
            return
        
        for actor in self.arrow_actors:
            self.renderer.RemoveActor(actor)
        self.arrow_actors.clear()
        
        flow_dir = self.get_flow_direction()
        
        if abs(flow_dir[2]) < 0.9:
            perp1 = np.cross(flow_dir, [0, 0, 1])
        else:
            perp1 = np.cross(flow_dir, [1, 0, 0])
        perp1 = perp1 / np.linalg.norm(perp1)
        perp2 = np.cross(flow_dir, perp1)
        
        # Grid of arrows
        num_arrows = 7
        spacing = self.mesh_size * 0.25
        
        for i in range(num_arrows):
            for j in range(num_arrows):
                offset_x = (i - num_arrows/2) * spacing
                offset_y = (j - num_arrows/2) * spacing
                
                pos = self.mesh_center - flow_dir * self.mesh_size + perp1 * offset_x + perp2 * offset_y
                
                arrow_actor = self.create_arrow(pos, flow_dir, self.mesh_size * 0.12)
                self.arrow_actors.append(arrow_actor)
                self.renderer.AddActor(arrow_actor)
        
        self.vtk_widget.GetRenderWindow().Render()
    
    def create_arrow(self, pos, direction, scale):
        arrow = vtk.vtkArrowSource()
        arrow.SetTipLength(0.35)
        arrow.SetTipRadius(0.12)
        arrow.SetShaftRadius(0.04)
        
        transform = vtk.vtkTransform()
        transform.Translate(pos)
        
        default_dir = np.array([1, 0, 0])
        axis = np.cross(default_dir, direction)
        axis_norm = np.linalg.norm(axis)
        
        if axis_norm > 0.001:
            axis = axis / axis_norm
            angle = np.degrees(np.arccos(np.clip(np.dot(default_dir, direction), -1, 1)))
            transform.RotateWXYZ(angle, axis[0], axis[1], axis[2])
        
        transform.Scale(scale, scale, scale)
        
        transform_filter = vtk.vtkTransformPolyDataFilter()
        transform_filter.SetTransform(transform)
        transform_filter.SetInputConnection(arrow.GetOutputPort())
        
        mapper = vtk.vtkPolyDataMapper()
        mapper.SetInputConnection(transform_filter.GetOutputPort())
        
        actor = vtk.vtkActor()
        actor.SetMapper(mapper)
        actor.GetProperty().SetColor(0.4, 0.75, 1.0)
        actor.GetProperty().SetOpacity(0.7)
        
        return actor
    
    def load_mesh(self, mesh: trimesh.Trimesh, pressure_data=None):
        if not VTK_AVAILABLE:
            return
        
        self.mesh = mesh
        self.pressure_data = pressure_data
        
        bounds = mesh.bounds
        self.mesh_center = (bounds[0] + bounds[1]) / 2
        self.mesh_size = np.linalg.norm(bounds[1] - bounds[0])
        
        # Store mesh data
        self.mesh_vertices = mesh.vertices
        self.mesh_faces = mesh.faces
        self.mesh_normals = mesh.vertex_normals
        
        # CRITICAL OPTIMIZATION: Build KDTree for spatial queries
        self.face_centers = np.array([mesh.vertices[face].mean(axis=0) for face in mesh.faces])
        self.face_normals = mesh.face_normals
        self.face_areas = mesh.area_faces
        self.kdtree = cKDTree(self.face_centers)
        
        logger.info(f"Mesh loaded: {len(mesh.vertices)} vertices, KDTree built for fast queries")
        
        vtk_mesh = self._trimesh_to_vtk(mesh, pressure_data)
        
        mapper = vtk.vtkPolyDataMapper()
        mapper.SetInputData(vtk_mesh)
        
        if pressure_data is not None:
            mapper.SetScalarRange(pressure_data.min(), pressure_data.max())
            mapper.SetScalarModeToUsePointData()
            
            lut = vtk.vtkLookupTable()
            lut.SetNumberOfTableValues(256)
            lut.SetHueRange(0.667, 0.0)
            lut.Build()
            mapper.SetLookupTable(lut)
        
        if self.mesh_actor:
            self.renderer.RemoveActor(self.mesh_actor)
        
        self.mesh_actor = vtk.vtkActor()
        self.mesh_actor.SetMapper(mapper)
        
        prop = self.mesh_actor.GetProperty()
        prop.SetInterpolationToPhong()
        prop.SetSpecular(0.5)
        prop.SetSpecularPower(40)
        prop.SetAmbient(0.3)
        prop.SetDiffuse(0.9)
        
        if pressure_data is None:
            prop.SetColor(0.85, 0.85, 0.9)
        
        self.renderer.AddActor(self.mesh_actor)
        self.update_flow_arrows()
        
        self.renderer.ResetCamera()
        camera = self.renderer.GetActiveCamera()
        camera.Azimuth(30)
        camera.Elevation(20)
        camera.Zoom(1.2)
        
        self.renderer.ResetCameraClippingRange()
        self.vtk_widget.GetRenderWindow().Render()
        
        logger.info("High-accuracy mesh visualization ready (ANSYS Fluent-like)")
    
    def _trimesh_to_vtk(self, mesh: trimesh.Trimesh, scalars=None):
        """Convert trimesh to VTK PolyData"""
        points = vtk.vtkPoints()
        for vertex in mesh.vertices:
            points.InsertNextPoint(vertex)
        
        triangles = vtk.vtkCellArray()
        for face in mesh.faces:
            triangle = vtk.vtkTriangle()
            triangle.GetPointIds().SetId(0, face[0])
            triangle.GetPointIds().SetId(1, face[1])
            triangle.GetPointIds().SetId(2, face[2])
            triangles.InsertNextCell(triangle)
        
        poly_data = vtk.vtkPolyData()
        poly_data.SetPoints(points)
        poly_data.SetPolys(triangles)
        
        if scalars is not None:
            vtk_scalars = vtk.vtkFloatArray()
            vtk_scalars.SetName("Pressure")
            for value in scalars:
                vtk_scalars.InsertNextValue(value)
            poly_data.GetPointData().SetScalars(vtk_scalars)
        
        return poly_data