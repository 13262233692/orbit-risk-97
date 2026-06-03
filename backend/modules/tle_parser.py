import re
import numpy as np
from datetime import datetime, timedelta
from sgp4.api import Satrec, jday


class TLEParser:
    def __init__(self):
        self.satellites = []
    
    def parse_file(self, file_content):
        lines = file_content.strip().split('\n')
        self.satellites = []
        
        i = 0
        while i < len(lines):
            line = lines[i].strip()
            
            if not line:
                i += 1
                continue
            
            if line.startswith('1 ') and i + 1 < len(lines):
                name = f"SAT-{len(self.satellites) + 1:03d}"
                line1 = line
                line2 = lines[i + 1].strip()
                
                if line2.startswith('2 '):
                    sat = self._parse_tle(name, line1, line2)
                    if sat:
                        self.satellites.append(sat)
                    i += 2
                    continue
            
            if i + 2 < len(lines):
                name = line if not line.startswith('1 ') else f"SAT-{len(self.satellites) + 1:03d}"
                line1 = lines[i + 1].strip() if i + 1 < len(lines) else ''
                line2 = lines[i + 2].strip() if i + 2 < len(lines) else ''
                
                if line1.startswith('1 ') and line2.startswith('2 '):
                    sat = self._parse_tle(name, line1, line2)
                    if sat:
                        self.satellites.append(sat)
                    i += 3
                    continue
            
            i += 1
        
        return self.satellites
    
    def _parse_tle(self, name, line1, line2):
        try:
            satrec = Satrec.twoline2rv(line1, line2)
            
            inclination = float(line2[8:16])
            raan = float(line2[17:25])
            eccentricity = float('0.' + line2[26:33].strip())
            arg_perigee = float(line2[34:42])
            mean_anomaly = float(line2[43:51])
            mean_motion = float(line2[52:63])
            
            period = 1440.0 / mean_motion if mean_motion > 0 else 0
            
            semi_major = (period * 60 / (2 * np.pi)) ** (2/3) * 398600.4418 ** (1/3)
            altitude = semi_major - 6378.137
            
            year_2digits = int(line1[18:20])
            year = 2000 + year_2digits if year_2digits < 57 else 1900 + year_2digits
            day_of_year = float(line1[20:32])
            
            epoch = self._day_of_year_to_datetime(year, day_of_year)
            
            return {
                'name': name.strip(),
                'satrec': satrec,
                'line1': line1,
                'line2': line2,
                'norad_id': line1[2:7].strip(),
                'inclination': inclination,
                'raan': raan,
                'eccentricity': eccentricity,
                'arg_perigee': arg_perigee,
                'mean_anomaly': mean_anomaly,
                'mean_motion': mean_motion,
                'period_minutes': period,
                'semi_major_axis_km': semi_major,
                'altitude_km': altitude,
                'epoch': epoch,
                'epoch_str': epoch.strftime('%Y-%m-%d %H:%M:%S')
            }
        except Exception as e:
            print(f"Error parsing TLE for {name}: {e}")
            return None
    
    def _day_of_year_to_datetime(self, year, day_of_year):
        start = datetime(year, 1, 1)
        delta = timedelta(days=day_of_year - 1)
        return start + delta
    
    def get_satellite_count(self):
        return len(self.satellites)
    
    def get_satellite(self, index):
        if 0 <= index < len(self.satellites):
            return self.satellites[index]
        return None
