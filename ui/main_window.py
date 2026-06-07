# ============================================================================
# FILE: ui/main_window.py - Main GUI (Fixed)
# ============================================================================

from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QLabel, QFileDialog, QTextEdit, QGroupBox, QFormLayout,
    QDoubleSpinBox, QProgressBar, QSplitter, QMessageBox
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, QMetaType
from PyQt5.QtGui import QTextCursor
import logging
from pathlib import Path

from core.io import load_model, export_stl
from core.mesh_utils import repair_mesh
from core.estimator import estimate_aero
from core.visualize import MeshViewer
from core.report import export_json, export_pdf

logger = logging.getLogger(__name__)

# Register QTextCursor metatype
QMetaType.type("QTextCursor")


class SimulationThread(QThread):
    """Worker thread for running simulations."""
    progress = pyqtSignal(int, str)
    finished = pyqtSignal(dict)
    error = pyqtSignal(str)
    
    def __init__(self, mesh, flow_speed, flow_dir, rho):
        super().__init__()
        self.mesh = mesh
        self.flow_speed = flow_speed
        self.flow_dir = flow_dir
        self.rho = rho
    
    def run(self):
        """Run simulation in background thread."""
        try:
            self.progress.emit(20, "Analyzing geometry...")
            
            self.progress.emit(40, "Computing aerodynamic estimates...")
            results = estimate_aero(
                self.mesh, 
                self.flow_speed, 
                self.flow_dir,
                self.rho
            )
            
            self.progress.emit(80, "Generating visualizations...")
            
            self.progress.emit(100, "Complete!")
            self.finished.emit(results)
            
        except Exception as e:
            logger.error(f"Simulation error: {e}")
            self.error.emit(str(e))


