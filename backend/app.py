import os
import json
import tempfile
from datetime import datetime, timedelta
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS

from modules.tle_parser import TLEParser
from modules.sgp4_propagator import SGP4Propagator
from modules.proximity_analyzer import ProximityAnalyzer
from modules.risk_matrix import RiskMatrix
from modules.maneuver_planner import ManeuverPlanner

app = Flask(__name__, static_folder='../frontend', static_url_path='')
CORS(app)

current_parser = None
current_propagator = None
current_analyzer = None
current_risk_matrix = None
current_maneuver_planner = None
current_matrix_data = None
current_orbit_data = None
current_approaches = None


@app.route('/')
def index():
    return send_from_directory('../frontend', 'index.html')


@app.route('/api/upload-tle', methods=['POST'])
def upload_tle():
    global current_parser, current_propagator, current_analyzer, current_risk_matrix, current_maneuver_planner
    
    try:
        if 'file' not in request.files:
            return jsonify({'error': 'No file uploaded'}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        file_content = file.read().decode('utf-8')
        
        current_parser = TLEParser()
        satellites = current_parser.parse_file(file_content)
        
        if not satellites:
            return jsonify({'error': 'No valid TLE data found in file'}), 400
        
        current_propagator = SGP4Propagator(satellites)
        current_analyzer = ProximityAnalyzer(current_propagator)
        current_risk_matrix = RiskMatrix(current_analyzer)
        current_maneuver_planner = ManeuverPlanner(current_propagator)
        
        sat_info = []
        for sat in satellites:
            sat_info.append({
                'name': sat['name'],
                'norad_id': sat['norad_id'],
                'inclination': sat['inclination'],
                'altitude_km': float(sat['altitude_km']),
                'period_minutes': float(sat['period_minutes']),
                'eccentricity': sat['eccentricity'],
                'epoch_str': sat['epoch_str']
            })
        
        return jsonify({
            'success': True,
            'message': f'Successfully parsed {len(satellites)} satellites',
            'satellite_count': len(satellites),
            'satellites': sat_info
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/parse-tle-text', methods=['POST'])
def parse_tle_text():
    global current_parser, current_propagator, current_analyzer, current_risk_matrix, current_maneuver_planner
    
    try:
        data = request.get_json()
        if not data or 'tle_text' not in data:
            return jsonify({'error': 'No TLE text provided'}), 400
        
        file_content = data['tle_text']
        
        current_parser = TLEParser()
        satellites = current_parser.parse_file(file_content)
        
        if not satellites:
            return jsonify({'error': 'No valid TLE data found'}), 400
        
        current_propagator = SGP4Propagator(satellites)
        current_analyzer = ProximityAnalyzer(current_propagator)
        current_risk_matrix = RiskMatrix(current_analyzer)
        current_maneuver_planner = ManeuverPlanner(current_propagator)
        
        sat_info = []
        for sat in satellites:
            sat_info.append({
                'name': sat['name'],
                'norad_id': sat['norad_id'],
                'inclination': sat['inclination'],
                'altitude_km': float(sat['altitude_km']),
                'period_minutes': float(sat['period_minutes']),
                'eccentricity': sat['eccentricity'],
                'epoch_str': sat['epoch_str']
            })
        
        return jsonify({
            'success': True,
            'message': f'Successfully parsed {len(satellites)} satellites',
            'satellite_count': len(satellites),
            'satellites': sat_info
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/calculate-risk-matrix', methods=['POST'])
def calculate_risk_matrix():
    global current_matrix_data
    
    try:
        if current_risk_matrix is None:
            return jsonify({'error': 'No TLE data loaded. Please upload TLE file first.'}), 400
        
        data = request.get_json() or {}
        hours = data.get('hours', 24)
        step_seconds = data.get('step_seconds', 300)
        threshold_km = data.get('threshold_km', 1000)
        
        start_time = datetime.now()
        end_time = start_time + timedelta(hours=hours)
        
        def progress_callback(current, total):
            pass
        
        current_matrix_data = current_risk_matrix.generate_risk_matrix(
            start_time, end_time, step_seconds, threshold_km
        )
        
        return jsonify({
            'success': True,
            'data': current_matrix_data
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/get-orbit-data', methods=['POST'])
def get_orbit_data():
    global current_orbit_data
    
    try:
        if current_risk_matrix is None:
            return jsonify({'error': 'No TLE data loaded'}), 400
        
        data = request.get_json() or {}
        num_points = data.get('num_points', 150)
        
        current_orbit_data = current_risk_matrix.get_orbit_data_for_3d(num_points)
        
        return jsonify({
            'success': True,
            'data': current_orbit_data
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/find-close-approaches', methods=['POST'])
def find_close_approaches():
    try:
        if current_analyzer is None:
            return jsonify({'error': 'No TLE data loaded'}), 400
        
        data = request.get_json() or {}
        hours = data.get('hours', 24)
        step_seconds = data.get('step_seconds', 60)
        threshold_km = data.get('threshold_km', 1000)
        top_n = data.get('top_n', 20)
        
        start_time = datetime.now()
        end_time = start_time + timedelta(hours=hours)
        
        approaches = current_analyzer.find_all_close_approaches(
            start_time, end_time, step_seconds, threshold_km
        )
        
        summary = current_analyzer.get_conjunction_summary(approaches, top_n)
        
        serializable_approaches = []
        for app in approaches[:top_n]:
            serializable_approaches.append({
                'satellite1': app['satellite1'],
                'satellite2': app['satellite2'],
                'norad_id1': app['norad_id1'],
                'norad_id2': app['norad_id2'],
                'time_str': app['time_str'],
                'distance_km': app['distance_km'],
                'relative_speed_km_s': app['relative_speed_km_s'],
                'risk': app['risk'],
                'risk_level': app['risk_level']
            })
        
        return jsonify({
            'success': True,
            'approaches': serializable_approaches,
            'summary': summary
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/get-approach-details', methods=['POST'])
def get_approach_details():
    try:
        if current_matrix_data is None:
            return jsonify({'error': 'Risk matrix not calculated'}), 400
        
        data = request.get_json()
        sat1_idx = data.get('sat1_idx')
        sat2_idx = data.get('sat2_idx')
        
        if sat1_idx is None or sat2_idx is None:
            return jsonify({'error': 'Satellite indices required'}), 400
        
        details = current_risk_matrix.get_approach_details(
            current_matrix_data, sat1_idx, sat2_idx
        )
        
        return jsonify({
            'success': True,
            'details': details
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/get-distance-history', methods=['POST'])
def get_distance_history():
    try:
        if current_risk_matrix is None:
            return jsonify({'error': 'No TLE data loaded'}), 400
        
        data = request.get_json()
        sat1_idx = data.get('sat1_idx')
        sat2_idx = data.get('sat2_idx')
        hours = data.get('hours', 24)
        step_seconds = data.get('step_seconds', 60)
        
        if sat1_idx is None or sat2_idx is None:
            return jsonify({'error': 'Satellite indices required'}), 400
        
        start_time = datetime.now()
        end_time = start_time + timedelta(hours=hours)
        
        history = current_risk_matrix.get_time_series_data(
            sat1_idx, sat2_idx, start_time, end_time, step_seconds
        )
        
        return jsonify({
            'success': True,
            'data': history
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/get-sample-tle', methods=['GET'])
def get_sample_tle():
    sample_tle = """ISS (ZARYA)
1 25544U 98067A   24001.50000000  .00016717  00000-0  10270-3 0  9993
2 25544  51.6400 208.9163 0006703  35.7657 324.4139 15.49942699  1234
STARLINK-1007
1 44713U 19074A   24001.50000000  .00001234  00000-0  54321-4 0  9999
2 44713  53.0000  90.0000 0001000  90.0000 270.0000 15.05000000 12345
STARLINK-1008
1 44714U 19074B   24001.50000000  .00001235  00000-0  54322-4 0  9998
2 44714  53.0000  90.1000 0001001  90.0000 270.1000 15.05000000 12346
STARLINK-1009
1 44715U 19074C   24001.50000000  .00001236  00000-0  54323-4 0  9997
2 44715  53.0000  90.2000 0001002  90.0000 270.2000 15.05000000 12347
GPS BIIR-2
1 24876U 97035A   24001.50000000  .00000012  00000-0  11111-4 0  9991
2 24876  55.0000 120.0000 0050000 250.0000 110.0000  2.00567890 12345
TERRA
1 25994U 99068A   24001.50000000  .00000123  00000-0  22222-4 0  9995
2 25994  98.2000 280.0000 0001234  90.0000 270.0000 14.56789012 34567
AQUA
1 27424U 02022A   24001.50000000  .00000124  00000-0  22223-4 0  9994
2 27424  98.2000 190.0000 0001235  90.0000 270.0000 14.56789012 34568
NOAA 19
1 33591U 09005A   24001.50000000  .00000015  00000-0  33333-4 0  9992
2 33591  99.1500  50.0000 0014000  80.0000 280.0000 14.12345678 45678
METEOR M2
1 42025U 19012A   24001.50000000  .00000016  00000-0  33334-4 0  9990
2 42025  98.7000 180.0000 0001000  90.0000 270.0000 14.20000000 12345
Tiangong
1 48274U 21035A   24001.50000000  .00010000  00000-0  44444-3 0  9996
2 48274  41.4700 180.0000 0005000  90.0000 270.0000 15.70000000 12345
HUBBLE SPACE TELESCOPE
1 20580U 90037B   24001.50000000  .00000789  00000-0  55555-4 0  9993
2 20580  28.4700 150.0000 0002800  85.0000 275.0000 15.09000000 123456
LANDSAT 9
1 49260U 21088A   24001.50000000  .00000123  00000-0  66666-4 0  9999
2 49260  98.2000 200.0000 0001000  90.0000 270.0000 14.56789012 12345
"""
    return jsonify({
        'success': True,
        'tle_data': sample_tle
    })


@app.route('/api/generate-avoidance-plan', methods=['POST'])
def generate_avoidance_plan():
    global current_maneuver_planner, current_approaches
    
    try:
        if current_maneuver_planner is None:
            return jsonify({'error': 'No TLE data loaded'}), 400
        
        data = request.get_json() or {}
        min_distance_km = data.get('min_distance_km', 5)
        risk_threshold = data.get('risk_threshold', 0.4)
        
        if current_approaches is None:
            hours = data.get('hours', 24)
            step_seconds = data.get('step_seconds', 60)
            threshold_km = data.get('threshold_km', 1000)
            
            start_time = datetime.now()
            end_time = start_time + timedelta(hours=hours)
            
            approaches = current_analyzer.find_all_close_approaches(
                start_time, end_time, step_seconds, threshold_km
            )
        else:
            approaches = current_approaches
        
        high_risk_approaches = [
            app for app in approaches 
            if app.get('risk', 0) >= risk_threshold
        ]
        
        avoidance_plan = current_maneuver_planner.generate_avoidance_plan(
            high_risk_approaches, min_distance_km
        )
        
        return jsonify({
            'success': True,
            'plan': avoidance_plan
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/plan-single-maneuver', methods=['POST'])
def plan_single_maneuver():
    global current_maneuver_planner
    
    try:
        if current_maneuver_planner is None:
            return jsonify({'error': 'No TLE data loaded'}), 400
        
        data = request.get_json()
        sat1_idx = data.get('sat1_idx')
        sat2_idx = data.get('sat2_idx')
        approach_time_str = data.get('approach_time')
        min_distance_km = data.get('min_distance_km', 5)
        maneuver_type = data.get('maneuver_type', 'optimal')
        
        if sat1_idx is None or sat2_idx is None:
            return jsonify({'error': 'Satellite indices required'}), 400
        
        if approach_time_str:
            approach_time = datetime.strptime(approach_time_str, '%Y-%m-%d %H:%M:%S')
        else:
            approach_time = datetime.now() + timedelta(hours=1)
        
        maneuver_plan = current_maneuver_planner.plan_avoidance_maneuver(
            sat1_idx, sat2_idx, approach_time, min_distance_km, maneuver_type
        )
        
        if maneuver_plan is None:
            return jsonify({'error': 'Could not generate maneuver plan'}), 400
        
        return jsonify({
            'success': True,
            'maneuver': maneuver_plan
        })
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/health', methods=['GET'])
def health_check():
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    })


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
