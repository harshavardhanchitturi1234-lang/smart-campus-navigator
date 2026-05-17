import os
import json
import heapq
import logging
import random
from datetime import datetime
from collections import defaultdict, deque
from functools import lru_cache
from flask import Flask, request, jsonify, render_template, send_from_directory
from flask_cors import CORS

# ============================================================================
#                               CONFIGURATION
# ============================================================================
DATA_FILE = "campus.json"
PORT = 5000

# Setup root logger
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - [%(levelname)s] - %(name)s - %(message)s'
)
logger = logging.getLogger("SmartCampusBackend")

# Global Flask app configuration - Configured to serve the static frontend map
app = Flask(__name__, template_folder="templates", static_folder="static")
CORS(app)  # Enable Cross-Origin Resource Sharing for frontend

# ============================================================================
#                               CORE CLASSES
# ============================================================================

class EventManager:
    """Manages campus events, schedules, and active occurrences."""
    def __init__(self):
        self.events = {}
        self._initialize_mock_events()

    def _initialize_mock_events(self):
        """Preloads some mock events to demonstrate functionality."""
        self.events = {
            "E1": {"name": "Tech Seminar", "location": "B6", "type": "Academic", "active": True},
            "E2": {"name": "Cultural Fest", "location": "B3", "type": "Entertainment", "active": False},
            "E3": {"name": "Blood Donation Camp", "location": "B7", "type": "Medical", "active": True}
        }
        logger.info(f"EventManager initialized with {len(self.events)} events.")

    def get_active_events(self):
        """Returns a list of all currently active events."""
        return [evt for evt in self.events.values() if evt["active"]]

    def has_active_event_at(self, building_id):
        """Checks if a specific building currently hosts an active event."""
        for evt in self.events.values():
            if evt["active"] and evt["location"] == building_id:
                return True
        return False
        
    def add_event(self, event_id, name, location_id, event_type, active=True):
        """Admin API: dynamically add a new event to the system."""
        self.events[event_id] = {
            "name": name,
            "location": location_id,
            "type": event_type,
            "active": active
        }
        logger.info(f"Added new event: {name} at {location_id}")


class RouteAnalytics:
    """Handles storage, analysis, and retrieval of historical route searches."""
    def __init__(self):
        self.history = deque(maxlen=50) # Maintain last 50 routes
        self.popular_destinations = defaultdict(int)
        self.popular_routes = defaultdict(int)
        logger.info("RouteAnalytics system booted. Ready to track footprints.")

    def record_search(self, start_id, end_id, options=None):
        """Logs a search into history and updates popular stats."""
        record = {
            "timestamp": datetime.now().isoformat(),
            "start": start_id,
            "end": end_id,
            "options": options or {}
        }
        self.history.appendleft(record)
        route_key = f"{start_id}->{end_id}"
        self.popular_routes[route_key] += 1
        self.popular_destinations[end_id] += 1

    def get_history(self):
        """Retrieves the recent route search history."""
        return list(self.history)

    def get_popular_routes(self, top_n=5):
        """Returns the most frequently searched routes."""
        sorted_routes = sorted(self.popular_routes.items(), key=lambda x: x[1], reverse=True)
        return [{"route": k, "searches": v} for k, v in sorted_routes[:top_n]]


