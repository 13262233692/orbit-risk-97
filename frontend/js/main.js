const API_BASE = '/api';

class OrbitRiskAnalysis {
    constructor() {
        this.heatmap = null;
        this.orbit3d = null;
        this.satellites = [];
        this.riskMatrixData = null;
        this.orbitData = null;
        this.closeApproaches = [];
        this.isAnalyzing = false;
        
        this._init();
    }
    
    _init() {
        this.heatmap = new RiskHeatmap('heatmap', 'heatmapTooltip');
        this.orbit3d = new Orbit3D('orbit3d');
        
        this._setupEventListeners();
        this._updateTime();
        setInterval(() => this._updateTime(), 1000);
    }
    
    _setupEventListeners() {
        document.getElementById('tleFile').addEventListener('change', (e) => this._handleFileUpload(e));
        document.getElementById('parseTextBtn').addEventListener('click', () => this._handleParseText());
        document.getElementById('loadSampleBtn').addEventListener('click', () => this._loadSampleData());
        document.getElementById('analyzeBtn').addEventListener('click', () => this._startAnalysis());
        
        document.querySelectorAll('.orbit-btn[data-view]').forEach(btn => {
            btn.addEventListener('click', (e) => this._handleViewChange(e));
        });
        
        document.getElementById('toggleAnimation').addEventListener('click', () => this._toggleAnimation());
    }
    
    _updateTime() {
        const now = new Date();
        const timeEl = document.getElementById('currentTime');
        if (timeEl) {
            timeEl.textContent = now.toLocaleString('zh-CN');
        }
    }
    
    async _handleFileUpload(event) {
        const file = event.target.files[0];
        if (!file) return;
        
        this._showLoading('正在解析TLE文件...');
        
        try {
            const formData = new FormData();
            formData.append('file', file);
            
            const response = await fetch(`${API_BASE}/upload-tle`, {
                method: 'POST',
                body: formData
            });
            
            const data = await response.json();
            
            if (data.success) {
                this.satellites = data.satellites;
                this._updateFileInfo(data);
                document.getElementById('analyzeBtn').disabled = false;
                document.getElementById('tleText').value = '';
            } else {
                this._showError(data.error || '上传失败');
            }
        } catch (error) {
            this._showError('网络错误: ' + error.message);
        } finally {
            this._hideLoading();
        }
    }
    
