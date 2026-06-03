import numpy as np
from datetime import datetime, timedelta


class RiskMatrix:
    def __init__(self, proximity_analyzer):
        self.analyzer = proximity_analyzer
        self.satellites = proximity_analyzer.satellites
    
    def generate_risk_matrix(self, start_time=None, end_time=None, 
                             step_seconds=300, threshold_km=1000):
        if start_time is None:
            start_time = datetime.now()
        if end_time is None:
            end_time = start_time + timedelta(hours=24)
        
        matrix_data = self.analyzer.get_risk_matrix(
            start_time, end_time, step_seconds, threshold_km
        )
        
        n = len(self.satellites)
        risk_scores = np.array(matrix_data['matrix'])
        min_distances = np.array(matrix_data['min_distances'])
        
        satellite_info = []
        for i, sat in enumerate(self.satellites):
            sat_risk = np.max(risk_scores[i, :]) if n > 1 else 0
            sat_min_dist = np.min(min_distances[i, min_distances[i, :] != np.inf]) if n > 1 and np.any(min_distances[i, :] != np.inf) else None
            
            satellite_info.append({
                'name': sat['name'],
                'norad_id': sat['norad_id'],
                'inclination': sat['inclination'],
                'altitude_km': sat['altitude_km'],
                'period_minutes': sat['period_minutes'],
                'max_risk': float(sat_risk),
                'min_distance_km': float(sat_min_dist) if sat_min_dist is not None else None,
                'risk_level': self._get_risk_level(sat_risk)
            })
        
        color_matrix = self._generate_color_matrix(risk_scores)
        
        return {
            'risk_matrix': risk_scores.tolist(),
            'min_distance_matrix': min_distances.tolist(),
            'color_matrix': color_matrix,
            'satellite_names': matrix_data['satellite_names'],
            'satellite_ids': matrix_data['satellite_ids'],
            'satellite_info': satellite_info,
            'start_time': start_time.strftime('%Y-%m-%d %H:%M:%S'),
            'end_time': end_time.strftime('%Y-%m-%d %H:%M:%S'),
            'threshold_km': threshold_km,
            'statistics': self._calculate_statistics(risk_scores, min_distances)
        }
    
    def _generate_color_matrix(self, risk_matrix):
        n = risk_matrix.shape[0]
        colors = []
        
        for i in range(n):
            row = []
            for j in range(n):
                if i == j:
                    row.append('#333333')
                else:
                    risk = risk_matrix[i, j]
                    row.append(self._risk_to_color(risk))
            colors.append(row)
        
        return colors
    
    def _risk_to_color(self, risk):
        if risk <= 0:
            return '#1a3a5c'
        
        risk = min(max(risk, 0), 1)
        
        if risk < 0.2:
            t = risk / 0.2
            r = int(10 + 40 * t)
            g = int(50 + 150 * t)
            b = int(80 + 40 * t)
        elif risk < 0.4:
            t = (risk - 0.2) / 0.2
            r = int(50 + 150 * t)
            g = int(200 - 50 * t)
            b = int(120 - 40 * t)
        elif risk < 0.7:
            t = (risk - 0.4) / 0.3
            r = int(200 + 55 * t)
            g = int(150 - 50 * t)
            b = int(80 - 40 * t)
        else:
            t = (risk - 0.7) / 0.3
            r = int(255)
            g = int(100 - 60 * t)
            b = int(40 - 20 * t)
        
        return f'#{r:02x}{g:02x}{b:02x}'
    
    def _get_risk_level(self, risk):
        if risk >= 0.7:
            return 'high'
        elif risk >= 0.4:
            return 'medium'
        elif risk > 0:
            return 'low'
        else:
            return 'none'
    
    def _calculate_statistics(self, risk_matrix, distance_matrix):
        n = risk_matrix.shape[0]
        
        if n <= 1:
            return {
                'total_pairs': 0,
                'high_risk_pairs': 0,
                'medium_risk_pairs': 0,
                'low_risk_pairs': 0,
                'no_risk_pairs': 0,
                'min_distance_km': None,
                'max_risk': 0,
                'avg_risk': 0
            }
        
        upper_triangle = np.triu_indices(n, k=1)
        risks = risk_matrix[upper_triangle]
        distances = distance_matrix[upper_triangle]
        
        valid_distances = distances[distances != np.inf]
        
        high_risk = np.sum(risks >= 0.7)
        medium_risk = np.sum((risks >= 0.4) & (risks < 0.7))
        low_risk = np.sum((risks > 0) & (risks < 0.4))
        no_risk = np.sum(risks == 0)
        
        return {
            'total_pairs': int(len(risks)),
            'high_risk_pairs': int(high_risk),
            'medium_risk_pairs': int(medium_risk),
            'low_risk_pairs': int(low_risk),
            'no_risk_pairs': int(no_risk),
            'min_distance_km': float(np.min(valid_distances)) if len(valid_distances) > 0 else None,
            'max_risk': float(np.max(risks)),
            'avg_risk': float(np.mean(risks))
        }
    
    def get_orbit_data_for_3d(self, num_points=150):
        orbit_data = []
        colors = self._generate_orbit_colors()
        
        for i, sat in enumerate(self.satellites):
            orbit_points = self.analyzer.propagator.get_orbit_points(sat, num_points)
            current_pos = self.analyzer.propagator.get_position_at_time(sat, datetime.now())
            
            orbit_data.append({
                'name': sat['name'],
                'norad_id': sat['norad_id'],
                'color': colors[i],
                'orbit_points': orbit_points['ecef'],
                'current_position': current_pos['ecef'] if current_pos else None,
                'current_lla': current_pos['lla'] if current_pos else None,
                'inclination': sat['inclination'],
                'altitude_km': sat['altitude_km'],
                'period_minutes': sat['period_minutes']
            })
        
        return orbit_data
    
    def _generate_orbit_colors(self):
        n = len(self.satellites)
        colors = []
        
        base_colors = [
            '#00d4ff', '#ff6b6b', '#4ecdc4', '#ffe66d',
            '#95e1d3', '#f38181', '#aa96da', '#fcbad3',
            '#a8d8ea', '#ffd3b6', '#ffaaa5', '#ff8b94',
            '#6c5ce7', '#00b894', '#fdcb6e', '#e17055'
        ]
        
        for i in range(n):
            if i < len(base_colors):
                colors.append(base_colors[i])
            else:
                hue = (i * 137.5) % 360
                colors.append(f'#{self._hsl_to_rgb(hue, 70, 60)}')
        
        return colors
    
    def _hsl_to_rgb(self, h, s, l):
        s /= 100
        l /= 100
        k = lambda n: (n + h / 30) % 12
        a = s * min(l, 1 - l)
        f = lambda n: l - a * max(-1, min(k(n) - 3, min(9 - k(n), 1)))
        r = int(255 * f(0))
        g = int(255 * f(8))
        b = int(255 * f(4))
        return f'{r:02x}{g:02x}{b:02x}'
    
    def get_time_series_data(self, sat1_idx, sat2_idx, start_time, end_time, step_seconds=60):
        sat1 = self.satellites[sat1_idx]
        sat2 = self.satellites[sat2_idx]
        
        history = self.analyzer.get_minimum_distance_history(
            sat1, sat2, start_time, end_time, step_seconds
        )
        
        return {
            'satellite1': sat1['name'],
            'satellite2': sat2['name'],
            'times': history['times'],
            'distances_km': history['distances_km'],
            'min_distance_km': history['min_distance_km'],
            'max_distance_km': history['max_distance_km']
        }
    
    def export_matrix_csv(self, matrix_data):
        n = len(matrix_data['satellite_names'])
        lines = []
        
        header = ['Satellite'] + matrix_data['satellite_names']
        lines.append(','.join(header))
        
        for i in range(n):
            row = [matrix_data['satellite_names'][i]]
            for j in range(n):
                risk = matrix_data['risk_matrix'][i][j]
                dist = matrix_data['min_distance_matrix'][i][j]
                if i == j:
                    row.append('-')
                elif dist == float('inf'):
                    row.append('N/A')
                else:
                    row.append(f'{risk:.4f}')
            lines.append(','.join(row))
        
        return '\n'.join(lines)
    
    def get_approach_details(self, matrix_data, sat1_idx, sat2_idx):
        if sat1_idx == sat2_idx:
            return None
        
        risk = matrix_data['risk_matrix'][sat1_idx][sat2_idx]
        distance = matrix_data['min_distance_matrix'][sat1_idx][sat2_idx]
        approach_time = matrix_data.get('approach_times', [[None]*len(matrix_data['satellite_names']) for _ in range(len(matrix_data['satellite_names']))])[sat1_idx][sat2_idx]
        
        if distance == float('inf'):
            return None
        
        return {
            'satellite1': matrix_data['satellite_names'][sat1_idx],
            'satellite2': matrix_data['satellite_names'][sat2_idx],
            'risk': risk,
            'risk_level': self._get_risk_level(risk),
            'min_distance_km': distance,
            'approach_time': approach_time.strftime('%Y-%m-%d %H:%M:%S') if approach_time else None
        }