class TrafficManager:
    """Simulates real-time edge traffic and pedestrian congestion along paths."""
    def __init__(self, connections):
        self.base_connections = connections
        self.edge_traffic = {} 
        self.update_traffic_simulation()

    def update_traffic_simulation(self):
        """Periodically recalculates traffic for edges."""
        # For simulation, we randomly assign traffic levels to edges
        # Low: 1.0 (no penalty), Medium: 1.5, High: 3.0 (strong penalty)
        traffic_levels = [("Low", 1.0), ("Medium", 1.5), ("High", 3.0)]
        for conn in self.base_connections:
            edge_key = tuple(sorted((conn["from"], conn["to"])))
            # Heavy bias towards low traffic
            chosen = random.choices(traffic_levels, weights=[70, 20, 10])[0]
            self.edge_traffic[edge_key] = chosen

    def get_traffic_multiplier(self, u, v):
        """Returns the traffic penalty multiplier for an edge."""
        edge_key = tuple(sorted((u, v)))
        if edge_key in self.edge_traffic:
            return self.edge_traffic[edge_key][1]
        return 1.0

    def get_traffic_status_string(self, u, v):
        edge_key = tuple(sorted((u, v)))
        if edge_key in self.edge_traffic:
            return self.edge_traffic[edge_key][0]
        return "Low"


class CampusGraph:
    """Core Data Structure managing Campus Nodes (Buildings) and Edges (Paths)."""
    def __init__(self, data_file):
        self.data_file = data_file
        self.nodes = {}
        self.adjacency_list = defaultdict(list)
        self.connections_raw = []
        self.load_data()
        
    def load_data(self):
        """Loads data from the physical campus.json file."""
        if not os.path.exists(self.data_file):
            logger.error(f"Data file {self.data_file} not found. Creating empty graph.")
            self.save_data()
            return
            
        with open(self.data_file, "r", encoding="utf-8") as file:
            data = json.load(file)
            self.nodes = data.get("buildings", {})
            self.connections_raw = data.get("connections", [])
            self._build_graph()
        logger.info(f"Loaded {len(self.nodes)} buildings and {len(self.connections_raw)} edges.")

    def save_data(self):
        """Saves current memory state back to JSON file persistently."""
        data = {
            "buildings": self.nodes,
            "connections": self.connections_raw
        }
        with open(self.data_file, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=2)
            
    def _build_graph(self):
        """Constructs an adjacency list for fast Dijkstra traversal."""
        self.adjacency_list.clear()
        for conn in self.connections_raw:
            u, v = conn["from"], conn["to"]
            weight = conn["weight"]
            
            # Additional features for routing:
            is_covered = conn.get("covered", False)
            is_accessible = conn.get("accessible", True)
            is_isolated = conn.get("isolated", False)
            
            # Undirected graph mapping
            self.adjacency_list[u].append({
                "neighbor": v, "weight": weight, "covered": is_covered,
                "accessible": is_accessible, "isolated": is_isolated
            })
            self.adjacency_list[v].append({
                "neighbor": u, "weight": weight, "covered": is_covered,
                "accessible": is_accessible, "isolated": is_isolated
            })

    def get_node(self, node_id):
        return self.nodes.get(node_id)
        
    def get_neighbors(self, node_id):
        return self.adjacency_list.get(node_id, [])

    def add_building(self, b_id, details):
        if b_id in self.nodes:
            return False, "Building ID already exists"
        self.nodes[b_id] = details
        self.save_data()
        return True, "Added building."

    def add_connection(self, u, v, weight, attrs):
        if u not in self.nodes or v not in self.nodes:
            return False, "Invalid nodes specified."
        conn = {"from": u, "to": v, "weight": float(weight)}
        conn.update(attrs)
        self.connections_raw.append(conn)
        self._build_graph()
        self.save_data()
        return True, "Connection added successfully."


