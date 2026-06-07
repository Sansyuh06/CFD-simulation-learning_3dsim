#!/usr/bin/env python3
"""Fix visualize.py with ANSYS-like streamline flow"""

import re

# New simplified velocity function that produces proper ANSYS-like flow
NEW_VELOCITY_FUNC = '''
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
        influence_radius = self.mesh_size * 0.4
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

'''

# Read file
with open('core/visualize.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Find the function boundaries
start_marker = '    def compute_velocity_at_point(self, pos, flow_dir):'
end_marker = '    def render_streamlines'

start_idx = content.find(start_marker)
end_idx = content.find(end_marker)

if start_idx != -1 and end_idx != -1:
    # Replace the function
    new_content = content[:start_idx] + NEW_VELOCITY_FUNC + content[end_idx:]
    
    with open('core/visualize.py', 'w', encoding='utf-8') as f:
        f.write(new_content)
    print(f'SUCCESS: Replaced velocity function (lines {start_idx}-{end_idx})')
else:
    print(f'ERROR: Could not find function boundaries')
    print(f'Start found: {start_idx != -1}')
    print(f'End found: {end_idx != -1}')
