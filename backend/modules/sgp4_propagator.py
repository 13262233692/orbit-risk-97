import numpy as np
from datetime import datetime, timedelta
from sgp4.api import jday, Satrec


class SGP4Propagator:
    def __init__(self, satellites):
        self.satellites = satellites
        self.EARTH_RADIUS = 6378.137
    
    def propagate(self, satellite, time):
        if isinstance(time, datetime):
            jd, fr = jday(time.year, time.month, time.day, 
                         time.hour, time.minute, time.second + time.microsecond / 1e6)
        else:
            jd, fr = time
        
        satrec = satellite['satrec']
        e, r, v = satrec.sgp4(jd, fr)
        
        if e != 0:
            return None, None, e
        
        return np.array(r), np.array(v), e
    
    def propagate_range(self, satellite, start_time, end_time, step_seconds=60):
        positions = []
        velocities = []
        times = []
        errors = []
        
        current_time = start_time
        while current_time <= end_time:
            r, v, e = self.propagate(satellite, current_time)
            
            if e == 0 and r is not None:
                positions.append(r)
                velocities.append(v)
                times.append(current_time)
            else:
                errors.append((current_time, e))
            
            current_time += timedelta(seconds=step_seconds)
        
        return {
            'times': times,
            'positions': np.array(positions) if positions else np.array([]),
            'velocities': np.array(velocities) if velocities else np.array([]),
            'errors': errors
        }
    
    def propagate_all(self, start_time, end_time, step_seconds=60, progress_callback=None):
        results = []
        total = len(self.satellites)
        
        for i, sat in enumerate(self.satellites):
            result = self.propagate_range(sat, start_time, end_time, step_seconds)
            results.append({
                'satellite': sat,
                'data': result
            })
            
            if progress_callback:
                progress_callback(i + 1, total)
        
        return results
    
    def get_orbit_points(self, satellite, num_points=200):
        period = satellite['period_minutes']
        if period <= 0:
            period = 90
        
        step_seconds = (period * 60) / num_points
        start_time = satellite['epoch']
        end_time = start_time + timedelta(minutes=period + 1)
        
        result = self.propagate_range(satellite, start_time, end_time, step_seconds)
        
        positions = result['positions']
        if len(positions) > num_points:
            positions = positions[:num_points]
        
        lla_positions = []
        for pos in positions:
            lla = self._ecef_to_lla(pos[0], pos[1], pos[2])
            lla_positions.append(lla)
        
        return {
            'ecef': positions.tolist() if len(positions) > 0 else [],
            'lla': lla_positions
        }
    
    def get_position_at_time(self, satellite, time):
        r, v, e = self.propagate(satellite, time)
        if e != 0 or r is None:
            return None
        
        lla = self._ecef_to_lla(r[0], r[1], r[2])
        return {
            'ecef': r.tolist(),
            'lla': lla,
            'velocity': v.tolist() if v is not None else None
        }
    
    def _ecef_to_lla(self, x, y, z):
        a = 6378.137
        e2 = 0.00669437999014
        
        b = np.sqrt(a * a * (1 - e2))
        ep2 = (a * a - b * b) / (b * b)
        
        p = np.sqrt(x * x + y * y)
        theta = np.arctan2(z * a, p * b)
        
        sin_theta3 = np.sin(theta) ** 3
        cos_theta3 = np.cos(theta) ** 3
        
        lat = np.arctan2(z + ep2 * b * sin_theta3,
                        p - e2 * a * cos_theta3)
        
        lon = np.arctan2(y, x)
        
        sin_lat = np.sin(lat)
        N = a / np.sqrt(1 - e2 * sin_lat * sin_lat)
        
        alt = p / np.cos(lat) - N
        
        lat_deg = np.degrees(lat)
        lon_deg = np.degrees(lon)
        
        if lon_deg > 180:
            lon_deg -= 360
        elif lon_deg < -180:
            lon_deg += 360
        
        return {
            'latitude': float(lat_deg),
            'longitude': float(lon_deg),
            'altitude': float(alt)
        }
    
    def get_relative_position(self, sat1, sat2, time):
        pos1 = self.get_position_at_time(sat1, time)
        pos2 = self.get_position_at_time(sat2, time)
        
        if pos1 is None or pos2 is None:
            return None
        
        r1 = np.array(pos1['ecef'])
        r2 = np.array(pos2['ecef'])
        
        rel_pos = r2 - r1
        distance = np.linalg.norm(rel_pos)
        
        return {
            'relative_position': rel_pos.tolist(),
            'distance_km': float(distance),
            'pos1': pos1,
            'pos2': pos2
        }
    
    def get_all_positions_at_time(self, time):
        positions = []
        for sat in self.satellites:
            pos = self.get_position_at_time(sat, time)
            if pos is not None:
                positions.append({
                    'satellite': {
                        'name': sat['name'],
                        'norad_id': sat['norad_id']
                    },
                    'position': pos
                })
        return positions