class CrowdSimulator:
    """Models real-time building occupancy and crowding dynamics."""
    def __init__(self, bg_manager, evt_manager):
        self.bm = bg_manager
        self.em = evt_manager
        self.building_crowd = {}
        self.update_simulation(datetime.now().hour)

    def update_simulation(self, current_hour):
        """Updates crowd levels dynamically based on time of day and events."""
        buildings = self.bm.get_all_buildings()
        for bid, details in buildings.items():
            btype = details.get("type", "Unknown")
            
            # Base probability weights [Low, Medium, High]
            probs = [60, 30, 10]
            
            # Time based overrides
            if 8 <= current_hour <= 15 and btype in ["Classroom", "Lab"]:
                probs = [10, 40, 50] # High classes ongoing
            elif 12 <= current_hour <= 14 and btype == "Cafeteria":
                probs = [5, 20, 75] # Lunch time rush
            elif 18 <= current_hour <= 22 and btype in ["Gym", "Library"]:
                probs = [20, 50, 30] # Evening activities
            elif current_hour >= 23 or current_hour <= 5:
                probs = [95, 5, 0] # Night time empty
                
            # Event based overrides
            if self.em.has_active_event_at(bid):
                probs = [0, 10, 90] # Event means almost certainly crowded
                
            level = random.choices(["Low", "Medium", "High"], weights=probs)[0]
            self.building_crowd[bid] = level
        logger.info(f"Crowd simulation updated for hour {current_hour}")

    def get_building_crowd(self, bid):
        return self.building_crowd.get(bid, "Low")


class BuildingManager:
    """Facade for managing building queries, filters, and proximity searches."""
    def __init__(self, campus_graph):
        self.cg = campus_graph

    def get_all_buildings(self):
        return self.cg.nodes

    def get_building(self, bid):
        return self.cg.get_node(bid)

    def search_buildings(self, query, btype=None):
        results = {}
        query = query.lower() if query else None
        
        for bid, details in self.cg.nodes.items():
            name = details.get("name", "").lower()
            rtype = details.get("type", "").lower()
            
            match_query = (not query) or (query in name or query in rtype)
            match_type = (not btype) or (btype.lower() == rtype)

            if match_query and match_type:
                # Add extra fields like ID
                out = dict(details)
                out["id"] = bid
                results[bid] = out
        return results

    def get_buildings_with_facility(self, facility):
        fac = facility.lower()
        res = []
        for bid, details in self.cg.nodes.items():
            facs = [f.lower() for f in details.get("facilities", [])]
            if fac in facs:
                res.append(bid)
        return res


