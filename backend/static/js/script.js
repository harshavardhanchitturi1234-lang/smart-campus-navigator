let map, routeLayer, startMarker, endMarker, personMarker;
let allBuildings = {};
let currentRoute = null;
let animationTimer = null;

const BACKEND_URL = window.location.origin;
const CAMPUS_WIDTH = 1000;
const CAMPUS_HEIGHT = 1000;
const CAMPUS_BOUNDS = [[0, 0], [CAMPUS_HEIGHT, CAMPUS_WIDTH]];

function toLatLng(x, y) {
    return [(CAMPUS_HEIGHT - y), x];
}

document.addEventListener("DOMContentLoaded", async () => {
    initMap();
    await fetchCampusData();
    setupEventHandlers();
});

function initMap() {
    map = L.map('map', {
        crs: L.CRS.Simple,
        zoomControl: false,
        attributionControl: false,
        minZoom: 0,
        maxZoom: 3,
        maxBounds: CAMPUS_BOUNDS,
        maxBoundsViscosity: 0.9,
        zoomAnimation: true
    });

    const zoomCtrl = L.control.zoom({ position: 'bottomright' });
    map.addControl(zoomCtrl);
    setTimeout(() => {
        const mapZoomBox = document.querySelector('.leaflet-control-zoom');
        if (mapZoomBox) {
            document.getElementById('zoom-container').appendChild(mapZoomBox);
            mapZoomBox.style.border = 'none';
            mapZoomBox.style.boxShadow = 'none';
        }
    }, 100);

    L.imageOverlay('/static/img/campus_layout.svg', CAMPUS_BOUNDS).addTo(map);
    map.fitBounds(CAMPUS_BOUNDS, { padding: [20, 20] });
}

// Map Building Type to Icon & Color
function getMarkerStyle(type) {
    const t = (type || "").toLowerCase();
    if (t.includes('library')) return { icon: 'local_library', bg: '#2563eb' }; // blue
    if (t.includes('hostel') || t.includes('residential')) return { icon: 'hotel', bg: '#ca8a04' }; // yellow
    if (t.includes('lab') || t.includes('science')) return { icon: 'science', bg: '#16a34a' }; // green
    if (t.includes('cafeteria') || t.includes('food')) return { icon: 'restaurant', bg: '#f97316' }; // orange
    if (t.includes('admin') || t.includes('security')) return { icon: 'admin_panel_settings', bg: '#64748b' }; // grey
    if (t.includes('hospital') || t.includes('medical')) return { icon: 'local_hospital', bg: '#dc2626' }; // red
    return { icon: 'business', bg: '#dc2626' }; // default red
}

async function fetchCampusData() {
    try {
        const response = await fetch(`${BACKEND_URL}/buildings`);
        const json = await response.json();
        allBuildings = (json.data && Object.keys(json.data).length > 0) ? json.data : json;
        plotBuildings();
    } catch (err) {
        console.error("Failed to fetch graph data:", err);
    }
}

function plotBuildings() {
    const latLngs = [];

    Object.entries(allBuildings).forEach(([id, b]) => {
        if (!b.coordinates) return;

        const pos = toLatLng(b.coordinates.x, b.coordinates.y);
        latLngs.push(pos);

        const style = getMarkerStyle(b.type);
        const iconHtml = `
            <div class="poi-icon-bg" style="background-color: ${style.bg};">
                <span class="material-symbols-outlined">${style.icon}</span>
            </div>
        `;

        const customIcon = L.divIcon({
            className: 'poi-marker',
            html: iconHtml,
            iconSize: [36, 42],
            iconAnchor: [18, 42]
        });

        const marker = L.marker(pos, { icon: customIcon }).addTo(map);

        // Tooltip hover effect mimicking Google Maps desktop
        marker.bindTooltip(b.name, {
            direction: 'top',
            offset: [0, -38],
            className: 'elegant-tooltip'
        });

        marker.on('click', () => {
            map.flyTo(pos, 2, { duration: 0.8, easeLinearity: 0.1 });
            showBuildingDetails(id, b);
        });
    });
}

function showBuildingDetails(id, building) {
    const card = document.getElementById('building-details');
    card.dataset.id = id;

    document.getElementById('card-title').textContent = building.name || "Unknown Building";
    document.getElementById('card-type').textContent = building.type || "Facility";

    const facs = building.facilities || [];
    document.getElementById('card-facilities').textContent = facs.length ? facs.join(" • ") : "Standard facilities available";

    fetch(`${BACKEND_URL}/building/${id}`)
        .then(r => r.json())
        .then(d => {
            const crowdEl = document.getElementById('card-crowd');
            const status = d.live_crowd_status || "Low";
            crowdEl.textContent = status;
            crowdEl.className = status === "High" ? "text-red" : (status === "Medium" ? "text-yellow" : "text-green");
        }).catch(e => console.error(e));

    card.classList.remove('hidden');
    closeDirections();

    if (window.innerWidth <= 768) {
        document.getElementById('side-panel').classList.add('collapsed');
    }
}

function closeBuildingCard() {
    document.getElementById('building-details').classList.add('hidden');
}

