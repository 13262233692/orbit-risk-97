from modules.tle_parser import TLEParser
from modules.sgp4_propagator import SGP4Propagator
from modules.proximity_analyzer import ProximityAnalyzer
from modules.maneuver_planner import ManeuverPlanner
from datetime import datetime, timedelta

test_tle = """STARLINK-1001
1 44713U 19074A   24154.50000000  .00001234  00000-0  54321-4 0  9999
2 44713  53.0000   0.0000 0001000  90.0000 270.0000 15.05000000 12345
STARLINK-1002
1 44714U 19074B   24154.50000000  .00001235  00000-0  54322-4 0  9998
2 44714  53.0000   0.0010 0001001  90.0000 270.0010 15.05000000 12346
"""

print("=" * 70)
print("测试规避机动规划模块")
print("=" * 70)

parser = TLEParser()
sats = parser.parse_file(test_tle)

print(f"\n✓ 解析了 {len(sats)} 个卫星")
for sat in sats:
    print(f"  - {sat['name']}: 高度 {sat['altitude_km']:.1f} km, 倾角 {sat['inclination']:.1f}°")

propagator = SGP4Propagator(sats)
analyzer = ProximityAnalyzer(propagator)
planner = ManeuverPlanner(propagator)

start = datetime.now()
end = start + timedelta(hours=12)

print(f"\n{'=' * 70}")
print("搜索接近事件...")
print("=" * 70)

approaches = analyzer.find_all_close_approaches(
    start, end, step_seconds=60, threshold_km=500
)

print(f"\n找到 {len(approaches)} 个接近事件")

for app in approaches[:5]:
    print(f"\n  {app['satellite1']} ↔ {app['satellite2']}")
    print(f"    距离: {app['distance_km']:.2f} km")
    print(f"    风险: {app['risk']:.4f} ({app['risk_level']})")
    print(f"    时间: {app['time_str']}")

print(f"\n{'=' * 70}")
print("测试单个机动规划...")
print("=" * 70)

if approaches:
    approach_time = datetime.strptime(approaches[0]['time_str'], '%Y-%m-%d %H:%M:%S')
    
    print(f"\n为最近的接近事件规划机动...")
    print(f"  时间: {approaches[0]['time_str']}")
    print(f"  距离: {approaches[0]['distance_km']:.2f} km")
    
    maneuver = planner.plan_avoidance_maneuver(
        0, 1, approach_time, min_distance_km=10, maneuver_type='optimal'
    )
    
    if maneuver:
        print(f"\n✓ 成功生成机动方案!")
        print(f"\n目标对: {maneuver['satellite1']} ↔ {maneuver['satellite2']}")
        print(f"当前距离: {maneuver['current_distance_km']:.2f} km")
        
        optimal = maneuver['optimal_maneuver']
        print(f"\n最优方案: {optimal['type_name']}")
        print(f"  描述: {optimal['description']}")
        print(f"  ΔV: {optimal['delta_v_magnitude_m_s']:.4f} m/s")
        print(f"  预计拉开距离: {optimal['achievable_distance']:.2f} km")
        
        fuel = optimal['fuel_estimate']
        print(f"\n燃料消耗估算:")
        print(f"  质量: {fuel['fuel_mass_kg']:.4f} kg ({fuel['fuel_mass_pct']:.4f}%)")
        
        print(f"\n备选方案:")
        for alt in maneuver['alternative_maneuvers']:
            print(f"  - {alt['type_name']}: {alt['delta_v_magnitude_m_s']:.4f} m/s")
    else:
        print(f"\n✗ 未能生成机动方案")

print(f"\n{'=' * 70}")
print("生成整体规避计划...")
print("=" * 70)

medium_high_risk = [app for app in approaches if app['risk'] >= 0.2]
print(f"\n中高风险事件数: {len(medium_high_risk)}")

avoidance_plan = planner.generate_avoidance_plan(
    medium_high_risk, min_distance_km=10
)

print(f"\n生成的机动方案数: {len(avoidance_plan['maneuvers'])}")

summary = avoidance_plan['recommendation_summary']
print(f"\n紧急程度: {summary['urgency_level']}")
print(f"总机动数: {summary['total_maneuvers']}")
print(f"总ΔV需求: {summary['total_delta_v_m_s']:.4f} m/s")
print(f"建议: {summary['recommendation']}")

print(f"\n行动步骤:")
for action in summary['actions']:
    print(f"  {action}")

for i, maneuver in enumerate(avoidance_plan['maneuvers'][:3]):
    print(f"\n{'=' * 50}")
    print(f"机动方案 #{i + 1}")
    print(f"{'=' * 50}")
    print(f"目标对: {maneuver['satellite1']} ↔ {maneuver['satellite2']}")
    print(f"当前距离: {maneuver['current_distance_km']:.2f} km")
    
    optimal = maneuver['optimal_maneuver']
    print(f"最优方案: {optimal['type_name']} (ΔV: {optimal['delta_v_magnitude_m_s']:.4f} m/s)")
    
    for point in maneuver['maneuver_summary']['summary_points']:
        print(f"  • {point}")

print(f"\n✅ 规避机动规划模块测试完成!")