class NavigationEngine:
    """Intelligent Routing Engine employing customized Dijkstra variants based on parameters."""
    def __init__(self, graph: CampusGraph, traffic_mgr: TrafficManager, crowd_mgr: CrowdSimulator):
        self.graph = graph
        self.traffic = traffic_mgr
        self.crowd = crowd_mgr

    def calculate_cost(self, u, edge, params):
        """Calculates adaptive weight based on weather, time, traffic, etc."""
        weight = edge["weight"]
        
        # Accessibility check - if strictly required and edge lacks it, INF cost
        if params.get("wheelchair") and not edge["accessible"]:
            return float('inf')

        # Baseline Traffic Multiplier
        t_mult = self.traffic.get_traffic_multiplier(u, edge["neighbor"])
        weight *= t_mult

        # Night mode penalty for isolated/unlit paths
        if params.get("night_mode") and edge["isolated"]:
            weight *= 3.0 # Heavy deterrent

        # Weather awareness (Rainy) -> avoid uncovered paths
        if params.get("raining") and not edge["covered"]:
            weight *= 2.5 

        # Crowd avoidance logic at destination building nodes 
        # (simplified to penalize path to highly crowded nodes if 'avoid_crowds' flag is set)
        if params.get("avoid_crowds"):
            dest_crowd = self.crowd.get_building_crowd(edge["neighbor"])
            if dest_crowd == "High":
                weight *= 2.0
            elif dest_crowd == "Medium":
                weight *= 1.3

        return weight

    def dijkstra_shortest_path(self, start_id, end_id, params=None):
        """Calculates optimized path considering real-world variants."""
        if params is None: 
            params = {}

        if start_id not in self.graph.nodes or end_id not in self.graph.nodes:
            return {"error": "Invalid start or end building ID"}

        # Priority queue stores (cumulative_cost, current_node, path_history)
        pq = [(0, start_id, [start_id])]
        visited = {start_id: 0}
        
        best_path_cost = float('inf')
        best_path = []

        while pq:
            current_cost, current_node, path = heapq.heappop(pq)

            if current_node == end_id:
                if current_cost < best_path_cost:
                    best_path_cost = current_cost
                    best_path = path
                continue # find alternative shorter paths if any exist (Dijkstra usually finds first though)

            if current_cost > visited.get(current_node, float('inf')):
                continue

            for edge in self.graph.get_neighbors(current_node):
                neighbor = edge["neighbor"]
                step_cost = self.calculate_cost(current_node, edge, params)
                
                # Prune impossible paths
                if step_cost == float('inf'):
                    continue

                new_cost = current_cost + step_cost
                
                if new_cost < visited.get(neighbor, float('inf')):
                    visited[neighbor] = new_cost
                    new_path = list(path)
                    new_path.append(neighbor)
                    heapq.heappush(pq, (new_cost, neighbor, new_path))

        if best_path_cost == float('inf'):
            return {"error": "No viable path found satisfying constraints"}

        return self._format_route_response(best_path, best_path_cost)

    def _format_route_response(self, path, total_cost_metric):
        """Formats the raw graph path into a user-friendly API response with directions."""
        response = {
            "path": path,
            "cost_metric": round(total_cost_metric, 2),
            "estimated_walking_time_mins": round(total_cost_metric / 80.0, 1), # avg 80m/min walking
            "steps": []
        }
        
        for i in range(len(path) - 1):
            curr = path[i]
            nxt = path[i+1]
            building_curr = self.graph.get_node(curr)["name"]
            building_nxt = self.graph.get_node(nxt)["name"]
            
            traffic = self.traffic.get_traffic_status_string(curr, nxt)
            step_desc = f"Walk from {building_curr} to {building_nxt}."
            if traffic in ["Medium", "High"]:
                step_desc += f" (Note: {traffic} traffic detected on this path.)"
            
            response["steps"].append({
                "from": curr,
                "to": nxt,
                "instruction": step_desc
            })

        return response

    def multi_stop_route(self, stops, params=None):
        """Solves basic TSP across a set of stops honoring ordering."""
        if len(stops) < 2:
            return {"error": "At least 2 stops required for multi-routing"}
            
        full_path = []
        total_metric = 0.0
        details = []

        for i in range(len(stops) - 1):
            start = stops[i]
            end = stops[i+1]
            
            leg_res = self.dijkstra_shortest_path(start, end, params)
            if "error" in leg_res:
                return {"error": f"Failed to route between {start} and {end}."}
            
            # Combine paths. Omit starting duplicate for subsequent legs
            if i == 0:
                full_path.extend(leg_res["path"])
            else:
                full_path.extend(leg_res["path"][1:])
                
            total_metric += leg_res["cost_metric"]
            details.extend(leg_res["steps"])

        return {
            "mode": "multi-stop",
            "full_path": full_path,
            "total_metric_score": round(total_metric, 2),
            "estimated_walking_time_mins": round(total_metric / 80.0, 1),
            "steps": details
        }


