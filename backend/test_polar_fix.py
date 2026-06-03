from modules.tle_parser import TLEParser
from modules.sgp4_propagator import SGP4Propagator
from modules.proximity_analyzer import ProximityAnalyzer
from datetime import datetime, timedelta

polar_tle_data = """POLAR-SAT-A
1 99991U 24001A   24154.50000000  .00000100  00000-0  10000-4 0  9999
2 99991  98.7000   0.0000 0001000  90.0000 270.0000 14.20000000 12345
POLAR-SAT-B
1 99992U 24002A   24154.50000000  .00000100  00000-0  10000-4 0  9998
2 99992  98.7000  90.0000 0001000  90.0000 270.0000 14.20000000 12346
HIGH-ALT-SAT
1 99993U 24003A   24154.50000000  .00000010  00000-0  10000-4 0  9997
2 99993  98.7000   0.0000 0001000  90.0000 270.0000 13.50000000 12347
LOW-ORBIT-SAT
1 99994U 24004A   24154.50000000  .00001000  00000-0  10000-4 0  9996
2 99994  98.7000   0.0000 0001000  90.0000 270.0000 15.50000000 12348
"""

print("=" * 60)
print("测试极地轨道交叉风险修正")
print("=" * 60)

parser = TLEParser()
sats = parser.parse_file(polar_tle_data)

print(f"\n✓ 解析了 {len(sats)} 个卫星")
for sat in sats:
    print(f"  - {sat['name']}: 高度 {sat['altitude_km']:.1f} km, 倾角 {sat['inclination']:.1f}°")

propagator = SGP4Propagator(sats)
analyzer = ProximityAnalyzer(propagator)

start = datetime.now()
end = start + timedelta(hours=12)

print(f"\n{'=' * 60}")
print("计算风险矩阵...")
print(f"{'=' * 60}")

matrix = analyzer.get_risk_matrix(start, end, step_seconds=300, threshold_km=2000)

print(f"\n卫星对风险分析:")
print(f"{'卫星对':<30} {'最近距离(km)':<15} {'风险值':<10} {'风险等级':<10} {'高度差(km)':<12}")
print("-" * 80)

for i in range(len(sats)):
    for j in range(i + 1, len(sats)):
        dist = matrix['min_distances'][i][j]
        risk = matrix['max_risks'][i][j]
        alt_diff = abs(sats[i]['altitude_km'] - sats[j]['altitude_km'])
        
        risk_level = '无风险'
        if risk >= 0.7:
            risk_level = '高风险'
        elif risk >= 0.4:
            risk_level = '中风险'
        elif risk > 0:
            risk_level = '低风险'
        
        sat_pair = f"{sats[i]['name']} ↔ {sats[j]['name']}"
        
        if dist != float('inf'):
            print(f"{sat_pair:<30} {dist:<15.2f} {risk:<10.4f} {risk_level:<10} {alt_diff:<12.1f}")

print(f"\n{'=' * 60}")
print("搜索详细接近事件...")
print(f"{'=' * 60}")

approaches = analyzer.find_all_close_approaches(
    start, end, step_seconds=60, threshold_km=2000
)

print(f"\n找到 {len(approaches)} 个接近事件:")
for app in approaches[:10]:
    alt1 = sats[0]['altitude_km']
    for sat in sats:
        if sat['name'] == app['satellite1']:
            alt1 = sat['altitude_km']
        if sat['name'] == app['satellite2']:
            alt2 = sat['altitude_km']
    
    alt_diff = abs(alt1 - alt2)
    
    print(f"\n  {app['satellite1']} ↔ {app['satellite2']}")
    print(f"    距离: {app['distance_km']:.2f} km")
    print(f"    高度差: {alt_diff:.1f} km")
    print(f"    风险: {app['risk']:.4f} ({app['risk_level']})")
    print(f"    时间: {app['time_str']}")

print(f"\n{'=' * 60}")
print("关键验证:")
print("=" * 60)

same_orbit_high = None
cross_orbit = None
diff_altitude = None

for app in approaches:
    alt1 = 400
    alt2 = 400
    inc1 = 0
    inc2 = 0
    for sat in sats:
        if sat['name'] == app['satellite1']:
            alt1 = sat['altitude_km']
            inc1 = sat['inclination']
        if sat['name'] == app['satellite2']:
            alt2 = sat['altitude_km']
            inc2 = sat['inclination']
    
    alt_diff = abs(alt1 - alt2)
    inc_diff = abs(inc1 - inc2)
    
    if alt_diff < 50 and app['risk'] > 0.5:
        same_orbit_high = app
    elif alt_diff > 200 and app['risk'] < 0.4:
        diff_altitude = app

if diff_altitude:
    print(f"✓ 高度差大的目标风险被正确降低")
    print(f"  例如: {diff_altitude['satellite1']} ↔ {diff_altitude['satellite2']}")
    print(f"  距离: {diff_altitude['distance_km']:.2f} km, 风险: {diff_altitude['risk']:.4f}")
else:
    print("! 未找到高度差大的目标对")

print(f"\n✅ 极地轨道交叉风险修正测试完成!")
