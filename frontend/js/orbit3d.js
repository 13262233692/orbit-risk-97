class Orbit3D {
    constructor(containerId) {
        this.container = document.getElementById(containerId);
        this.scene = null;
        this.camera = null;
        this.renderer = null;
        this.controls = null;
        this.earth = null;
        this.orbitLines = [];
        this.satelliteMeshes = [];
        this.satelliteData = [];
        this.animationId = null;
        this.isAnimating = true;
        this.scaleFactor = 0.0001;
        this.earthRadius = 6378.137;
        this.currentView = 'all';
        this.highRiskIndices = new Set();
        this.time = 0;
        this.simulationSpeed = 1;
        
        this._init();
        this._animate();
    }
    
    _init() {
        const width = this.container.clientWidth;
        const height = this.container.clientHeight;
        
        this.scene = new THREE.Scene();
        this.scene.background = new THREE.Color(0x050a14);
        
        this.camera = new THREE.PerspectiveCamera(60, width / height, 0.1, 10000);
        this.camera.position.set(0, 300, 500);
        
        this.renderer = new THREE.WebGLRenderer({ antialias: true });
        this.renderer.setSize(width, height);
        this.renderer.setPixelRatio(window.devicePixelRatio);
        this.container.appendChild(this.renderer.domElement);
        
        this._addLights();
        this._createEarth();
        this._createStars();
        this._addOrbitControls();
        
        window.addEventListener('resize', () => this._onResize());
    }
    
    _addLights() {
        const ambientLight = new THREE.AmbientLight(0x404040, 0.5);
        this.scene.add(ambientLight);
        
        const directionalLight = new THREE.DirectionalLight(0xffffff, 1);
        directionalLight.position.set(500, 300, 500);
        this.scene.add(directionalLight);
        
        const pointLight = new THREE.PointLight(0x00d4ff, 0.5, 1000);
        pointLight.position.set(0, 0, 0);
        this.scene.add(pointLight);
    }
    
    _createEarth() {
        const geometry = new THREE.SphereGeometry(this.earthRadius * this.scaleFactor * 10, 64, 64);
        
        const canvas = document.createElement('canvas');
        canvas.width = 512;
        canvas.height = 256;
        const ctx = canvas.getContext('2d');
        
        const gradient = ctx.createLinearGradient(0, 0, 0, 256);
        gradient.addColorStop(0, '#0a2463');
        gradient.addColorStop(0.3, '#1e5f8f');
        gradient.addColorStop(0.5, '#3e89a2');
        gradient.addColorStop(0.7, '#1e5f8f');
        gradient.addColorStop(1, '#0a2463');
        
        ctx.fillStyle = gradient;
        ctx.fillRect(0, 0, 512, 256);
        
        ctx.fillStyle = '#2d8f6f';
        this._drawContinent(ctx, 100, 80, 60, 40);
        this._drawContinent(ctx, 250, 60, 80, 50);
        this._drawContinent(ctx, 380, 100, 70, 40);
        this._drawContinent(ctx, 150, 150, 50, 30);
        this._drawContinent(ctx, 320, 150, 60, 35);
        
        const texture = new THREE.CanvasTexture(canvas);
        const material = new THREE.MeshPhongMaterial({
            map: texture,
            specular: new THREE.Color(0x333333),
            shininess: 5,
            transparent: true,
            opacity: 0.95
        });
        
        this.earth = new THREE.Mesh(geometry, material);
        this.scene.add(this.earth);
        
        const atmosphereGeometry = new THREE.SphereGeometry(this.earthRadius * this.scaleFactor * 10.5, 64, 64);
        const atmosphereMaterial = new THREE.MeshPhongMaterial({
            color: 0x00d4ff,
            transparent: true,
            opacity: 0.1,
            side: THREE.BackSide
        });
        const atmosphere = new THREE.Mesh(atmosphereGeometry, atmosphereMaterial);
        this.scene.add(atmosphere);
        
        const gridGeometry = new THREE.SphereGeometry(this.earthRadius * this.scaleFactor * 10.02, 32, 32);
        const gridMaterial = new THREE.MeshBasicMaterial({
            color: 0x00d4ff,
            wireframe: true,
            transparent: true,
            opacity: 0.1
        });
        const grid = new THREE.Mesh(gridGeometry, gridMaterial);
        this.scene.add(grid);
    }
    
    _drawContinent(ctx, x, y, w, h) {
        ctx.beginPath();
        ctx.ellipse(x, y, w, h, 0, 0, Math.PI * 2);
        ctx.fill();
    }
    
    _createStars() {
        const starsGeometry = new THREE.BufferGeometry();
        const starsMaterial = new THREE.PointsMaterial({
            color: 0xffffff,
            size: 0.5,
            transparent: true,
            opacity: 0.8
        });
        
        const starsVertices = [];
        for (let i = 0; i < 5000; i++) {
            const x = (Math.random() - 0.5) * 2000;
            const y = (Math.random() - 0.5) * 2000;
            const z = (Math.random() - 0.5) * 2000;
            starsVertices.push(x, y, z);
        }
        
        starsGeometry.setAttribute('position', new THREE.Float32BufferAttribute(starsVertices, 3));
        const stars = new THREE.Points(starsGeometry, starsMaterial);
        this.scene.add(stars);
    }
    
    _addOrbitControls() {
        let isDragging = false;
        let previousMousePosition = { x: 0, y: 0 };
        let spherical = { theta: Math.PI / 4, phi: Math.PI / 3, radius: 600 };
        
        const updateCameraPosition = () => {
            this.camera.position.x = spherical.radius * Math.sin(spherical.phi) * Math.cos(spherical.theta);
            this.camera.position.y = spherical.radius * Math.cos(spherical.phi);
            this.camera.position.z = spherical.radius * Math.sin(spherical.phi) * Math.sin(spherical.theta);
            this.camera.lookAt(0, 0, 0);
        };
        
        updateCameraPosition();
        
        this.container.addEventListener('mousedown', (e) => {
            isDragging = true;
            previousMousePosition = { x: e.clientX, y: e.clientY };
        });
        
        this.container.addEventListener('mousemove', (e) => {
            if (!isDragging) return;
            
            const deltaX = e.clientX - previousMousePosition.x;
            const deltaY = e.clientY - previousMousePosition.y;
            
            spherical.theta -= deltaX * 0.01;
            spherical.phi = Math.max(0.1, Math.min(Math.PI - 0.1, spherical.phi + deltaY * 0.01));
            
            updateCameraPosition();
            previousMousePosition = { x: e.clientX, y: e.clientY };
        });
        
        this.container.addEventListener('mouseup', () => {
            isDragging = false;
        });
        
        this.container.addEventListener('mouseleave', () => {
            isDragging = false;
        });
        
        this.container.addEventListener('wheel', (e) => {
            e.preventDefault();
            spherical.radius = Math.max(100, Math.min(2000, spherical.radius + e.deltaY * 0.5));
            updateCameraPosition();
        });
    }
    
    loadOrbitData(orbitData, satelliteInfo = []) {
        this._clearOrbits();
        this.satelliteData = orbitData;
        
        this.highRiskIndices.clear();
        satelliteInfo.forEach((sat, index) => {
            if (sat.risk_level === 'high' || sat.risk_level === 'medium') {
                this.highRiskIndices.add(index);
            }
        });
        
        orbitData.forEach((sat, index) => {
            const isHighRisk = this.highRiskIndices.has(index);
            this._createOrbitLine(sat, index, isHighRisk);
            this._createSatellite(sat, index, isHighRisk);
        });
        
        this._updateView();
    }
    
    _createOrbitLine(sat, index, isHighRisk) {
        const points = sat.orbit_points;
        if (!points || points.length < 2) return;
        
        const geometry = new THREE.BufferGeometry();
        const vertices = [];
        
        for (const point of points) {
            vertices.push(
                point[0] * this.scaleFactor * 10,
                point[2] * this.scaleFactor * 10,
                -point[1] * this.scaleFactor * 10
            );
        }
        
        geometry.setAttribute('position', new THREE.Float32BufferAttribute(vertices, 3));
        
        const color = new THREE.Color(sat.color);
        const material = new THREE.LineBasicMaterial({
            color: color,
            transparent: true,
            opacity: isHighRisk ? 0.8 : 0.4,
            linewidth: isHighRisk ? 2 : 1
        });
        
        const line = new THREE.Line(geometry, material);
        line.userData = { index, isHighRisk };
        this.scene.add(line);
        this.orbitLines.push(line);
    }
    
    _createSatellite(sat, index, isHighRisk) {
        const geometry = new THREE.SphereGeometry(isHighRisk ? 2 : 1.5, 16, 16);
        const color = new THREE.Color(sat.color);
        const material = new THREE.MeshBasicMaterial({ color: color });
        
        const mesh = new THREE.Mesh(geometry, material);
        
        const glowGeometry = new THREE.SphereGeometry(isHighRisk ? 4 : 3, 16, 16);
        const glowMaterial = new THREE.MeshBasicMaterial({
            color: color,
            transparent: true,
            opacity: 0.3
        });
        const glow = new THREE.Mesh(glowGeometry, glowMaterial);
        mesh.add(glow);
        
        if (sat.current_position) {
            mesh.position.set(
                sat.current_position[0] * this.scaleFactor * 10,
                sat.current_position[2] * this.scaleFactor * 10,
                -sat.current_position[1] * this.scaleFactor * 10
            );
        }
        
        mesh.userData = { 
            index, 
            isHighRisk,
            satData: sat,
            orbitPoints: sat.orbit_points,
            currentIndex: 0
        };
        
        this.scene.add(mesh);
        this.satelliteMeshes.push(mesh);
    }
    
    _clearOrbits() {
        this.orbitLines.forEach(line => {
            this.scene.remove(line);
            line.geometry.dispose();
            line.material.dispose();
        });
        this.orbitLines = [];
        
        this.satelliteMeshes.forEach(mesh => {
            this.scene.remove(mesh);
            mesh.geometry.dispose();
            mesh.material.dispose();
        });
        this.satelliteMeshes = [];
    }
    
    setView(view) {
        this.currentView = view;
        this._updateView();
    }
    
    _updateView() {
        this.orbitLines.forEach(line => {
            const { isHighRisk } = line.userData;
            
            switch (this.currentView) {
                case 'all':
                    line.visible = true;
                    break;
                case 'high':
                    line.visible = isHighRisk;
                    break;
                case 'none':
                    line.visible = false;
                    break;
            }
        });
        
        this.satelliteMeshes.forEach(mesh => {
            const { isHighRisk } = mesh.userData;
            
            switch (this.currentView) {
                case 'all':
                    mesh.visible = true;
                    break;
                case 'high':
                    mesh.visible = isHighRisk;
                    break;
                case 'none':
                    mesh.visible = false;
                    break;
            }
        });
    }
    
    toggleAnimation() {
        this.isAnimating = !this.isAnimating;
        return this.isAnimating;
    }
    
    setSimulationSpeed(speed) {
        this.simulationSpeed = speed;
    }
    
    _animate() {
        this.animationId = requestAnimationFrame(() => this._animate());
        
        if (this.earth) {
            this.earth.rotation.y += 0.001 * this.simulationSpeed;
        }
        
        if (this.isAnimating && this.satelliteMeshes.length > 0) {
            this.time += 0.005 * this.simulationSpeed;
            
            this.satelliteMeshes.forEach(mesh => {
                const { orbitPoints } = mesh.userData;
                if (!orbitPoints || orbitPoints.length < 2) return;
                
                const numPoints = orbitPoints.length;
                const index = Math.floor((this.time * 50 + mesh.userData.index * 10) % numPoints);
                const nextIndex = (index + 1) % numPoints;
                
                const t = ((this.time * 50 + mesh.userData.index * 10) % numPoints) - index;
                
                const p1 = orbitPoints[index];
                const p2 = orbitPoints[nextIndex];
                
                const x = p1[0] + (p2[0] - p1[0]) * t;
                const y = p1[1] + (p2[1] - p1[1]) * t;
                const z = p1[2] + (p2[2] - p1[2]) * t;
                
                mesh.position.set(
                    x * this.scaleFactor * 10,
                    z * this.scaleFactor * 10,
                    -y * this.scaleFactor * 10
                );
            });
        }
        
        this._updateTimeDisplay();
        this.renderer.render(this.scene, this.camera);
    }
    
    _updateTimeDisplay() {
        const now = new Date();
        const timeElement = document.getElementById('currentTime');
        if (timeElement) {
            timeElement.textContent = now.toLocaleString('zh-CN');
        }
    }
    
    _onResize() {
        const width = this.container.clientWidth;
        const height = this.container.clientHeight;
        
        this.camera.aspect = width / height;
        this.camera.updateProjectionMatrix();
        this.renderer.setSize(width, height);
    }
    
    dispose() {
        if (this.animationId) {
            cancelAnimationFrame(this.animationId);
        }
        this._clearOrbits();
        this.renderer.dispose();
    }
}