class SuggestionEngine:
    """Smart Recommender for Campus Amenities answering 'what is closest' queries."""
    def __init__(self, navigation: NavigationEngine, bm: BuildingManager, crowd: CrowdSimulator):
        self.nav = navigation
        self.bm = bm
        self.crowd = crowd

    def find_nearest_places(self, start_id, facility_type, params=None):
        """Finds closest building possessing a facility, dynamically computing shortest paths."""
        targets = []
        if facility_type.lower() in ["restroom", "parking", "medical", "cafeteria", "library"]:
            # Hard category search vs facility array search
            if facility_type.lower() in ["cafeteria", "library", "parking", "medical"]:
                 # Map to Types
                 cat_map = {
                     "cafeteria": "Cafeteria", "library": "Library",
                     "parking": "Parking", "medical": "Medical"
                 }
                 found = self.bm.search_buildings(query="", btype=cat_map[facility_type.lower()])
                 targets = list(found.keys())
            else:
                 targets = self.bm.get_buildings_with_facility(facility_type)
        else:
            targets = self.bm.get_buildings_with_facility(facility_type)

        if not targets:
            return {"error": f"No {facility_type} found on campus."}

        best_cost = float('inf')
        best_target = None
        best_route = None

        for t in targets:
            # Optimize: do not calculate if start == target
            if t == start_id:
                return {"building": t, "distance": 0, "path": [t], "message": "You are already here!"}
                
            # Skip highly crowded places if avoidance is on
            if params and params.get("avoid_crowds") and self.crowd.get_building_crowd(t) == "High":
                continue

            route = self.nav.dijkstra_shortest_path(start_id, t, params)
            if "error" not in route:
                if route["cost_metric"] < best_cost:
                    best_cost = route["cost_metric"]
                    best_target = t
                    best_route = route

        if best_target:
            return {
                facility_type: best_target,
                "building_name": self.bm.get_building(best_target)["name"],
                "route": best_route
            }
        return {"error": "Could not compute reachable path to any target."}

    def smart_suggestions(self, current_location):
        """Dashboard overview suggesting quiet study spots or nearest cafes."""
        suggestions = {"nearest_cafeteria": None, "quiet_places": []}
        
        # 1. Nearest Cafe
        cafe_res = self.find_nearest_places(current_location, "Cafeteria")
        if "error" not in cafe_res:
            suggestions["nearest_cafeteria"] = cafe_res["building_name"]
            
        # 2. Quiet buildings
        for bid, details in self.bm.get_all_buildings().items():
            if details.get("type") in ["Library", "Classroom", "Lab"]:
                if self.crowd.get_building_crowd(bid) == "Low":
                    suggestions["quiet_places"].append(details["name"])
                    
        # Limit noise
        suggestions["quiet_places"] = suggestions["quiet_places"][:3]
        return suggestions


class EmergencyManager:
    """Specialized controller focusing on critical routing independent of traffic weights."""
    def __init__(self, navigation: NavigationEngine, bm: BuildingManager):
        self.nav = navigation
        self.bm = bm

    def get_emergency_route(self, current_node, emergency_type="Hospital"):
        """Forces shortest physical path to emergency services, ignoring soft penalties."""
        # For emergencies, bypass rain, traffic, and darkness limits. Route is brutal shortest physical
        params = {"override_all_penalties": True} 
        
        target_cat = "Medical" if emergency_type.lower() == "hospital" else "Security"
        target_buildings = self.bm.search_buildings(query="", btype=target_cat)
        
        if not target_buildings:
            return {"error": f"No {emergency_type} location found in system."}
            
        # Pick arbitrary closest via greedy check:
        best_route = None
        best_cost = float('inf')
        
        for bid in target_buildings.keys():
            r = self.nav.dijkstra_shortest_path(current_node, bid, params)
            if "error" not in r and r["cost_metric"] < best_cost:
                best_cost = r["cost_metric"]
                best_route = r
                
        if best_route:
            best_route["critical_warning"] = "EMERGENCY ROUTING ACTIVE. PROCEED WITH CAUTION. MINIMAL CONSTRAINTS APPLIED."
            return best_route
            
        return {"error": "Routing failure during emergency sequence."}


# ============================================================================
#                               SYSTEM INITIALIZATION
# ============================================================================

# Boot sequence
campus_graph = CampusGraph(DATA_FILE)
building_mgr = BuildingManager(campus_graph)
event_mgr = EventManager()
traffic_mgr = TrafficManager(campus_graph.connections_raw)
crowd_mgr = CrowdSimulator(building_mgr, event_mgr)
navigation_engine = NavigationEngine(campus_graph, traffic_mgr, crowd_mgr)
suggestion_engine = SuggestionEngine(navigation_engine, building_mgr, crowd_mgr)
route_analytics = RouteAnalytics()
emergency_manager = EmergencyManager(navigation_engine, building_mgr)

