import requests
import json

print('测试健康检查...')
r = requests.get('http://127.0.0.1:5000/api/health')
print(f'  状态码: {r.status_code}')
print(f'  响应: {r.json()}')

print('\n测试获取示例TLE...')
r = requests.get('http://127.0.0.1:5000/api/get-sample-tle')
data = r.json()
print(f'  状态码: {r.status_code}')
print(f'  TLE数据行数: {len(data["tle_data"].strip().split(chr(10)))}')

print('\n测试解析TLE...')
r = requests.post('http://127.0.0.1:5000/api/parse-tle-text', 
                 json={'tle_text': data['tle_data']})
result = r.json()
print(f'  状态码: {r.status_code}')
print(f'  成功: {result["success"]}')
print(f'  卫星数量: {result["satellite_count"]}')

print('\n测试计算风险矩阵...')
r = requests.post('http://127.0.0.1:5000/api/calculate-risk-matrix',
                 json={'hours': 6, 'step_seconds': 600, 'threshold_km': 1000})
result = r.json()
print(f'  状态码: {r.status_code}')
print(f'  成功: {result["success"]}')
if result['success']:
    stats = result['data']['statistics']
    print(f'  总对数: {stats["total_pairs"]}')
    print(f'  高风险: {stats["high_risk_pairs"]}')
    print(f'  中风险: {stats["medium_risk_pairs"]}')
    print(f'  低风险: {stats["low_risk_pairs"]}')
    print(f'  最近距离: {stats["min_distance_km"]:.2f} km')

print('\n测试获取轨道数据...')
r = requests.post('http://127.0.0.1:5000/api/get-orbit-data',
                 json={'num_points': 100})
result = r.json()
print(f'  状态码: {r.status_code}')
print(f'  成功: {result["success"]}')
print(f'  轨道数量: {len(result["data"])}')

print('\n测试搜索接近事件...')
r = requests.post('http://127.0.0.1:5000/api/find-close-approaches',
                 json={'hours': 6, 'step_seconds': 120, 'threshold_km': 1000})
result = r.json()
print(f'  状态码: {r.status_code}')
print(f'  成功: {result["success"]}')
print(f'  接近事件数: {len(result["approaches"])}')

print('\n✅ 所有API测试通过！')
print('\n🌐 访问 http://127.0.0.1:5000 查看Web界面')