function setAsRouteEnd() {
    const bId = document.getElementById('building-details').dataset.id;
    document.getElementById('end-location').value = allBuildings[bId].name;
    document.getElementById('end-location').dataset.id = bId;
    closeBuildingCard();
    openDirectionsSide();
    if (!document.getElementById('start-location').value) document.getElementById('start-location').focus();
    else requestRoute();
}

function setAsRouteStart() {
    const bId = document.getElementById('building-details').dataset.id;
    document.getElementById('start-location').value = allBuildings[bId].name;
    document.getElementById('start-location').dataset.id = bId;
    closeBuildingCard();
    openDirectionsSide();
    document.getElementById('end-location').focus();
}

function openDirectionsSide() {
    document.getElementById('directions-panel').classList.remove('hidden');
    if (window.innerWidth <= 768) document.getElementById('side-panel').classList.remove('collapsed');
}
function closeDirections() {
    document.getElementById('directions-panel').classList.add('hidden');
    document.getElementById('route-info').classList.add('hidden');
    clearRouteLayer();
}

function swapLocations() {
    const startInput = document.getElementById('start-location');
    const endInput = document.getElementById('end-location');
    const tempVal = startInput.value;
    const tempId = startInput.dataset.id;

    startInput.value = endInput.value;
    startInput.dataset.id = endInput.dataset.id;
    endInput.value = tempVal;
    endInput.dataset.id = tempId;

    if (startInput.dataset.id && endInput.dataset.id) requestRoute();
}

function setupEventHandlers() {
    ['start-location', 'end-location', 'global-search'].forEach(id => {
        const input = document.getElementById(id);
        const dropdownId = id === 'global-search' ? 'search-results' : id.replace('location', 'dropdown');

        input.addEventListener('input', (e) => handleSearch(e.target.value, dropdownId, input));
        document.addEventListener('click', (e) => {
            if (e.target !== input) document.getElementById(dropdownId).classList.remove('active');
        });
    });

    document.getElementById('find-route-btn').addEventListener('click', requestRoute);

    document.getElementById('start-nav-btn').addEventListener('click', () => {
        if (!currentRoute) return;
        document.getElementById('side-panel').classList.add('collapsed');
        document.getElementById('live-nav-overlay').classList.remove('hidden');
        startWalkingAnimation(currentRoute.path);
    });

    document.getElementById('locate-me').addEventListener('click', () => {
        if (navigator.geolocation) {
            // Mock locate for now
            map.flyTo(toLatLng(50, 500), 2, { duration: 1.5 });
        }
    });

    document.getElementById('reset-view').addEventListener('click', () => {
        map.flyToBounds(CAMPUS_BOUNDS, { duration: 1.2, easeLinearity: 0.1 });
    });

    document.getElementById('mobile-toggle-btn').addEventListener('click', () => {
        const panel = document.getElementById('side-panel');
        panel.classList.toggle('collapsed');
    });
}

function handleSearch(query, dropdownId, inputElement) {
    const dropdown = document.getElementById(dropdownId);
    dropdown.innerHTML = '';

    if (!query || query.trim().length === 0) {
        dropdown.classList.remove('active');
        inputElement.dataset.id = "";
        return;
    }

    const lowerQ = query.toLowerCase();
    const results = Object.entries(allBuildings).filter(([id, b]) => {
        return (b.name && b.name.toLowerCase().includes(lowerQ)) ||
            (b.type && b.type.toLowerCase().includes(lowerQ));
    });

    if (results.length === 0) {
        dropdown.classList.remove('active');
        return;
    }

    results.slice(0, 5).forEach(([id, b]) => {
        const style = getMarkerStyle(b.type);
        const item = document.createElement('div');
        item.className = 'result-item';
        item.innerHTML = `
            <span class="material-symbols-outlined result-icon" style="color: ${style.bg}">${style.icon}</span>
            <div class="result-text-block">
                <span class="result-title">${b.name}</span>
                <span class="result-subtitle">Campus • ${b.type}</span>
            </div>
        `;

        item.addEventListener('click', () => {
            inputElement.value = b.name;
            inputElement.dataset.id = id;
            dropdown.classList.remove('active');

            if (dropdownId === 'search-results') {
                const pos = toLatLng(b.coordinates.x, b.coordinates.y);
                map.flyTo(pos, 2, { duration: 1.0 });
                showBuildingDetails(id, b);
                inputElement.value = '';
                if (window.innerWidth <= 768) document.getElementById('side-panel').classList.add('collapsed');
            }
        });

        dropdown.appendChild(item);
    });

    dropdown.classList.add('active');
}

function clearInput(target) {
    const input = document.getElementById(`${target}-location`);
    input.value = '';
    input.dataset.id = '';
}