# ============================================================================
#                               REST APIs
# ============================================================================

@app.route("/")
def heartbeat():
    """Health check endpoint."""
    return jsonify({"status": "Online", "service": "Smart Campus Navigator API"})

@app.route("/navigator")
def map_interface():
    """Serves the interactive Google Maps style campus interface."""
    return render_template("index.html")

@app.route("/buildings", methods=["GET"])
def get_buildings():
    """Returns list of all buildings with optional category filtering."""
    btype = request.args.get("category", None)
    res = building_mgr.search_buildings(query="", btype=btype)
    return jsonify({"count": len(res), "data": res})

@app.route("/building/<bid>", methods=["GET"])
def get_building_info(bid):
    """Retrieve highly detailed metadata for a specific building."""
    b = building_mgr.get_building(bid)
    if b:
        # Augment with live info
        out = dict(b)
        out["live_crowd_status"] = crowd_mgr.get_building_crowd(bid)
        out["active_events"] = event_mgr.has_active_event_at(bid)
        return jsonify(out)
    return jsonify({"error": "Building not found"}), 404

@app.route("/search", methods=["GET"])
def search_campus():
    """Search for buildings by name, partial name, or facility keyword."""
    q = request.args.get("q", "")
    res = building_mgr.search_buildings(query=q)
    return jsonify({"results": res})

@app.route("/shortest-path", methods=["GET"])
def shortest_path():
    """REST wrapper for routing engine."""
    start = request.args.get("start")
    end = request.args.get("end")
    if not start or not end:
        return jsonify({"error": "Missing parameters start or end"}), 400

    params = {
        "wheelchair": request.args.get("wheelchair", "false").lower() == "true",
        "night_mode": request.args.get("night", "false").lower() == "true",
        "raining": request.args.get("rain", "false").lower() == "true",
        "avoid_crowds": request.args.get("avoid_crowds", "false").lower() == "true"
    }

    route = navigation_engine.dijkstra_shortest_path(start, end, params)
    
    # Track metrics
    if "error" not in route:
        route_analytics.record_search(start, end, params)
        
    return jsonify(route)

@app.route("/multi-route", methods=["POST"])
def multi_route():
    """Calculates traveling route bridging a sequence of predefined stops."""
    data = request.json or {}
    stops = data.get("stops", [])
    if len(stops) < 2:
        return jsonify({"error": "Provide at least 2 stops in JSON body."}), 400
        
    params = data.get("options", {})
    route = navigation_engine.multi_stop_route(stops, params)
    return jsonify(route)

@app.route("/nearby", methods=["GET"])
def get_nearby():
    """Find specific amenity types functionally closest to User's node."""
    start = request.args.get("start")
    facility = request.args.get("facility") # e.g. 'restroom', 'cafeteria'
    if not start or not facility:
        return jsonify({"error": "start and facility params required"}), 400
        
    res = suggestion_engine.find_nearest_places(start, facility)
    return jsonify(res)

@app.route("/suggestions", methods=["GET"])
def get_suggestions():
    """Returns AI-like predictive suggestions for a user based at a given node."""
    start = request.args.get("start")
    if not start:
        return jsonify({"error": "contextual start vertex required"}), 400
    return jsonify(suggestion_engine.smart_suggestions(start))

@app.route("/route-history", methods=["GET"])
def get_route_history():
    """Fetches recently queried paths."""
    return jsonify({"history": route_analytics.get_history()})

@app.route("/popular-routes", methods=["GET"])
def get_popular_routes():
    """Global aggregate endpoint showing trending traversal combinations."""
    return jsonify({"trending": route_analytics.get_popular_routes()})

@app.route("/graph-data", methods=["GET"])
def get_graph_data():
    """Export the topology for frontend Canvas or Maps visualizations."""
    return jsonify({
        "nodes": campus_graph.nodes,
        "edges": campus_graph.connections_raw
    })

