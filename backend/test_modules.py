from modules.tle_parser import TLEParser
from modules.sgp4_propagator import SGP4Propagator
from modules.proximity_analyzer import ProximityAnalyzer
from modules.risk_matrix import RiskMatrix
from datetime import datetime, timedelta

with open('sample.tle', 'r') as f:
    tle_data = f.read()

parser = TLEParser()
sats = parser.parse_file(tle_data)
print(f'✓ 成功解析 {len(sats)} 个卫星')
for sat in sats:
    print(f'  - {sat["name"]}: 高度 {sat["altitude_km"]:.1f} km, 倾角 {sat["inclination"]:.1f}°')

propagator = SGP4Propagator(sats)
analyzer = ProximityAnalyzer(propagator)
risk_matrix = RiskMatrix(analyzer)

start = datetime.now()
end = start + timedelta(hours=6)

print(f'\n✓ 开始计算风险矩阵...')
matrix = risk_matrix.generate_risk_matrix(start, end, step_seconds=600)
print(f'✓ 风险矩阵计算完成')
print(f'  - 总对数: {matrix["statistics"]["total_pairs"]}')
print(f'  - 高风险: {matrix["statistics"]["high_risk_pairs"]}')
print(f'  - 中风险: {matrix["statistics"]["medium_risk_pairs"]}')
print(f'  - 低风险: {matrix["statistics"]["low_risk_pairs"]}')
print(f'  - 最近距离: {matrix["statistics"]["min_distance_km"]:.2f} km')

print(f'\n✓ 获取轨道数据...')
orbit_data = risk_matrix.get_orbit_data_for_3d(100)
print(f'✓ 轨道数据获取完成，共 {len(orbit_data)} 条轨道')

print(f'\n✓ 搜索接近事件...')
approaches = analyzer.find_all_close_approaches(start, end, step_seconds=120, threshold_km=1000)
print(f'✓ 找到 {len(approaches)} 个接近事件')
if approaches:
    print(f'  - 最近: {approaches[0]["satellite1"]} ↔ {approaches[0]["satellite2"]}, 距离 {approaches[0]["distance_km"]:.2f} km')
    print(f'  - 风险: {approaches[0]["risk"]:.4f} ({approaches[0]["risk_level"]})')

print('\n✅ 所有模块测试通过！')
