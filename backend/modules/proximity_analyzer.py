import numpy as np
from datetime import datetime, timedelta
from scipy import interpolate


class ProximityAnalyzer:
    def __init__(self, propagator):
        self.propagator = propagator
        self.satellites = propagator.satellites
    
    def find_close_approaches(self, sat1, sat2, start_time, end_time, 
                              step_seconds=60, threshold_km=1000):
        close_approaches = []
        
        positions1 = []
        positions2 = []
        times = []
        
        current_time = start_time
        while current_time <= end_time:
            pos1 = self.propagator.get_position_at_time(sat1, current_time)
            pos2 = self.propagator.get_position_at_time(sat2, current_time)
            
            if pos1 is not None and pos2 is not None:
                r1 = np.array(pos1['ecef'])
                r2 = np.array(pos2['ecef'])
                distance = np.linalg.norm(r2 - r1)
                
                positions1.append(r1)
                positions2.append(r2)
                times.append(current_time)
            
            current_time += timedelta(seconds=step_seconds)
        
        if len(times) < 3:
            return close_approaches
        
        positions1 = np.array(positions1)
        positions2 = np.array(positions2)
        
        distances = np.linalg.norm(positions2 - positions1, axis=1)
        
        time_seconds = np.array([(t - start_time).total_seconds() for t in times])
        
        for i in range(1, len(distances) - 1):
            if distances[i] < threshold_km and distances[i] < distances[i-1] and distances[i] < distances[i+1]:
                t_interp, d_min = self._refine_minimum(
                    time_seconds[i-1:i+2], distances[i-1:i+2], start_time
                )
                
                pos1_min = self.propagator.get_position_at_time(sat1, t_interp)
                pos2_min = self.propagator.get_position_at_time(sat2, t_interp)
                
                if pos1_min is not None and pos2_min is not None:
                    r1 = np.array(pos1_min['ecef'])
                    r2 = np.array(pos2_min['ecef'])
                    v1 = np.array(pos1_min['velocity']) if pos1_min['velocity'] else np.zeros(3)
                    v2 = np.array(pos2_min['velocity']) if pos2_min['velocity'] else np.zeros(3)
                    
                    rel_vel = v2 - v1
                    rel_speed = np.linalg.norm(rel_vel)
                    
                    time_to_closest = (t_interp - datetime.now()).total_seconds() / 3600
                    
                    radial_distance = self._calculate_radial_distance(r1, r2)
                    
                    orbit_plane_angle = self._calculate_orbit_plane_angle(sat1, sat2)
                    
                    risk = self._calculate_risk(
                        d_min, rel_speed, time_to_closest,
                        radial_distance=radial_distance,
                        orbit_plane_angle=orbit_plane_angle,
                        sat1=sat1, sat2=sat2
                    )
                    
                    close_approaches.append({
                        'satellite1': sat1['name'],
                        'satellite2': sat2['name'],
                        'norad_id1': sat1['norad_id'],
                        'norad_id2': sat2['norad_id'],
                        'time': t_interp,
                        'time_str': t_interp.strftime('%Y-%m-%d %H:%M:%S'),
                        'distance_km': float(d_min),
                        'relative_speed_km_s': float(rel_speed),
                        'pos1': pos1_min,
                        'pos2': pos2_min,
                        'risk': risk,
                        'risk_level': self._get_risk_level(risk)
                    })
        
        return close_approaches
    
    def _refine_minimum(self, t_points, d_points, start_time):
        if len(t_points) < 3:
            idx = np.argmin(d_points)
            return start_time + timedelta(seconds=t_points[idx]), d_points[idx]
        
        f = interpolate.interp1d(t_points, d_points, kind='quadratic')
        t_fine = np.linspace(t_points[0], t_points[-1], 100)
        d_fine = f(t_fine)
        
        min_idx = np.argmin(d_fine)
        t_min = t_fine[min_idx]
        d_min = d_fine[min_idx]
        
        return start_time + timedelta(seconds=t_min), d_min
    
    def _calculate_risk(self, distance, rel_speed, time_to_closest_hours, 
                        radial_distance=None, orbit_plane_angle=None, 
                        sat1=None, sat2=None):
        if radial_distance is None:
            radial_distance = distance * 0.5
        
        if orbit_plane_angle is None:
            orbit_plane_angle = 45.0
        
        radial_ratio = radial_distance / max(distance, 0.1)
        
        altitude_diff_penalty = 1.0
        if sat1 is not None and sat2 is not None:
            alt1 = sat1.get('altitude_km', 400)
            alt2 = sat2.get('altitude_km', 400)
            altitude_diff = abs(alt1 - alt2)
            
            if altitude_diff > 50:
                altitude_diff_penalty = 1.0 / (1.0 + altitude_diff / 100.0)
        
        angle_factor = np.cos(np.radians(orbit_plane_angle))
        angle_factor = max(0.1, angle_factor)
        
        position_uncertainty = self._estimate_position_uncertainty(
            time_to_closest_hours, sat1, sat2
        )
        
        sigma = position_uncertainty
        miss_distance = distance
        collision_probability = self._calculate_collision_probability(
            miss_distance, sigma, combined_radius=0.1
        )
        
        distance_factor = 1.0 / (1.0 + distance / 100.0)
        
        speed_factor = min(rel_speed / 15.0, 1.0)
        
        time_factor = 1.0
        if time_to_closest_hours > 0:
            time_factor = 1.0 / (1.0 + time_to_closest_hours / 24.0)
        
        risk = (
            distance_factor * 0.25 + 
            speed_factor * 0.15 + 
            time_factor * 0.10 +
            collision_probability * 0.30 +
            angle_factor * 0.10 +
            altitude_diff_penalty * 0.10
        )
        
        if radial_ratio > 0.7 and distance > 20:
            risk *= 0.5
        
        if distance < 1:
            risk = max(risk, 0.95)
        elif distance < 5:
            risk = max(risk, 0.80)
        elif distance < 10:
            risk = max(risk, 0.60)
        elif distance < 50:
            risk = max(risk, 0.30)
        
        if altitude_diff_penalty < 0.5 and distance > 30:
            risk = min(risk, 0.4)
        
        return float(min(risk, 1.0))
    
    def _estimate_position_uncertainty(self, time_to_closest_hours, sat1=None, sat2=None):
        base_uncertainty = 1.0
        
        if time_to_closest_hours > 0:
            time_uncertainty = 0.1 * np.sqrt(time_to_closest_hours)
        else:
            time_uncertainty = 0.1
        
        orbit_uncertainty = 0.5
        if sat1 is not None and sat2 is not None:
            ecc1 = sat1.get('eccentricity', 0)
            ecc2 = sat2.get('eccentricity', 0)
            orbit_uncertainty = 0.3 + (ecc1 + ecc2) * 10
        
        total_uncertainty = base_uncertainty + time_uncertainty + orbit_uncertainty
        
        return total_uncertainty
    
    def _calculate_collision_probability(self, miss_distance, sigma, combined_radius=0.1):
        if sigma <= 0:
            return 1.0 if miss_distance < combined_radius else 0.0
        
        normalized_distance = miss_distance / sigma
        normalized_radius = combined_radius / sigma
        
        if normalized_distance < normalized_radius:
            return 1.0
        
        exponent = -0.5 * (normalized_distance ** 2)
        prob_density = (1.0 / (np.sqrt(2 * np.pi) * sigma)) * np.exp(exponent)
        
        collision_area = np.pi * (combined_radius ** 2)
        probability = prob_density * collision_area * 1000
        
        return min(probability, 1.0)
    
    def _calculate_orbit_plane_angle(self, sat1, sat2):
        inc1 = np.radians(sat1['inclination'])
        raan1 = np.radians(sat1['raan'])
        inc2 = np.radians(sat2['inclination'])
        raan2 = np.radians(sat2['raan'])
        
        n1 = np.array([
            np.sin(inc1) * np.sin(raan1),
            -np.sin(inc1) * np.cos(raan1),
            np.cos(inc1)
        ])
        
        n2 = np.array([
            np.sin(inc2) * np.sin(raan2),
            -np.sin(inc2) * np.cos(raan2),
            np.cos(inc2)
        ])
        
        dot_product = np.dot(n1, n2)
        angle = np.degrees(np.arccos(np.clip(dot_product, -1.0, 1.0)))
        
        return min(angle, 180 - angle)
    
    def _calculate_radial_distance(self, r1, r2):
        alt1 = np.linalg.norm(r1)
        alt2 = np.linalg.norm(r2)
        
        return abs(alt1 - alt2)
    
    def _get_risk_level(self, risk):
        if risk >= 0.7:
            return 'high'
        elif risk >= 0.4:
            return 'medium'
        else:
            return 'low'
    
    def find_all_close_approaches(self, start_time, end_time, 
                                  step_seconds=60, threshold_km=1000,
                                  progress_callback=None):
        all_approaches = []
        n = len(self.satellites)
        total_pairs = n * (n - 1) // 2
        processed = 0
        
        for i in range(n):
            for j in range(i + 1, n):
                approaches = self.find_close_approaches(
                    self.satellites[i], self.satellites[j],
                    start_time, end_time, step_seconds, threshold_km
                )
                all_approaches.extend(approaches)
                
                processed += 1
                if progress_callback:
                    progress_callback(processed, total_pairs)
        
        all_approaches.sort(key=lambda x: x['distance_km'])
        
        return all_approaches
    
    def get_risk_matrix(self, start_time, end_time, step_seconds=300, threshold_km=1000):
        n = len(self.satellites)
        matrix = np.zeros((n, n))
        min_distances = np.full((n, n), np.inf)
        max_risks = np.zeros((n, n))
        approach_times = [[None for _ in range(n)] for _ in range(n)]
        
        positions_cache = {}
        for i, sat in enumerate(self.satellites):
            positions_cache[i] = []
            current_time = start_time
            while current_time <= end_time:
                pos = self.propagator.get_position_at_time(sat, current_time)
                if pos is not None:
                    positions_cache[i].append({
                        'time': current_time,
                        'pos': np.array(pos['ecef'])
                    })
                current_time += timedelta(seconds=step_seconds)
        
        orbit_plane_angles = np.zeros((n, n))
        for i in range(n):
            for j in range(i + 1, n):
                orbit_plane_angles[i, j] = self._calculate_orbit_plane_angle(
                    self.satellites[i], self.satellites[j]
                )
                orbit_plane_angles[j, i] = orbit_plane_angles[i, j]
        
        for i in range(n):
            for j in range(i + 1, n):
                min_dist = np.inf
                max_risk = 0.0
                closest_time = None
                
                times_i = [p['time'] for p in positions_cache[i]]
                times_j = [p['time'] for p in positions_cache[j]]
                common_times = set(times_i) & set(times_j)
                
                sat_i = self.satellites[i]
                sat_j = self.satellites[j]
                plane_angle = orbit_plane_angles[i, j]
                
                for t in common_times:
                    idx_i = times_i.index(t)
                    idx_j = times_j.index(t)
                    
                    r1 = positions_cache[i][idx_i]['pos']
                    r2 = positions_cache[j][idx_j]['pos']
                    
                    dist = np.linalg.norm(r2 - r1)
                    
                    if dist < min_dist:
                        min_dist = dist
                        closest_time = t
                        
                        time_to_closest = (t - datetime.now()).total_seconds() / 3600
                        radial_dist = self._calculate_radial_distance(r1, r2)
                        
                        risk = self._calculate_risk(
                            dist, 7.5, time_to_closest,
                            radial_distance=radial_dist,
                            orbit_plane_angle=plane_angle,
                            sat1=sat_i, sat2=sat_j
                        )
                        max_risk = max(max_risk, risk)
                
                if min_dist < threshold_km:
                    matrix[i, j] = max_risk
                    matrix[j, i] = max_risk
                    min_distances[i, j] = min_dist
                    min_distances[j, i] = min_dist
                    max_risks[i, j] = max_risk
                    max_risks[j, i] = max_risk
                    approach_times[i][j] = closest_time
                    approach_times[j][i] = closest_time
        
        sat_names = [sat['name'] for sat in self.satellites]
        
        return {
            'matrix': matrix.tolist(),
            'min_distances': min_distances.tolist(),
            'max_risks': max_risks.tolist(),
            'approach_times': approach_times,
            'satellite_names': sat_names,
            'satellite_ids': [sat['norad_id'] for sat in self.satellites]
        }
    
    def get_minimum_distance_history(self, sat1, sat2, start_time, end_time, step_seconds=60):
        times = []
        distances = []
        
        current_time = start_time
        while current_time <= end_time:
            pos1 = self.propagator.get_position_at_time(sat1, current_time)
            pos2 = self.propagator.get_position_at_time(sat2, current_time)
            
            if pos1 is not None and pos2 is not None:
                r1 = np.array(pos1['ecef'])
                r2 = np.array(pos2['ecef'])
                distance = np.linalg.norm(r2 - r1)
                
                times.append(current_time)
                distances.append(float(distance))
            
            current_time += timedelta(seconds=step_seconds)
        
        return {
            'times': [t.strftime('%Y-%m-%d %H:%M:%S') for t in times],
            'distances_km': distances,
            'min_distance_km': min(distances) if distances else None,
            'max_distance_km': max(distances) if distances else None
        }
    
    def get_conjunction_summary(self, approaches, top_n=10):
        if not approaches:
            return {
                'total': 0,
                'high_risk': 0,
                'medium_risk': 0,
                'low_risk': 0,
                'closest_approach': None,
                'highest_risk': None,
                'top_approaches': []
            }
        
        high_risk = [a for a in approaches if a['risk_level'] == 'high']
        medium_risk = [a for a in approaches if a['risk_level'] == 'medium']
        low_risk = [a for a in approaches if a['risk_level'] == 'low']
        
        closest = min(approaches, key=lambda x: x['distance_km'])
        highest_risk = max(approaches, key=lambda x: x['risk'])
        
        return {
            'total': len(approaches),
            'high_risk': len(high_risk),
            'medium_risk': len(medium_risk),
            'low_risk': len(low_risk),
            'closest_approach': closest,
            'highest_risk': highest_risk,
            'top_approaches': approaches[:top_n]
        }