class MainWindow(QMainWindow):
    """Main application window."""
    
    def __init__(self):
        super().__init__()
        self.mesh = None
        self.results = None
        self.simulation_thread = None
        
        self.init_ui()
        self.setup_logging()
    
    def init_ui(self):
        """Initialize the user interface."""
        self.setWindowTitle("AeroSnap - Aerodynamic Simulator")
        self.setGeometry(100, 100, 1400, 900)
        
        # Central widget
        central = QWidget()
        self.setCentralWidget(central)
        
        # Main layout
        main_layout = QHBoxLayout()
        central.setLayout(main_layout)
        
        # Left panel - Controls
        left_panel = self.create_control_panel()
        
        # Center - 3D Viewer
        self.viewer = MeshViewer()
        
        # Right panel - Results
        right_panel = self.create_results_panel()
        
        # Add to splitter for resizing
        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(left_panel)
        splitter.addWidget(self.viewer)
        splitter.addWidget(right_panel)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 3)
        splitter.setStretchFactor(2, 1)
        
        main_layout.addWidget(splitter)
        
        # Status bar
        self.statusBar().showMessage("Ready")
    
    def create_control_panel(self):
        """Create left control panel."""
        panel = QWidget()
        layout = QVBoxLayout()
        
        # Upload button
        upload_btn = QPushButton("📁 Upload Model")
        upload_btn.clicked.connect(self.upload_model)
        layout.addWidget(upload_btn)
        
        # Model info
        self.model_info = QLabel("No model loaded")
        layout.addWidget(self.model_info)
        
        # Simulation parameters
        params_group = QGroupBox("Simulation Parameters")
        params_layout = QFormLayout()
        
        self.wind_speed = QDoubleSpinBox()
        self.wind_speed.setRange(0.1, 500.0)
        self.wind_speed.setValue(30.0)
        self.wind_speed.setSuffix(" m/s")
        params_layout.addRow("Wind Speed:", self.wind_speed)
        
        self.density = QDoubleSpinBox()
        self.density.setRange(0.1, 10.0)
        self.density.setValue(1.225)
        self.density.setDecimals(3)
        self.density.setSuffix(" kg/m³")
        params_layout.addRow("Density:", self.density)
        
        params_group.setLayout(params_layout)
        layout.addWidget(params_group)
        
        # Run button
        self.run_btn = QPushButton("▶️ Run Simulation")
        self.run_btn.setEnabled(False)
        self.run_btn.clicked.connect(self.run_simulation)
        layout.addWidget(self.run_btn)
        
        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)
        
        layout.addStretch()
        
        panel.setLayout(layout)
        return panel
    
    def create_results_panel(self):
        """Create right results panel."""
        panel = QWidget()
        layout = QVBoxLayout()
        
        # Results display
        results_group = QGroupBox("Results")
        results_layout = QVBoxLayout()
        
        self.results_text = QTextEdit()
        self.results_text.setReadOnly(True)
        self.results_text.setMaximumHeight(300)
        results_layout.addWidget(self.results_text)
        
        results_group.setLayout(results_layout)
        layout.addWidget(results_group)
        
        # Export buttons
        export_group = QGroupBox("Export")
        export_layout = QVBoxLayout()
        
        json_btn = QPushButton("Export JSON")
        json_btn.clicked.connect(self.export_json_results)
        export_layout.addWidget(json_btn)
        
        pdf_btn = QPushButton("Export PDF Report")
        pdf_btn.clicked.connect(self.export_pdf_results)
        export_layout.addWidget(pdf_btn)
        
        export_group.setLayout(export_layout)
        layout.addWidget(export_group)
        
        # Log console
        log_group = QGroupBox("Log")
        log_layout = QVBoxLayout()
        
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setMaximumHeight(200)
        log_layout.addWidget(self.log_text)
        
        log_group.setLayout(log_layout)
        layout.addWidget(log_group)
        
        layout.addStretch()
        
        panel.setLayout(layout)
        return panel
    
    def setup_logging(self):
        """Setup logging to display in GUI."""
        handler = GUILogHandler(self.log_text)
        handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
        logging.getLogger().addHandler(handler)
        logging.getLogger().setLevel(logging.INFO)
    
    def upload_model(self):
        """Handle model upload."""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select 3D Model",
            "",
            "3D Models (*.stl *.obj *.glb *.gltf *.fbx);;All Files (*.*)"
        )
        
        if not file_path:
            return
        
        try:
            self.statusBar().showMessage("Loading model...")
            self.mesh = load_model(file_path)
            
            # Repair mesh
            self.mesh = repair_mesh(self.mesh)
            
            # Update UI
            info = f"Loaded: {Path(file_path).name}\n"
            info += f"Vertices: {len(self.mesh.vertices)}\n"
            info += f"Faces: {len(self.mesh.faces)}\n"
            info += f"Area: {self.mesh.area:.4f} m²\n"
            info += f"Volume: {abs(self.mesh.volume):.4f} m³\n"
            info += f"Watertight: {self.mesh.is_watertight}"
            
            self.model_info.setText(info)
            self.run_btn.setEnabled(True)
            
            # Display in viewer and pass wind speed
            self.viewer.wind_speed = self.wind_speed.value()
            self.viewer.load_mesh(self.mesh)
            
            self.statusBar().showMessage("Model loaded successfully")
            logger.info(f"Model loaded: {file_path}")
            
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load model:\n{str(e)}")
            logger.error(f"Failed to load model: {e}")
    
    def run_simulation(self):
        """Run aerodynamic simulation."""
        if self.mesh is None:
            QMessageBox.warning(self, "Warning", "Please load a model first")
            return
        
        # Get parameters
        flow_speed = self.wind_speed.value()
        flow_dir = self.viewer.get_flow_direction()
        rho = self.density.value()
        
        # Update viewer wind speed
        self.viewer.wind_speed = flow_speed
        
        # Disable controls
        self.run_btn.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        
        # Start simulation thread
        self.simulation_thread = SimulationThread(
            self.mesh, flow_speed, flow_dir, rho
        )
        self.simulation_thread.progress.connect(self.update_progress)
        self.simulation_thread.finished.connect(self.simulation_finished)
        self.simulation_thread.error.connect(self.simulation_error)
        self.simulation_thread.start()
        
        logger.info(f"Starting simulation: V={flow_speed} m/s, rho={rho} kg/m³")
    
    def update_progress(self, value, message):
        """Update progress bar and status."""
        self.progress_bar.setValue(value)
        self.statusBar().showMessage(message)
    
    def simulation_finished(self, results):
        """Handle simulation completion."""
        self.results = results
        
        # Display results
        text = "=== Aerodynamic Estimates ===\n\n"
        text += f"Drag Coefficient (Cd): {results['Cd']:.4f}\n"
        text += f"Lift Coefficient (Cl): {results['Cl']:.4f}\n"
        text += f"\nDrag Force (Fd): {results['Fd']:.2f} N\n"
        text += f"Lift Force (Fl): {results['Fl']:.2f} N\n"
        text += f"\nFrontal Area: {results['frontal_area']:.4f} m²\n"
        text += f"Reynolds Number: {results['metadata']['reynolds']:.2e}\n"
        text += f"Sphericity: {results['metadata']['sphericity']:.3f}\n"
        text += f"\n⚠️ Note: These are heuristic estimates.\n"
        text += "Use OpenFOAM for accurate CFD results."
        
        self.results_text.setText(text)
        
        # Update visualization with pressure map
        self.viewer.load_mesh(self.mesh, results['surface_pressure_map'])
        
        # Re-enable controls
        self.run_btn.setEnabled(True)
        self.progress_bar.setVisible(False)
        
        self.statusBar().showMessage("Simulation complete!")
        logger.info("Simulation completed successfully")
    
    def simulation_error(self, error_msg):
        """Handle simulation error."""
        QMessageBox.critical(self, "Simulation Error", f"Simulation failed:\n{error_msg}")
        self.run_btn.setEnabled(True)
        self.progress_bar.setVisible(False)
        self.statusBar().showMessage("Simulation failed")
    
    def export_json_results(self):
        """Export results to JSON."""
        if self.results is None:
            QMessageBox.warning(self, "Warning", "No results to export")
            return
        
        file_path, _ = QFileDialog.getSaveFileName(
            self, "Save Results", "results.json", "JSON Files (*.json)"
        )
        
        if file_path:
            try:
                export_json(self.results, file_path)
                QMessageBox.information(self, "Success", "Results exported to JSON")
                logger.info(f"Exported JSON: {file_path}")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to export JSON:\n{str(e)}")
    
    def export_pdf_results(self):
        """Export results to PDF."""
        if self.results is None:
            QMessageBox.warning(self, "Warning", "No results to export")
            return
        
        file_path, _ = QFileDialog.getSaveFileName(
            self, "Save Report", "report.pdf", "PDF Files (*.pdf)"
        )
        
        if file_path:
            try:
                mesh_info = {
                    'vertices': len(self.mesh.vertices),
                    'faces': len(self.mesh.faces)
                }
                export_pdf(self.results, mesh_info, file_path)
                QMessageBox.information(self, "Success", "Report exported to PDF")
                logger.info(f"Exported PDF: {file_path}")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to export PDF:\n{str(e)}")


class GUILogHandler(logging.Handler):
    """Custom logging handler to display logs in QTextEdit."""
    
    def __init__(self, text_widget):
        super().__init__()
        self.text_widget = text_widget
    
    def emit(self, record):
        """Emit log message to text widget."""
        try:
            msg = self.format(record)
            # Use invokeMethod for thread-safe GUI update
            from PyQt5.QtCore import QMetaObject, Q_ARG
            QMetaObject.invokeMethod(
                self.text_widget,
                "append",
                Qt.QueuedConnection,
                Q_ARG(str, msg)
            )
        except Exception:
            # Fallback if invokeMethod fails
            self.text_widget.append(msg)