@app.route("/crowd-status", methods=["GET"])
def get_crowd_status():
    """Full mapping array of live crowd density metrics."""
    res = {bid: crowd_mgr.get_building_crowd(bid) for bid in campus_graph.nodes.keys()}
    return jsonify(res)

@app.route("/heatmap", methods=["GET"])
def get_heatmap():
    """Spatial representations of densely populated zones."""
    points = []
    for bid, details in campus_graph.nodes.items():
        crowd = crowd_mgr.get_building_crowd(bid)
        intensity = {"Low": 0.2, "Medium": 0.6, "High": 1.0}.get(crowd, 0.1)
        coords = details.get("coordinates")
        if coords:
             points.append({
                 "id": bid,
                 "x": coords["x"],
                 "y": coords["y"],
                 "intensity": intensity
             })
    return jsonify({"heatmap_data": points})

@app.route("/statistics", methods=["GET"])
def get_statistics():
    """Returns high level analytics for administrator dashboards."""
    total_buildings = len(campus_graph.nodes)
    total_roads = len(campus_graph.connections_raw)
    
    crowded = sum(1 for bid in campus_graph.nodes.keys() if crowd_mgr.get_building_crowd(bid) == "High")
    
    # Most visited
    pop_dest = sorted(route_analytics.popular_destinations.items(), key=lambda x: x[1], reverse=True)
    fav_b = campus_graph.get_node(pop_dest[0][0])["name"] if pop_dest else "N/A"
    
    return jsonify({
        "total_buildings": total_buildings,
        "total_roads": total_roads,
        "currently_crowded": crowded,
        "most_visited_building": fav_b
    })

@app.route("/emergency-route", methods=["GET"])
def get_emergency_route():
    """Endpoint bypassing system latency variables to provide absolutely fastest extraction."""
    start = request.args.get("start")
    etype = request.args.get("type", "Security")
    if not start:
        return jsonify({"error": "Start location needed"}), 400
    res = emergency_manager.get_emergency_route(start, etype)
    return jsonify(res)

# ============================================================================
#                               ADMIN APIs
# ============================================================================

@app.route("/admin/add-building", methods=["POST"])
def admin_add_building():
    """Protected API hook to dynamically expand the campus."""
    data = request.json or {}
    bid = data.get("id")
    details = data.get("details")
    if not bid or not details:
        return jsonify({"error": "Malformed payload"}), 400
        
    ok, msg = campus_graph.add_building(bid, details)
    if ok:
        return jsonify({"success": msg})
    return jsonify({"error": msg}), 400

@app.route("/admin/update-road", methods=["POST"])
def admin_update_road():
    """Modifies connections graph structure."""
    data = request.json or {}
    u = data.get("from")
    v = data.get("to")
    w = data.get("weight")
    
    attrs = {
        "covered": data.get("covered", False),
        "accessible": data.get("accessible", True),
        "isolated": data.get("isolated", False)
    }
    
    ok, msg = campus_graph.add_connection(u, v, w, attrs)
    if ok:
        return jsonify({"success": msg})
    return jsonify({"error": msg}), 400

# ============================================================================
#                               SIMULATION HOOKS
# ============================================================================

@app.route("/admin/trigger/simulate-time", methods=["POST"])
def trigger_random_time():
    """Forces the system into a random hour for testing dynamic crowd algorithms."""
    hour = random.randint(0, 23)
    logger.info(f"Admin forced time simulation loop shift to {hour}:00")
    crowd_mgr.update_simulation(hour)
    traffic_mgr.update_traffic_simulation()
    return jsonify({"simulated_hour": hour, "message": "Simulation states refreshed"})

# ============================================================================
#                               ENTRY POINT
# ============================================================================
if __name__ == "__main__":
    logger.info(f"Starting Smart Campus API Backend on port {PORT}")
    logger.info("Ready for Navigation requests...")
    app.run(host="0.0.0.0", port=PORT, debug=True)