async function requestRoute() {
    const startId = document.getElementById('start-location').dataset.id;
    const endId = document.getElementById('end-location').dataset.id;

    if (!startId || !endId) return;

    try {
        const res = await fetch(`${BACKEND_URL}/shortest-path?start=${startId}&end=${endId}`);
        const data = await res.json();
        if (data.error) throw new Error(data.error);

        currentRoute = data;
        drawRouteOnMap(data.path);

        document.getElementById('route-info').classList.remove('hidden');
        document.getElementById('route-time').textContent = `${data.estimated_walking_time_mins} min`;
        document.getElementById('route-dist').textContent = `(${Math.round(data.cost_metric)} meters)`;

        document.getElementById('live-time-left').textContent = `${data.estimated_walking_time_mins} min`;
        document.getElementById('live-dist-left').textContent = `${Math.round(data.cost_metric)} meters`;
        if (data.steps.length > 0) {
            document.getElementById('live-instruction').textContent = data.steps[0].instruction;
        }

    } catch (err) {
        console.error(err);
        alert("Failed to compute route.");
    }
}

function drawRouteOnMap(pathNodeIds) {
    clearRouteLayer();

    const latLngs = [];
    pathNodeIds.forEach(nodeId => {
        const b = allBuildings[nodeId];
        if (b && b.coordinates) {
            latLngs.push(toLatLng(b.coordinates.x, b.coordinates.y));
        }
    });

    if (latLngs.length < 2) return;

    // Glowing border
    L.polyline(latLngs, {
        color: '#ffffff',
        weight: 12,
        opacity: 0.6,
        lineJoin: 'round',
        lineCap: 'round'
    }).addTo(map).bringToBack();

    // Core animated path
    routeLayer = L.polyline(latLngs, {
        color: '#2563eb',
        weight: 6,
        opacity: 0.9,
        lineJoin: 'round',
        lineCap: 'round',
        className: 'route-path-animated'
    }).addTo(map);

    startMarker = L.circleMarker(latLngs[0], {
        radius: 7,
        fillColor: '#ffffff',
        color: '#2563eb',
        weight: 4,
        fillOpacity: 1
    }).addTo(map);

    endMarker = L.circleMarker(latLngs[latLngs.length - 1], {
        radius: 7,
        fillColor: '#dc2626',
        color: '#ffffff',
        weight: 3,
        fillOpacity: 1
    }).addTo(map);

    map.flyToBounds(routeLayer.getBounds(), { padding: [80, 80], duration: 1.2, easeLinearity: 0.2 });
}

function clearRouteLayer() {
    if (routeLayer) {
        map.removeLayer(routeLayer);
        map.eachLayer(l => {
            if (l instanceof L.Polyline) map.removeLayer(l);
        });
    }
    if (startMarker) map.removeLayer(startMarker);
    if (endMarker) map.removeLayer(endMarker);
}

function startWalkingAnimation(pathNodeIds) {
    if (animationTimer) clearInterval(animationTimer);
    if (personMarker) map.removeLayer(personMarker);

    const fullPathLatLngs = pathNodeIds.map(nodeId => {
        const b = allBuildings[nodeId];
        return L.latLng(...toLatLng(b.coordinates.x, b.coordinates.y));
    });

    if (fullPathLatLngs.length < 2) return;

    const userMarkerIcon = L.divIcon({
        className: 'user-container',
        html: `<div class="user-avatar-marker"></div>`,
        iconSize: [20, 20],
        iconAnchor: [10, 10]
    });

    personMarker = L.marker(fullPathLatLngs[0], {
        icon: userMarkerIcon,
        zIndexOffset: 1000
    }).addTo(map);

    map.flyTo(fullPathLatLngs[0], 2, { animate: true, duration: 1.5, easeLinearity: 0.1 });

    let currentSegment = 0;
    let progress = 0;
    const STEP_SIZE = 0.015; // smooth pacing
    const TICK_RATE_MS = 50;

    animationTimer = setInterval(() => {
        if (currentSegment >= fullPathLatLngs.length - 1) {
            clearInterval(animationTimer);
            document.getElementById('live-instruction').textContent = "You have arrived at your destination.";
            document.querySelector('.turn-icon').innerHTML = `<span class="material-symbols-outlined" style="font-size: 40px; color: white;">flag</span>`;
            return;
        }

        const p1 = fullPathLatLngs[currentSegment];
        const p2 = fullPathLatLngs[currentSegment + 1];

        const currentLat = p1.lat + (p2.lat - p1.lat) * progress;
        const currentLng = p1.lng + (p2.lng - p1.lng) * progress;
        const currentPos = new L.LatLng(currentLat, currentLng);

        personMarker.setLatLng(currentPos);
        map.panTo(currentPos, { animate: false });

        progress += STEP_SIZE;
        if (progress >= 1.0) {
            progress = 0;
            currentSegment++;
            if (currentRoute && currentRoute.steps[currentSegment]) {
                document.getElementById('live-instruction').textContent = currentRoute.steps[currentSegment].instruction;
            }
        }
    }, TICK_RATE_MS);
}

function cancelNavigation() {
    if (animationTimer) clearInterval(animationTimer);
    if (personMarker) map.removeLayer(personMarker);
    document.getElementById('live-nav-overlay').classList.add('hidden');
    document.getElementById('side-panel').classList.remove('collapsed');
    map.flyToBounds(CAMPUS_BOUNDS, { duration: 1.2 });
}
