class RiskHeatmap {
    constructor(canvasId, tooltipId) {
        this.canvas = document.getElementById(canvasId);
        this.ctx = this.canvas.getContext('2d');
        this.tooltip = document.getElementById(tooltipId);
        this.data = null;
        this.cellSize = 40;
        this.margin = 80;
        this.hoveredCell = null;
        
        this._setupEvents();
    }
    
    _setupEvents() {
        this.canvas.addEventListener('mousemove', (e) => this._onMouseMove(e));
        this.canvas.addEventListener('mouseleave', () => this._onMouseLeave());
    }
    
    render(matrixData) {
        this.data = matrixData;
        const n = matrixData.satellite_names.length;
        
        this.cellSize = Math.max(25, Math.min(50, Math.floor((800 - this.margin * 2) / n)));
        const width = this.margin * 2 + n * this.cellSize;
        const height = this.margin * 2 + n * this.cellSize;
        
        this.canvas.width = width;
        this.canvas.height = height;
        
        this.ctx.clearRect(0, 0, width, height);
        
        this._drawGrid(n);
        this._drawLabels(n, matrixData.satellite_names);
        this._drawCells(n, matrixData);
    }
    
    _drawGrid(n) {
        this.ctx.strokeStyle = 'rgba(255, 255, 255, 0.2)';
        this.ctx.lineWidth = 1;
        
        for (let i = 0; i <= n; i++) {
            const x = this.margin + i * this.cellSize;
            const y = this.margin + i * this.cellSize;
            
            this.ctx.beginPath();
            this.ctx.moveTo(x, this.margin);
            this.ctx.lineTo(x, this.margin + n * this.cellSize);
            this.ctx.stroke();
            
            this.ctx.beginPath();
            this.ctx.moveTo(this.margin, y);
            this.ctx.lineTo(this.margin + n * this.cellSize, y);
            this.ctx.stroke();
        }
        
        this.ctx.strokeStyle = 'rgba(0, 212, 255, 0.8)';
        this.ctx.lineWidth = 2;
        this.ctx.strokeRect(this.margin, this.margin, n * this.cellSize, n * this.cellSize);
    }
    
    _drawLabels(n, names) {
        this.ctx.fillStyle = '#ffffff';
        this.ctx.font = '11px "Segoe UI", sans-serif';
        this.ctx.textAlign = 'right';
        this.ctx.textBaseline = 'middle';
        
        for (let i = 0; i < n; i++) {
            const y = this.margin + i * this.cellSize + this.cellSize / 2;
            this.ctx.fillText(names[i], this.margin - 10, y);
        }
        
        this.ctx.save();
        this.ctx.textAlign = 'left';
        for (let i = 0; i < n; i++) {
            const x = this.margin + i * this.cellSize + this.cellSize / 2;
            this.ctx.save();
            this.ctx.translate(x, this.margin - 10);
            this.ctx.rotate(-Math.PI / 4);
            this.ctx.fillText(names[i], 0, 0);
            this.ctx.restore();
        }
        this.ctx.restore();
    }
    
    _drawCells(n, matrixData) {
        for (let i = 0; i < n; i++) {
            for (let j = 0; j < n; j++) {
                const x = this.margin + j * this.cellSize;
                const y = this.margin + i * this.cellSize;
                
                if (i === j) {
                    this.ctx.fillStyle = '#2a2a3a';
                } else {
                    const risk = matrixData.risk_matrix[i][j];
                    const dist = matrixData.min_distance_matrix[i][j];
                    
                    if (dist === Infinity || dist === 'Infinity') {
                        this.ctx.fillStyle = '#1a3a5c';
                    } else {
                        this.ctx.fillStyle = this._riskToColor(risk);
                    }
                }
                
                this.ctx.fillRect(x + 1, y + 1, this.cellSize - 2, this.cellSize - 2);
                
                if (i !== j && matrixData.risk_matrix[i][j] > 0.4) {
                    this.ctx.fillStyle = '#ffffff';
                    this.ctx.font = 'bold 10px Arial';
                    this.ctx.textAlign = 'center';
                    this.ctx.textBaseline = 'middle';
                    const riskVal = matrixData.risk_matrix[i][j].toFixed(2);
                    this.ctx.fillText(riskVal, x + this.cellSize / 2, y + this.cellSize / 2);
                }
            }
        }
    }
    
    _riskToColor(risk) {
        if (risk <= 0) return '#1a3a5c';
        
        risk = Math.min(Math.max(risk, 0), 1);
        
        let r, g, b;
        if (risk < 0.2) {
            const t = risk / 0.2;
            r = Math.floor(10 + 40 * t);
            g = Math.floor(50 + 150 * t);
            b = Math.floor(80 + 40 * t);
        } else if (risk < 0.4) {
            const t = (risk - 0.2) / 0.2;
            r = Math.floor(50 + 150 * t);
            g = Math.floor(200 - 50 * t);
            b = Math.floor(120 - 40 * t);
        } else if (risk < 0.7) {
            const t = (risk - 0.4) / 0.3;
            r = Math.floor(200 + 55 * t);
            g = Math.floor(150 - 50 * t);
            b = Math.floor(80 - 40 * t);
        } else {
            const t = (risk - 0.7) / 0.3;
            r = 255;
            g = Math.floor(100 - 60 * t);
            b = Math.floor(40 - 20 * t);
        }
        
        return `rgb(${r}, ${g}, ${b})`;
    }
    
    _onMouseMove(e) {
        if (!this.data) return;
        
        const rect = this.canvas.getBoundingClientRect();
        const x = e.clientX - rect.left;
        const y = e.clientY - rect.top;
        
        const n = this.data.satellite_names.length;
        const col = Math.floor((x - this.margin) / this.cellSize);
        const row = Math.floor((y - this.margin) / this.cellSize);
        
        if (row >= 0 && row < n && col >= 0 && col < n) {
            this.hoveredCell = { row, col };
            this._showTooltip(e, row, col);
        } else {
            this.hoveredCell = null;
            this._hideTooltip();
        }
    }
    
    _onMouseLeave() {
        this.hoveredCell = null;
        this._hideTooltip();
    }
    
    _showTooltip(e, row, col) {
        const name1 = this.data.satellite_names[row];
        const name2 = this.data.satellite_names[col];
        const risk = this.data.risk_matrix[row][col];
        const dist = this.data.min_distance_matrix[row][col];
        
        let riskClass = 'risk-low';
        let riskText = '无风险';
        if (risk >= 0.7) {
            riskClass = 'risk-high';
            riskText = '高风险';
        } else if (risk >= 0.4) {
            riskClass = 'risk-medium';
            riskText = '中风险';
        } else if (risk > 0) {
            riskClass = 'risk-low';
            riskText = '低风险';
        }
        
        let distText = dist === Infinity || dist === 'Infinity' ? 'N/A' : dist.toFixed(2) + ' km';
        
        this.tooltip.innerHTML = `
            <div class="sat-name">${name1} ↔ ${name2}</div>
            <div>风险值: <span class="risk-value ${riskClass}">${risk.toFixed(4)}</span></div>
            <div>风险等级: <span class="${riskClass}">${riskText}</span></div>
            <div>最近距离: ${distText}</div>
        `;
        
        const container = document.getElementById('heatmap-container');
        const containerRect = container.getBoundingClientRect();
        
        this.tooltip.style.left = (e.clientX - containerRect.left + 15) + 'px';
        this.tooltip.style.top = (e.clientY - containerRect.top + 15) + 'px';
        this.tooltip.classList.add('visible');
    }
    
    _hideTooltip() {
        this.tooltip.classList.remove('visible');
    }
}