    async _handleParseText() {
        const tleText = document.getElementById('tleText').value.trim();
        if (!tleText) {
            this._showError('请输入TLE数据');
            return;
        }
        
        this._showLoading('正在解析TLE数据...');
        
        try {
            const response = await fetch(`${API_BASE}/parse-tle-text`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ tle_text: tleText })
            });
            
            const data = await response.json();
            
            if (data.success) {
                this.satellites = data.satellites;
                this._updateFileInfo(data);
                document.getElementById('analyzeBtn').disabled = false;
            } else {
                this._showError(data.error || '解析失败');
            }
        } catch (error) {
            this._showError('网络错误: ' + error.message);
        } finally {
            this._hideLoading();
        }
    }
    
    async _loadSampleData() {
        this._showLoading('正在加载示例数据...');
        
        try {
            const response = await fetch(`${API_BASE}/get-sample-tle`);
            const data = await response.json();
            
            if (data.success) {
                document.getElementById('tleText').value = data.tle_data;
                
                const parseResponse = await fetch(`${API_BASE}/parse-tle-text`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify({ tle_text: data.tle_data })
                });
                
                const parseData = await parseResponse.json();
                
                if (parseData.success) {
                    this.satellites = parseData.satellites;
                    this._updateFileInfo(parseData);
                    document.getElementById('analyzeBtn').disabled = false;
                } else {
                    this._showError(parseData.error || '解析失败');
                }
            }
        } catch (error) {
            this._showError('加载示例数据失败: ' + error.message);
        } finally {
            this._hideLoading();
        }
    }
    
    async _startAnalysis() {
        if (this.isAnalyzing) return;
        if (this.satellites.length === 0) {
            this._showError('请先上传或解析TLE数据');
            return;
        }
        
        this.isAnalyzing = true;
        document.getElementById('analyzeBtn').disabled = true;
        
        const hours = parseInt(document.getElementById('predictionHours').value) || 24;
        const stepSeconds = parseInt(document.getElementById('stepSeconds').value) || 300;
        const thresholdKm = parseInt(document.getElementById('thresholdKm').value) || 1000;
        const orbitPoints = parseInt(document.getElementById('orbitPoints').value) || 150;
        
        this._showLoading('正在计算风险矩阵...', 20);
        
        try {
            const matrixResponse = await fetch(`${API_BASE}/calculate-risk-matrix`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    hours,
                    step_seconds: stepSeconds,
                    threshold_km: thresholdKm
                })
            });
            
            const matrixData = await matrixResponse.json();
            
            if (!matrixData.success) {
                throw new Error(matrixData.error || '计算风险矩阵失败');
            }
            
            this.riskMatrixData = matrixData.data;
            this._updateProgress(50);
            
            this.heatmap.render(this.riskMatrixData);
            this._updateStatistics(this.riskMatrixData.statistics);
            this._updateProgress(70);
            
            this._showLoading('正在计算轨道数据...', 70);
            
            const orbitResponse = await fetch(`${API_BASE}/get-orbit-data`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ num_points: orbitPoints })
            });
            
            const orbitData = await orbitResponse.json();
            
            if (!orbitData.success) {
                throw new Error(orbitData.error || '获取轨道数据失败');
            }
            
            this.orbitData = orbitData.data;
            this.orbit3d.loadOrbitData(this.orbitData, this.riskMatrixData.satellite_info);
            this._updateProgress(85);
            
            this._showLoading('正在搜索接近事件...', 85);
            
            const approachesResponse = await fetch(`${API_BASE}/find-close-approaches`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    hours,
                    step_seconds: Math.min(stepSeconds, 60),
                    threshold_km: thresholdKm,
                    top_n: 20
                })
            });
            
            const approachesData = await approachesResponse.json();
            
            if (approachesData.success) {
                this.closeApproaches = approachesData.approaches;
                this._updateCloseEvents(approachesData.summary, this.closeApproaches);
            }
            
            this._updateProgress(92);
            
            this._showLoading('正在生成规避方案...', 92);
            
            try {
                const maneuverResponse = await fetch(`${API_BASE}/generate-avoidance-plan`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json'
                    },
                    body: JSON.stringify({
                        hours,
                        min_distance_km: 5,
                        risk_threshold: 0.4
                    })
                });
                
                const maneuverData = await maneuverResponse.json();
                
                if (maneuverData.success) {
                    this._updateManeuverPlan(maneuverData.plan);
                }
            } catch (maneuverError) {
                console.warn('机动规划失败:', maneuverError);
            }
            
            this._updateProgress(100);
            
        } catch (error) {
            this._showError('分析失败: ' + error.message);
        } finally {
            this._hideLoading();
            this.isAnalyzing = false;
            document.getElementById('analyzeBtn').disabled = false;
        }
    }
    
    _handleViewChange(event) {
        document.querySelectorAll('.orbit-btn[data-view]').forEach(btn => {
            btn.classList.remove('active');
        });
        event.target.classList.add('active');
        
        const view = event.target.dataset.view;
        this.orbit3d.setView(view);
    }
    
    _toggleAnimation() {
        const isAnimating = this.orbit3d.toggleAnimation();
        const btn = document.getElementById('toggleAnimation');
        btn.textContent = isAnimating ? '⏸ 暂停动画' : '▶ 继续动画';
    }
    
    _updateFileInfo(data) {
        const fileInfo = document.getElementById('fileInfo');
        fileInfo.style.display = 'block';
        fileInfo.innerHTML = `
            ✅ 成功解析 <strong>${data.satellite_count}</strong> 个目标<br>
            数据来源: ${data.satellites[0]?.epoch_str || '未知'}
        `;
        
        document.getElementById('satCount').textContent = data.satellite_count;
    }
    
    _updateStatistics(stats) {
        document.getElementById('approachCount').textContent = stats.total_pairs;
        document.getElementById('highRiskCount').textContent = stats.high_risk_pairs;
        document.getElementById('minDistance').textContent = 
            stats.min_distance_km ? stats.min_distance_km.toFixed(2) : '-';
    }
    
    _updateCloseEvents(summary, approaches) {
        const eventsContainer = document.getElementById('closeEvents');
        const eventsList = document.getElementById('eventsList');
        
        if (!approaches || approaches.length === 0) {
            eventsContainer.style.display = 'none';
            return;
        }
        
        eventsContainer.style.display = 'block';
        
        let html = '';
        approaches.slice(0, 10).forEach(app => {
            const riskClass = app.risk_level;
            const riskText = riskClass === 'high' ? '高风险' : 
                           riskClass === 'medium' ? '中风险' : '低风险';
            
            html += `
                <div class="event-item ${riskClass}">
                    <div class="event-risk risk-${riskClass}">
                        ${app.satellite1} ↔ ${app.satellite2}
                    </div>
                    <div>距离: <strong>${app.distance_km.toFixed(2)} km</strong></div>
                    <div>时间: ${app.time_str}</div>
                    <div>相对速度: ${app.relative_speed_km_s.toFixed(2)} km/s</div>
                    <div>风险值: ${(app.risk * 100).toFixed(1)}% (${riskText})</div>
                </div>
            `;
        });
        
        eventsList.innerHTML = html;
    }
    
    _updateManeuverPlan(plan) {
        const section = document.getElementById('maneuverSection');
        const summaryEl = document.getElementById('maneuverSummary');
        const listEl = document.getElementById('maneuverList');
        
        if (!plan || !plan.maneuvers || plan.maneuvers.length === 0) {
            section.style.display = 'block';
            summaryEl.innerHTML = `
                <div class="urgency urgency-low">✅ 无中高风险事件</div>
                <div>${plan?.recommendation_summary?.recommendation || '当前无需要规避的风险事件'}</div>
            `;
            listEl.innerHTML = '';
            return;
        }
        
        section.style.display = 'block';
        
        const summary = plan.recommendation_summary;
        const urgencyClass = summary.urgency_level === '紧急' ? 'urgency-high' :
                            summary.urgency_level === '高' ? 'urgency-high' :
                            summary.urgency_level === '中' ? 'urgency-medium' : 'urgency-low';
        
        summaryEl.innerHTML = `
            <div class="urgency ${urgencyClass}">⚠️ 紧急程度: ${summary.urgency_level}</div>
            <div>需执行 <strong>${summary.total_maneuvers}</strong> 次规避机动</div>
            <div>总ΔV需求: <strong>${summary.total_delta_v_m_s.toFixed(2)} m/s</strong></div>
            <div>总燃料需求: <strong>${summary.total_fuel_kg.toFixed(2)} kg</strong></div>
            <div style="margin-top: 8px; font-style: italic;">${summary.recommendation}</div>
        `;
        
        let html = '';
        plan.maneuvers.slice(0, 5).forEach((maneuver, index) => {
            const optimal = maneuver.optimal_maneuver;
            const fuel = optimal.fuel_estimate;
            const isCritical = maneuver.current_distance_km < 10;
            const distanceClass = isCritical ? 'critical' : '';
            
            html += `
                <div class="maneuver-item" data-index="${index}" onclick="app._toggleManeuverDetails(${index})">
                    <div class="maneuver-header">
                        <div class="maneuver-targets">
                            #${index + 1} ${maneuver.satellite1} ↔ ${maneuver.satellite2}
                        </div>
                        <div class="maneuver-distance">
                            距离: <span class="${distanceClass}">${maneuver.current_distance_km.toFixed(2)} km</span>
                        </div>
                    </div>
                    <div style="margin-top: 8px; font-size: 0.85rem; color: rgba(255,255,255,0.7);">
                        建议: ${optimal.type_name} | ΔV: ${optimal.delta_v_magnitude_m_s.toFixed(2)} m/s | 燃料: ${fuel.fuel_mass_kg.toFixed(2)} kg
                    </div>
                    <div class="maneuver-details" id="maneuver-details-${index}">
                        <div class="maneuver-plan optimal">
                            <div class="maneuver-plan-header">
                                <span class="maneuver-type optimal">✓ 最优方案: ${optimal.type_name}</span>
                                <span class="maneuver-dv">ΔV: ${optimal.delta_v_magnitude_m_s.toFixed(3)} m/s</span>
                            </div>
                            <div class="maneuver-desc">${optimal.description}</div>
                            <div class="maneuver-stats">
                                <div class="maneuver-stat">
                                    <div class="maneuver-stat-label">预计拉开距离</div>
                                    <div class="maneuver-stat-value">${optimal.achievable_distance.toFixed(2)} km</div>
                                </div>
                                <div class="maneuver-stat">
                                    <div class="maneuver-stat-label">燃料消耗</div>
                                    <div class="maneuver-stat-value">${fuel.fuel_mass_kg.toFixed(3)} kg (${fuel.fuel_mass_pct.toFixed(3)}%)</div>
                                </div>
                                <div class="maneuver-stat">
                                    <div class="maneuver-stat-label">执行时机</div>
                                    <div class="maneuver-stat-value">${optimal.maneuver_timing}</div>
                                </div>
                                <div class="maneuver-stat">
                                    <div class="maneuver-stat-label">接近时间</div>
                                    <div class="maneuver-stat-value">${maneuver.approach_time}</div>
                                </div>
                            </div>
                            <ul class="maneuver-actions">
                                ${maneuver.maneuver_summary.summary_points.map(p => `<li>${p}</li>`).join('')}
                            </ul>
                        </div>
                        ${maneuver.alternative_maneuvers && maneuver.alternative_maneuvers.length > 0 ? `
                        <div class="alternative-maneuvers">
                            <div class="alternative-maneuvers-title">备选方案:</div>
                            ${maneuver.alternative_maneuvers.map(alt => `
                                <div class="alternative-maneuver">
                                    <span>${alt.type_name}</span>
                                    <span class="maneuver-dv">ΔV: ${alt.delta_v_magnitude_m_s.toFixed(2)} m/s</span>
                                </div>
                            `).join('')}
                        </div>
                        ` : ''}
                    </div>
                </div>
            `;
        });
        
        listEl.innerHTML = html;
    }
    
    _toggleManeuverDetails(index) {
        const item = document.querySelector(`.maneuver-item[data-index="${index}"]`);
        if (item) {
            item.classList.toggle('expanded');
        }
    }
    
    _showLoading(text, progress = 0) {
        document.getElementById('loading').classList.add('active');
        document.getElementById('loadingText').textContent = text;
        document.getElementById('progressFill').style.width = progress + '%';
    }
    
    _updateProgress(progress) {
        document.getElementById('progressFill').style.width = progress + '%';
    }
    
    _hideLoading() {
        document.getElementById('loading').classList.remove('active');
    }
    
    _showError(message) {
        const errorEl = document.getElementById('errorMessage');
        errorEl.textContent = '❌ ' + message;
        errorEl.classList.add('active');
        
        setTimeout(() => {
            errorEl.classList.remove('active');
        }, 5000);
    }
}

document.addEventListener('DOMContentLoaded', () => {
    window.app = new OrbitRiskAnalysis();
});
