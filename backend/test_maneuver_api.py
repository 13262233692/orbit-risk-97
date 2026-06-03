import requests
import json

print('测试机动规划API...')
print('=' * 60)

print('1. 加载示例TLE...')
r = requests.get('http://127.0.0.1:5000/api/get-sample-tle')
sample = r.json()

r = requests.post('http://127.0.0.1:5000/api/parse-tle-text', 
                 json={'tle_text': sample['tle_data']})
result = r.json()
print(f'   解析完成: {result["satellite_count"]} 个卫星')

print('2. 计算风险矩阵...')
r = requests.post('http://127.0.0.1:5000/api/calculate-risk-matrix',
                 json={'hours': 6, 'step_seconds': 600, 'threshold_km': 1000})
result = r.json()
stats = result['data']['statistics']
print(f'   完成: 高风险 {stats["high_risk_pairs"]} 对, 最近距离 {stats["min_distance_km"]:.2f} km')

print('3. 生成规避计划...')
r = requests.post('http://127.0.0.1:5000/api/generate-avoidance-plan',
                 json={'hours': 6, 'min_distance_km': 5, 'risk_threshold': 0.4})
result = r.json()

print(f'   状态: {result["success"]}')
plan = result['plan']
print(f'   有高风险: {plan["has_high_risk"]}')
print(f'   机动方案数: {len(plan["maneuvers"])}')

if plan['maneuvers']:
    print('\n   首个机动方案:')
    m = plan['maneuvers'][0]
    print(f'     目标: {m["satellite1"]} ↔ {m["satellite2"]}')
    print(f'     当前距离: {m["current_distance_km"]:.2f} km')
    optimal = m['optimal_maneuver']
    print(f'     建议: {optimal["type_name"]}')
    print(f'     ΔV: {optimal["delta_v_magnitude_m_s"]:.4f} m/s')
    print(f'     燃料: {optimal["fuel_estimate"]["fuel_mass_kg"]:.4f} kg')

print('\n   总体建议:')
s = plan['recommendation_summary']
print(f'     紧急程度: {s["urgency_level"]}')
print(f'     总ΔV: {s["total_delta_v_m_s"]:.4f} m/s')
print(f'     总燃料: {s["total_fuel_kg"]:.4f} kg')
print(f'     建议: {s["recommendation"]}')

print('\n✅ 机动规划API测试完成!')
