
# ============================================================================
# FILE: core/report.py - Export results
# ============================================================================

import json
import logging
from pathlib import Path
from datetime import datetime

logger = logging.getLogger(__name__)

def export_json(results: dict, output_path: str):
    """
    Export results to JSON file.
    
    Args:
        results: Dictionary containing simulation results
        output_path: Path to output JSON file
    """
    logger.info(f"Exporting results to JSON: {output_path}")
    
    # Add timestamp
    export_data = {
        'timestamp': datetime.now().isoformat(),
        'results': results
    }
    
    with open(output_path, 'w') as f:
        json.dump(export_data, f, indent=2)
    
    logger.info("JSON export complete")


def export_pdf(results: dict, mesh_info: dict, output_path: str):
    """
    Export results summary to PDF.
    
    Args:
        results: Simulation results
        mesh_info: Mesh metadata
        output_path: Path to output PDF file
    """
    try:
        from reportlab.lib.pagesizes import letter
        from reportlab.lib import colors
        from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
        from reportlab.lib.styles import getSampleStyleSheet
        
        logger.info(f"Exporting results to PDF: {output_path}")
        
        doc = SimpleDocTemplate(output_path, pagesize=letter)
        elements = []
        styles = getSampleStyleSheet()
        
        # Title
        title = Paragraph("<b>AeroSnap Simulation Report</b>", styles['Title'])
        elements.append(title)
        elements.append(Spacer(1, 12))
        
        # Timestamp
        timestamp = Paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", styles['Normal'])
        elements.append(timestamp)
        elements.append(Spacer(1, 12))
        
        # Results table
        data = [
            ['Parameter', 'Value', 'Unit'],
            ['Drag Coefficient (Cd)', f"{results['Cd']:.4f}", '-'],
            ['Lift Coefficient (Cl)', f"{results['Cl']:.4f}", '-'],
            ['Drag Force (Fd)', f"{results['Fd']:.2f}", 'N'],
            ['Lift Force (Fl)', f"{results['Fl']:.2f}", 'N'],
            ['Frontal Area', f"{results['frontal_area']:.4f}", 'm²'],
            ['Reynolds Number', f"{results['metadata']['reynolds']:.2e}", '-'],
            ['Sphericity', f"{results['metadata']['sphericity']:.3f}", '-'],
        ]
        
        table = Table(data)
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 12),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black)
        ]))
        
        elements.append(table)
        elements.append(Spacer(1, 12))
        
        # Disclaimer
        disclaimer = Paragraph(
            "<b>Note:</b> Results are based on geometric heuristics and should not be used for "
            "critical engineering decisions. Use CFD for accurate predictions.",
            styles['Normal']
        )
        elements.append(disclaimer)
        
        doc.build(elements)
        logger.info("PDF export complete")
        
    except ImportError:
        logger.error("reportlab not available, cannot export PDF")
        raise ImportError("Install reportlab to export PDF: pip install reportlab")

