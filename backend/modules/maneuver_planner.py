import numpy as np
from datetime import datetime, timedelta


class ManeuverPlanner:
    def __init__(self, propagator):
        self.propagator = propagator
        self.satellites = propagator.satellites
        self.MU = 398600.4418
    
    def plan_avoidance_maneuver(self, sat1_idx, sat2_idx, approach_time, 
                                 min_distance_km=10, maneuver_type='optimal'):
        sat1 = self.satellites[sat1_idx]
        sat2 = self.satellites[sat2_idx]
        
        pos1 = self.propagator.get_position_at_time(sat1, approach_time)
        pos2 = self.propagator.get_position_at_time(sat2, approach_time)
        
        if pos1 is None or pos2 is None:
            return None
        
        r1 = np.array(pos1['ecef'])
        r2 = np.array(pos2['ecef'])
        v1 = np.array(pos1['velocity']) if pos1['velocity'] else np.zeros(3)
        v2 = np.array(pos2['velocity']) if pos2['velocity'] else np.zeros(3)
        
        current_distance = np.linalg.norm(r2 - r1)
        
        rel_pos = r2 - r1
        rel_vel = v2 - v1
        
        maneuvers = []
        
        if maneuver_type in ['optimal', 'in_track']:
            in_track_maneuver = self._calculate_in_track_maneuver(
                sat1, r1, v1, rel_pos, rel_vel, approach_time, min_distance_km
            )
            if in_track_maneuver:
                maneuvers.append(in_track_maneuver)
        
        if maneuver_type in ['optimal', 'radial']:
            radial_maneuver = self._calculate_radial_maneuver(
                sat1, r1, v1, rel_pos, rel_vel, approach_time, min_distance_km
            )
            if radial_maneuver:
                maneuvers.append(radial_maneuver)
        
        if maneuver_type in ['optimal', 'cross_track']:
            cross_track_maneuver = self._calculate_cross_track_maneuver(
                sat1, r1, v1, rel_pos, approach_time, min_distance_km
            )
            if cross_track_maneuver:
                maneuvers.append(cross_track_maneuver)
        
        if maneuver_type in ['optimal', 'combined']:
            combined_maneuver = self._calculate_combined_maneuver(
                sat1, r1, v1, rel_pos, rel_vel, approach_time, min_distance_km
            )
            if combined_maneuver:
                maneuvers.append(combined_maneuver)
        
        for m in maneuvers:
            m['achievable_distance'] = self._estimate_achievable_distance(
                r1, v1, rel_vel, m['delta_v'], approach_time
            )
        
        maneuvers.sort(key=lambda x: np.linalg.norm(x['delta_v']))
        
        if not maneuvers:
            return None
        
        optimal_maneuver = maneuvers[0]
        
        return {
            'satellite1': sat1['name'],
            'satellite2': sat2['name'],
            'norad_id1': sat1['norad_id'],
            'norad_id2': sat2['norad_id'],
            'approach_time': approach_time.strftime('%Y-%m-%d %H:%M:%S'),
            'current_distance_km': float(current_distance),
            'min_required_distance_km': min_distance_km,
            'optimal_maneuver': optimal_maneuver,
            'alternative_maneuvers': maneuvers[1:4],
            'maneuver_summary': self._generate_maneuver_summary(
                optimal_maneuver, current_distance, min_distance_km
            )
        }
    
    def _calculate_in_track_maneuver(self, sat, r, v, rel_pos, rel_vel, 
                                      approach_time, min_distance):
        r_mag = np.linalg.norm(r)
        v_mag = np.linalg.norm(v)
        
        in_track_unit = v / v_mag if v_mag > 0 else np.array([1, 0, 0])
        
        current_time = datetime.now()
        time_to_approach = (approach_time - current_time).total_seconds()
        
        if time_to_approach <= 0:
            return None
        
        relative_in_track = np.dot(rel_vel, in_track_unit)
        current_miss_in_track = np.dot(rel_pos, in_track_unit)
        
        required_separation = min_distance
        
        if abs(relative_in_track) < 0.001:
            dv_magnitude = required_separation * 1.5 / max(time_to_approach, 1)
        else:
            time_to_closest = abs(current_miss_in_track / relative_in_track)
            dv_magnitude = required_separation / max(time_to_approach, 1)
        
        direction = 1 if current_miss_in_track > 0 else -1
        if relative_in_track * current_miss_in_track > 0:
            direction = -direction
        
        delta_v = in_track_unit * dv_magnitude * direction
        
        return {
            'type': 'in_track',
            'type_name': '沿迹向机动',
            'description': '沿速度方向施加脉冲，改变轨道相位',
            'delta_v': delta_v.tolist(),
            'delta_v_magnitude_m_s': float(np.linalg.norm(delta_v) * 1000),
            'direction': direction,
            'maneuver_timing': '立即执行',
            'fuel_estimate': self._estimate_fuel_usage(np.linalg.norm(delta_v) * 1000),
            'orbit_change': {
                'semi_major_axis_change_pct': float((dv_magnitude / v_mag) * 100),
                'period_change_seconds': float(self._estimate_period_change(sat, dv_magnitude))
            }
        }
    
    def _calculate_radial_maneuver(self, sat, r, v, rel_pos, rel_vel, 
                                    approach_time, min_distance):
        r_mag = np.linalg.norm(r)
        radial_unit = r / r_mag if r_mag > 0 else np.array([0, 0, 1])
        
        current_time = datetime.now()
        time_to_approach = (approach_time - current_time).total_seconds()
        
        if time_to_approach <= 0:
            return None
        
        current_miss_radial = np.dot(rel_pos, radial_unit)
        
        required_separation = min_distance
        
        dv_magnitude = required_separation * 2.0 / max(time_to_approach, 1)
        
        direction = -1 if current_miss_radial > 0 else 1
        
        delta_v = radial_unit * dv_magnitude * direction
        
        return {
            'type': 'radial',
            'type_name': '径向机动',
            'description': '沿地心径向施加脉冲，改变轨道高度',
            'delta_v': delta_v.tolist(),
            'delta_v_magnitude_m_s': float(np.linalg.norm(delta_v) * 1000),
            'direction': direction,
            'maneuver_timing': '立即执行',
            'fuel_estimate': self._estimate_fuel_usage(np.linalg.norm(delta_v) * 1000),
            'orbit_change': {
                'apogee_change_km': float(dv_magnitude * time_to_approach / 2),
                'perigee_change_km': float(-dv_magnitude * time_to_approach / 2)
            }
        }
    
    def _calculate_cross_track_maneuver(self, sat, r, v, rel_pos, 
                                         approach_time, min_distance):
        r_mag = np.linalg.norm(r)
        v_mag = np.linalg.norm(v)
        
        radial_unit = r / r_mag if r_mag > 0 else np.array([0, 0, 1])
        in_track_unit = v / v_mag if v_mag > 0 else np.array([1, 0, 0])
        
        cross_track_unit = np.cross(radial_unit, in_track_unit)
        cross_track_unit = cross_track_unit / np.linalg.norm(cross_track_unit) if np.linalg.norm(cross_track_unit) > 0 else np.array([0, 0, 1])
        
        current_time = datetime.now()
        time_to_approach = (approach_time - current_time).total_seconds()
        
        if time_to_approach <= 0:
            return None
        
        current_miss_cross = np.dot(rel_pos, cross_track_unit)
        
        required_separation = min_distance
        
        dv_magnitude = required_separation / max(time_to_approach, 1)
        
        direction = -1 if current_miss_cross > 0 else 1
        
        delta_v = cross_track_unit * dv_magnitude * direction
        
        inclination_change = np.degrees(dv_magnitude / v_mag) if v_mag > 0 else 0
        
        return {
            'type': 'cross_track',
            'type_name': '轨道法向机动',
            'description': '沿轨道法向施加脉冲，改变轨道倾角',
            'delta_v': delta_v.tolist(),
            'delta_v_magnitude_m_s': float(np.linalg.norm(delta_v) * 1000),
            'direction': direction,
            'maneuver_timing': '立即执行',
            'fuel_estimate': self._estimate_fuel_usage(np.linalg.norm(delta_v) * 1000),
            'orbit_change': {
                'inclination_change_deg': float(inclination_change),
                'raan_change_deg': float(inclination_change * 0.5)
            }
        }
    
    def _calculate_combined_maneuver(self, sat, r, v, rel_pos, rel_vel, 
                                      approach_time, min_distance):
        r_mag = np.linalg.norm(r)
        v_mag = np.linalg.norm(v)
        
        current_time = datetime.now()
        time_to_approach = (approach_time - current_time).total_seconds()
        
        if time_to_approach <= 0:
            return None
        
        rel_pos_unit = rel_pos / np.linalg.norm(rel_pos) if np.linalg.norm(rel_pos) > 0 else np.array([1, 0, 0])
        
        required_separation = min_distance
        dv_magnitude = required_separation * 0.8 / max(time_to_approach, 1)
        
        delta_v = -rel_pos_unit * dv_magnitude
        
        return {
            'type': 'combined',
            'type_name': '组合机动',
            'description': '沿相对位置反方向施加脉冲，综合最优',
            'delta_v': delta_v.tolist(),
            'delta_v_magnitude_m_s': float(np.linalg.norm(delta_v) * 1000),
            'maneuver_timing': '立即执行',
            'fuel_estimate': self._estimate_fuel_usage(np.linalg.norm(delta_v) * 1000),
            'orbit_change': {
                'note': '综合改变轨道参数'
            }
        }
    
    def _estimate_achievable_distance(self, r, v, rel_vel, delta_v, approach_time):
        current_time = datetime.now()
        time_to_approach = (approach_time - current_time).total_seconds()
        
        if time_to_approach <= 0:
            return 0
        
        dv_array = np.array(delta_v)
        separation_velocity = np.linalg.norm(dv_array)
        
        achieved_distance = separation_velocity * time_to_approach
        
        return float(achieved_distance)
    
    def _estimate_fuel_usage(self, delta_v_m_s, satellite_mass_kg=1000, Isp=300):
        g0 = 9.81
        mass_ratio = np.exp(delta_v_m_s / (Isp * g0))
        fuel_mass = satellite_mass_kg * (mass_ratio - 1)
        
        return {
            'delta_v_m_s': float(delta_v_m_s),
            'satellite_mass_kg': satellite_mass_kg,
            'Isp_s': Isp,
            'fuel_mass_kg': float(max(fuel_mass, 0.01)),
            'fuel_mass_pct': float(max(fuel_mass / satellite_mass_kg * 100, 0.001))
        }
    
    def _estimate_period_change(self, sat, delta_v):
        a = sat['semi_major_axis_km'] * 1000
        v_original = np.sqrt(self.MU * 1000000000 / a)
        
        v_new = v_original + delta_v * 1000
        a_new = self.MU * 1000000000 / (v_new ** 2)
        
        T_original = 2 * np.pi * np.sqrt(a ** 3 / (self.MU * 1000000000))
        T_new = 2 * np.pi * np.sqrt(a_new ** 3 / (self.MU * 1000000000))
        
        return T_new - T_original
    
    def _generate_maneuver_summary(self, maneuver, current_distance, min_distance):
        dv_mag = maneuver['delta_v_magnitude_m_s']
        fuel = maneuver['fuel_estimate']
        
        risk_reduction = '显著' if dv_mag > 1 else '中等' if dv_mag > 0.5 else '轻微'
        
        return {
            'recommended_action': f"执行{maneuver['type_name']}",
            'risk_reduction_level': risk_reduction,
            'implementation_priority': '高' if current_distance < min_distance else '中',
            'summary_points': [
                f"当前距离: {current_distance:.2f} km, 需要至少: {min_distance} km",
                f"建议ΔV: {dv_mag:.2f} m/s",
                f"预计燃料消耗: {fuel['fuel_mass_kg']:.2f} kg ({fuel['fuel_mass_pct']:.3f}%)",
                f"机动类型: {maneuver['description']}",
                f"执行时机: {maneuver['maneuver_timing']}"
            ]
        }
    
    def generate_avoidance_plan(self, high_risk_approaches, min_distance_km=5):
        if not high_risk_approaches:
            return {
                'has_high_risk': False,
                'message': '无高风险接近事件',
                'maneuvers': [],
                'recommendation_summary': {
                    'total_maneuvers': 0,
                    'urgency_level': '低',
                    'total_delta_v_m_s': 0,
                    'total_fuel_kg': 0,
                    'recommendation': '当前无需要规避的风险事件',
                    'actions': [
                        '1. 继续监测轨道状态',
                        '2. 定期更新TLE数据',
                        '3. 保持预警状态'
                    ]
                }
            }
        
        all_maneuvers = []
        
        for approach in high_risk_approaches:
            sat1_name = approach['satellite1']
            sat2_name = approach['satellite2']
            
            sat1_idx = None
            sat2_idx = None
            
            for i, sat in enumerate(self.satellites):
                if sat['name'] == sat1_name:
                    sat1_idx = i
                if sat['name'] == sat2_name:
                    sat2_idx = i
            
            if sat1_idx is not None and sat2_idx is not None:
                approach_time = datetime.strptime(approach['time_str'], '%Y-%m-%d %H:%M:%S')
                
                maneuver_plan = self.plan_avoidance_maneuver(
                    sat1_idx, sat2_idx, approach_time, min_distance_km
                )
                
                if maneuver_plan:
                    all_maneuvers.append(maneuver_plan)
        
        all_maneuvers.sort(key=lambda x: x['current_distance_km'])
        
        return {
            'has_high_risk': len(all_maneuvers) > 0,
            'total_high_risk': len(all_maneuvers),
            'maneuvers': all_maneuvers,
            'recommendation_summary': self._generate_overall_recommendation(all_maneuvers)
        }
    
    def _generate_overall_recommendation(self, maneuvers):
        if not maneuvers:
            return '无需要规避的风险事件'
        
        total_dv = sum(m['optimal_maneuver']['delta_v_magnitude_m_s'] for m in maneuvers)
        total_fuel = sum(m['optimal_maneuver']['fuel_estimate']['fuel_mass_kg'] for m in maneuvers)
        
        urgency = '紧急' if any(m['current_distance_km'] < 10 for m in maneuvers) else \
                  '高' if any(m['current_distance_km'] < 50 for m in maneuvers) else '中'
        
        return {
            'total_maneuvers': len(maneuvers),
            'urgency_level': urgency,
            'total_delta_v_m_s': float(total_dv),
            'total_fuel_kg': float(total_fuel),
            'recommendation': f"共需执行 {len(maneuvers)} 次规避机动，总ΔV需求 {total_dv:.2f} m/s",
            'actions': [
                '1. 优先处理距离最近的高风险事件',
                '2. 评估卫星燃料储备是否充足',
                '3. 模拟验证机动效果后执行',
                '4. 执行后持续监测后续风险'
            ]
        }
