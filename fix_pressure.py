#!/usr/bin/env python3
"""Fix pressure calculation and streamline accuracy for realistic F1 visualization"""

# Read estimator.py
with open('core/estimator.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Better pressure formula for F1 cars
old_pressure = '''    # Modified Newton-Busemann formula for realistic pressure distribution
    Cp = np.where(
        cos_theta < 0,  # Front-facing surfaces
        1.0 + 2.0 * cos_theta + cos_theta**2,  # Stagnation to suction transition
        -0.4 - 0.3 * cos_theta  # Wake region - lower pressure
    )'''

new_pressure = '''    # Realistic F1 pressure distribution
    # Front surfaces (cos_theta < 0): high pressure at stagnation, decreasing as flow accelerates
    # Side surfaces (cos_theta ~ 0): low pressure (suction peak)
    # Rear surfaces (cos_theta > 0): moderate negative pressure (base pressure)
    
    # Stagnation: Cp = 1.0 when flow hits directly (cos_theta = -1)
    # As angle decreases, pressure drops and becomes suction
    Cp = np.zeros_like(cos_theta)
    
    # Front-facing surfaces (stagnation zone)
    front_mask = cos_theta < -0.5
    Cp[front_mask] = 1.0 - 2.0 * (1.0 + cos_theta[front_mask])**2
    
    # Side surfaces (acceleration zone - maximum suction)
    side_mask = (cos_theta >= -0.5) & (cos_theta <= 0.3)
    Cp[side_mask] = -1.5 - 0.5 * np.sin(np.pi * (cos_theta[side_mask] + 0.5) / 0.8)
    
    # Rear surfaces (wake zone)
    rear_mask = cos_theta > 0.3
    Cp[rear_mask] = -0.5 - 0.3 * cos_theta[rear_mask]'''

if old_pressure in content:
    content = content.replace(old_pressure, new_pressure)
    print('Improved pressure formula')
else:
    print('Pressure pattern not found')

# Write back
with open('core/estimator.py', 'w', encoding='utf-8') as f:
    f.write(content)

# Now fix visualize.py for better streamline accuracy
with open('core/visualize.py', 'r', encoding='utf-8') as f:
    viz_content = f.read()

# Use smaller timestep for smoother streamlines
old_dt = 'dt = 0.012'
new_dt = 'dt = 0.008  # Smaller for smoother curves'
if old_dt in viz_content:
    viz_content = viz_content.replace(old_dt, new_dt)
    print('Reduced timestep for smoother streamlines')

# Longer trails for better visualization
old_trail = 'max_trail = 120'
new_trail = 'max_trail = 200  # Longer trails like ANSYS'
if old_trail in viz_content:
    viz_content = viz_content.replace(old_trail, new_trail)
    print('Extended trail length')

# Increase influence radius for smoother deflection
old_radius = 'influence_radius = self.mesh_size * 0.4'
new_radius = 'influence_radius = self.mesh_size * 0.6'
if old_radius in viz_content:
    viz_content = viz_content.replace(old_radius, new_radius)
    print('Increased influence radius')

with open('core/visualize.py', 'w', encoding='utf-8') as f:
    f.write(viz_content)

print('Done! Restart app to see improvements.')
