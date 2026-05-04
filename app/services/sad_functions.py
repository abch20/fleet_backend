"""Placeholder implementations for SAD Function Reference.

These functions are lightweight stubs that mimic the behaviour described in the SAD document.
They are intended to be replaced with production-grade implementations later (TimescaleDB, Kafka,
OSMnx, PyTorch Geometric, FAISS, real LLMs, etc.).
"""

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple
import random

from sqlalchemy.orm import Session

from app.models.sensor import Sensor
from app.models.trip import Trip
from app.models.environment import Environment

logger = logging.getLogger("sad")
logging.basicConfig(level=logging.INFO)


# --- Helpers for map-matching and routing (lazy imports to allow optional deps) -----------------
import os
import math


def _haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    # return distance in meters
    lon1, lat1, lon2, lat2 = map(math.radians, [lon1, lat1, lon2, lat2])
    dlon = lon2 - lon1
    dlat = lat2 - lat1
    a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    c = 2 * math.asin(math.sqrt(a))
    return 6371000 * c


def _load_graph(graph_path: Optional[str] = None, place_name: Optional[str] = None):
    """Load a NetworkX graph from GraphML if present, otherwise attempt to download via OSMnx.

    Returns (graph, source) where source is 'file' or 'ox' or None.
    """
    try:
        import networkx as nx
    except Exception:
        nx = None

    # Try file first
    if graph_path and os.path.exists(graph_path) and nx is not None:
        try:
            g = nx.read_graphml(graph_path)
            logger.info("Loaded graph from %s", graph_path)
            return g, "file"
        except Exception:
            logger.exception("failed to read graphml %s", graph_path)

    # Try OSMnx if available and place_name provided
    if place_name:
        try:
            import osmnx as ox
            g = ox.graph_from_place(place_name, network_type="drive")
            # convert to undirected or keep directed MultiDiGraph
            logger.info("Downloaded graph for %s via OSMnx", place_name)
            if graph_path:
                try:
                    ox.save_graphml(g, graph_path)
                    logger.info("Saved graph to %s", graph_path)
                except Exception:
                    logger.exception("failed to save graphml")
            return g, "ox"
        except Exception:
            logger.exception("OSMnx not available or failed to download graph for %s", place_name)

    return None, None

# -----------------------------------------------------------------------------------------------


@dataclass
class WeatherReading:
    precipitation: Optional[float]
    visibility: Optional[float]
    wind_speed: Optional[float]
    temperature: Optional[float]


# Layer 1 — Perception

def collect_sensor_reading(sensor_id: str, timestamp: datetime, value: float, unit: str, db: Optional[Session] = None) -> Dict[str, Any]:
    """Ingest a raw timestamped reading from a traffic or weather sensor.

    Minimal behaviour: validate presence (best-effort), persist to `sensors` table if `db` provided,
    and publish a `sensor.raw` event using `publish_kafka_event`.
    """
    logger.info("collect_sensor_reading sensor_id=%s value=%s %s", sensor_id, value, unit)
    payload = {"sensor_id": sensor_id, "timestamp": timestamp.isoformat(), "value": value, "unit": unit}
    if db is not None:
        try:
            # Attempt to persist — our Sensor model expects vehicle_id/type; fall back to a generic insert
            # If sensor_id can be interpreted as vehicle id, try that
            try:
                vehicle_id = int(sensor_id)
            except Exception:
                vehicle_id = None
            s = Sensor(vehicle_id=vehicle_id or 0, type=str(unit), value=str(value), timestamp=timestamp)
            db.add(s)
            db.commit()
            db.refresh(s)
            payload["db_id"] = s.id
        except Exception:
            db.rollback()
            logger.exception("failed to persist sensor reading")
    publish_kafka_event("sensor.raw", payload)
    return {"status": "ok", "payload": payload}


def ingest_gps_trace(device_token: str, points: List[Dict[str, Any]], db: Optional[Session] = None) -> Dict[str, Any]:
    """Receive a batch of GPS points from a vehicle OBD or GPS device.

    Minimal behaviour: validate bounding box roughly, optionally persist points to `gps_trace` table (not implemented),
    and publish a `trip.gps_batch` event.
    """
    logger.info("ingest_gps_trace device=%s points=%d", device_token, len(points))
    # Validate device token: naive check
    if not device_token:
        return {"status": "error", "reason": "missing token"}
    # Validate coordinates within a default bounding box (world fallback)
    valid_points = []
    for p in points:
        lat = p.get("lat")
        lon = p.get("lon")
        if lat is None or lon is None:
            continue
        # Very permissive bounds; real impl should check city bbox
        if -90 <= lat <= 90 and -180 <= lon <= 180:
            valid_points.append(p)
    publish_kafka_event("trip.gps_batch", {"device": device_token, "count": len(valid_points), "points_sample": valid_points[:3]})
    # Persisting to gps_trace table is out-of-scope here
    return {"status": "ok", "ingested": len(valid_points)}


# Map Matching

def map_match_trace(gps_points: List[Tuple[float, float, Optional[datetime]]], graph_path: Optional[str] = None, place_name: Optional[str] = None, radius_m: int = 50) -> List[Dict[str, Any]]:
    """Convert raw GPS sequence into matched road-node sequence using a simple HMM Viterbi.

    gps_points: list of tuples (lat, lon, timestamp) where timestamp may be None.
    Attempts to load a road graph via `_load_graph`. If unavailable falls back to nearest-node snapping.

    Returns a list of dicts with keys: node, lat, lon, matched_path (list of node ids between steps), and score.
    """
    logger.info("map_match_trace points=%d graph_path=%s place=%s", len(gps_points), graph_path, place_name)

    # lazy imports
    try:
        import networkx as nx
    except Exception:
        nx = None

    # load graph if possible
    graph, src = _load_graph(graph_path, place_name)

    # normalize input points
    points = []
    for p in gps_points:
        if isinstance(p, (list, tuple)):
            lat = float(p[0]); lon = float(p[1]); ts = p[2] if len(p) > 2 else None
            points.append((lat, lon, ts))
        else:
            raise ValueError("gps_points entries must be (lat, lon[, timestamp])")

    # Candidate generation
    candidates: List[List[Dict[str, Any]]] = []
    for lat, lon, ts in points:
        cands = []
        if graph is not None and nx is not None:
            try:
                import osmnx as ox
                # use OSMnx convenience: nearest_nodes supports arrays too
                node = ox.distance.nearest_nodes(graph, X=lon, Y=lat)
                # find k nearest by looking at graph nodes distances
                # build small candidate set: nearest node and its neighbors
                candidates_nodes = {node}
                for nbr in graph.neighbors(node):
                    candidates_nodes.add(nbr)
                for n in list(candidates_nodes)[:8]:
                    data = graph.nodes[n]
                    nlat = data.get("y") or data.get("lat")
                    nlon = data.get("x") or data.get("lon")
                    dist = _haversine_meters(lat, lon, nlat, nlon)
                    if dist <= max(radius_m, 1e6):
                        cands.append({"node": n, "lat": nlat, "lon": nlon, "dist": dist})
            except Exception:
                # fallback: nearest node by brute force
                logger.debug("map_match_trace: osmnx nearest_nodes failed, falling back")
        # final fallback: direct point as pseudo-node
        if not cands:
            cands.append({"node": f"pt_{lat}_{lon}", "lat": lat, "lon": lon, "dist": 0.0})
        candidates.append(cands)

    # Viterbi-like dynamic programming
    path_scores: List[Dict] = []  # for each time step, dict node->(score, prev_node)
    sigma = 20.0  # meters for emission
    beta = 50.0  # meters for transition tolerance

    for t, cands in enumerate(candidates):
        step_scores = {}
        for cand in cands:
            emit_prob = math.exp(- (cand["dist"] ** 2) / (2 * sigma ** 2)) if cand.get("dist") is not None else 0.0
            best_prev = None
            best_score = emit_prob
            if t == 0:
                step_scores[cand["node"]] = (best_score, None)
                continue
            # consider transitions from previous candidates
            for prev_node, (prev_score, _) in path_scores[t - 1].items():
                trans_prob = 1.0
                if graph is not None and nx is not None and isinstance(prev_node, (int, str)) and isinstance(cand["node"], (int, str)):
                    try:
                        # compute shortest path length in meters using 'length' attribute
                        length = nx.shortest_path_length(graph, prev_node, cand["node"], weight="length")
                        trans_prob = math.exp(-abs(length - cand.get("dist", 0.0)) / beta)
                    except Exception:
                        trans_prob = 0.001
                score = prev_score * trans_prob * emit_prob
                if score > best_score:
                    best_score = score
                    best_prev = prev_node
            step_scores[cand["node"]] = (best_score, best_prev)
        path_scores.append(step_scores)

    # backtrack best path
    matched = []
    if not path_scores:
        return matched
    # pick final best node
    final_step = path_scores[-1]
    best_node = max(final_step.items(), key=lambda kv: kv[1][0])[0]
    # walk back
    seq = []
    cur = best_node
    for t in range(len(path_scores) - 1, -1, -1):
        score, prev = path_scores[t].get(cur, (0.0, None))
        # find lat/lon for cur
        lat = None; lon = None
        # search candidates for this t
        for cand in candidates[t]:
            if cand["node"] == cur:
                lat = cand.get("lat"); lon = cand.get("lon")
                break
        seq.append({"node": cur, "lat": lat, "lon": lon, "score": score})
        cur = prev
        if cur is None:
            break
    seq.reverse()

    # Optionally expand to edge paths between matched nodes
    expanded = []
    if graph is not None and nx is not None:
        for i in range(len(seq) - 1):
            a = seq[i]["node"]
            b = seq[i + 1]["node"]
            try:
                path_nodes = nx.shortest_path(graph, a, b, weight="length")
            except Exception:
                path_nodes = [a, b]
            expanded.append({"from": a, "to": b, "path": path_nodes})

    result = {"matched_nodes": seq, "expanded_paths": expanded, "source": src}
    return [result]


def build_road_graph(city_name: str, storage_path: Optional[str] = None) -> Dict[str, Any]:
    """Construct and persist the OpenStreetMap road network graph for the target city using OSMnx.

    Saves a GraphML file to `storage_path` if provided and returns metadata including node/edge counts.
    Falls back to a no-op if OSMnx/networkx is not available.
    """
    logger.info("build_road_graph city=%s storage_path=%s", city_name, storage_path)
    graph_path = storage_path
    g, src = _load_graph(graph_path, city_name)
    if g is None:
        return {"city": city_name, "edges": 0, "nodes": 0, "saved_to": None}
    try:
        import networkx as nx
        edges = g.number_of_edges() if hasattr(g, "number_of_edges") else len(list(g.edges()))
        nodes = g.number_of_nodes() if hasattr(g, "number_of_nodes") else len(list(g.nodes()))
    except Exception:
        edges = 0; nodes = 0
    meta = {"city": city_name, "edges": edges, "nodes": nodes, "saved_to": graph_path or "in-memory", "source": src}
    return meta


# Feature Engineering

def compose_edge_features(edge_id: str, timestamp: datetime, db: Optional[Session] = None) -> List[float]:
    """Build a 12-dimensional feature vector for a road edge at a given timestamp.

    Placeholder: returns a deterministic vector derived from the edge id and timestamp.
    """
    base = abs(hash(edge_id)) % 100
    vec = [((base + i) % 100) / 100.0 for i in range(12)]
    logger.debug("compose_edge_features edge=%s ts=%s -> %s", edge_id, timestamp.isoformat(), vec)
    return vec


def fetch_weather_for_point(lat: float, lon: float, when: datetime) -> WeatherReading:
    """Retrieve weather conditions for a spatial point at a given time.

    Placeholder: returns random but plausible weather readings.
    """
    logger.info("fetch_weather_for_point lat=%s lon=%s when=%s", lat, lon, when.isoformat())
    return WeatherReading(precipitation=random.choice([0.0, 0.0, 0.1, 1.2]), visibility=random.uniform(2e3, 2e4), wind_speed=random.uniform(0, 15), temperature=random.uniform(-5, 35))


# Layer 2 — Transport

def mqtt_subscribe_sensors(broker_url: str, topic_wildcard: str = "sensor/+/reading") -> None:
    """Subscribe to all sensor MQTT topics and route incoming messages to ingestion handler.

    Placeholder: logs the intended subscription. Real implementation would run an event loop and call collect_sensor_reading().
    """
    logger.info("mqtt_subscribe_sensors broker=%s topic=%s", broker_url, topic_wildcard)


def publish_kafka_event(topic: str, payload: Dict[str, Any]) -> None:
    """Publish a structured domain event to Kafka.

    Placeholder: logs the event. Replace with real Kafka producer.
    """
    logger.info("publish_kafka_event topic=%s payload=%s", topic, payload)


def consume_kafka_topic(topic: str, group_id: str, handler) -> None:
    """Consume events from a Kafka topic and dispatch to handler.

    Placeholder: logs consumer start. Real implementation would poll the broker.
    """
    logger.info("consume_kafka_topic topic=%s group=%s handler=%s", topic, group_id, handler)


# Layer 3 — Processing

# Module A: Digital Twin & Storage

def update_digital_twin_edge(edge_id: str, risk_score: float, db: Optional[Session] = None) -> Dict[str, Any]:
    """Update a road edge in the Digital Twin with the latest risk score.

    Placeholder: validates score and logs; persists minimal data if `db` provided.
    """
    if not (0.0 <= risk_score <= 1.0):
        raise ValueError("risk_score out of range [0,1]")
    logger.info("update_digital_twin_edge edge=%s risk=%s", edge_id, risk_score)
    # Optionally persist to a hypothetical road_edges table (not implemented here)
    publish_kafka_event("twin.edge_updated", {"edge_id": edge_id, "risk": risk_score})
    return {"edge_id": edge_id, "risk": risk_score}


def snapshot_twin_state(db: Optional[Session] = None) -> Dict[str, Any]:
    """Persist a full snapshot of the Digital Twin road network state.

    Placeholder: returns a generated snapshot id.
    """
    snapshot_id = f"snap_{int(datetime.utcnow().timestamp())}"
    logger.info("snapshot_twin_state id=%s", snapshot_id)
    return {"snapshot_id": snapshot_id}


def query_historical_risk(edge_id: str, start: datetime, end: datetime, resolution: str = "1h", db: Optional[Session] = None) -> List[Dict[str, Any]]:
    """Retrieve historical risk scores for a road segment over a time window.

    Placeholder: returns synthetic time buckets with random risk values.
    """
    result = []
    cursor = start
    delta = timedelta(hours=1)
    if resolution == "5m":
        delta = timedelta(minutes=5)
    elif resolution == "1d":
        delta = timedelta(days=1)
    while cursor < end:
        result.append({"ts": cursor.isoformat(), "risk": random.random(), "incidents": random.randint(0, 2)})
        cursor += delta
    logger.info("query_historical_risk edge=%s buckets=%d", edge_id, len(result))
    return result


# Module B: Risk Prediction (GAT-LSTM)

def build_road_graph_tensor(edge_ids: List[str], window: int = 5, db: Optional[Session] = None) -> Dict[str, Any]:
    """Convert a road network subgraph into tensors suitable for GNN input.

    Placeholder: returns dict with fake tensors (lists).
    """
    nodes = edge_ids
    node_features = [compose_edge_features(eid, datetime.utcnow(), db=db) for eid in edge_ids]
    edge_index = [[i, (i + 1) % len(nodes)] for i in range(len(nodes))]
    logger.info("build_road_graph_tensor nodes=%d window=%d", len(nodes), window)
    return {"nodes": nodes, "node_features": node_features, "edge_index": edge_index}


def run_gat_lstm_inference(graph_tensor: Dict[str, Any]) -> Dict[str, float]:
    """Execute a forward pass of the spatio-temporal GAT-LSTM model.

    Placeholder: returns a random risk score per node.
    """
    scores = {node: float(random.random()) for node in graph_tensor.get("nodes", [])}
    logger.info("run_gat_lstm_inference nodes=%d", len(scores))
    return scores


def train_risk_model(training_data: Any, epochs: int = 5, save_path: Optional[str] = None) -> Dict[str, Any]:
    """Train the GAT-LSTM risk prediction model.

    Placeholder: simulates training and returns a fake checkpoint path and metrics.
    """
    logger.info("train_risk_model epochs=%d", epochs)
    for e in range(epochs):
        logger.debug("epoch %d/%d ...", e + 1, epochs)
    metrics = {"val_loss": random.random() * 0.2, "val_auc": 0.8 + random.random() * 0.2}
    ckpt = save_path or f"/tmp/risk_model_{int(datetime.utcnow().timestamp())}.ckpt"
    logger.info("train_risk_model finished ckpt=%s", ckpt)
    return {"checkpoint": ckpt, "metrics": metrics}


def evaluate_model_metrics(model_checkpoint: str, test_data: Any) -> Dict[str, Any]:
    """Compute classification metrics for the trained model.

    Placeholder: returns synthetic metrics.
    """
    metrics = {"precision": random.random(), "recall": random.random(), "f1": random.random(), "auc": 0.7 + random.random() * 0.3}
    logger.info("evaluate_model_metrics ckpt=%s metrics=%s", model_checkpoint, metrics)
    return metrics


def schedule_inference_cycle(db: Optional[Session] = None) -> Dict[str, Any]:
    """Execute periodic inference over the road network and update the Digital Twin.

    Placeholder: runs a tiny synthetic cycle and returns summary stats.
    """
    # In a real system we'd iterate over spatial partitions; here we simulate
    sample_edges = [f"edge_{i}" for i in range(10)]
    gt = build_road_graph_tensor(sample_edges, db=db)
    scores = run_gat_lstm_inference(gt)
    max_score = max(scores.values()) if scores else 0.0
    for edge, sc in scores.items():
        update_digital_twin_edge(edge, sc, db=db)
    logger.info("schedule_inference_cycle updated=%d max_score=%.3f", len(scores), max_score)
    return {"updated": len(scores), "max_score": max_score}


# Module C: LLM/RAG Explainer

def build_rag_index(documents: List[str], index_path: Optional[str] = None) -> Dict[str, Any]:
    """Build a vector index over documents for RAG.

    Placeholder: returns index metadata.
    """
    idx = {"documents_indexed": len(documents), "index_path": index_path or "/tmp/rag_index"}
    logger.info("build_rag_index docs=%d path=%s", len(documents), idx["index_path"])
    return idx


def retrieve_risk_context(query: str, top_k: int = 5) -> List[Dict[str, Any]]:
    """Retrieve top-K relevant document passages for a risk query.

    Placeholder: returns synthetic passages.
    """
    logger.info("retrieve_risk_context query=%s top_k=%d", query, top_k)
    return [{"doc_id": f"doc_{i}", "score": 1.0 - i * 0.1, "text": f"Relevant passage {i} for {query}"} for i in range(top_k)]


def generate_risk_explanation(risk_score: float, influential_features: List[str], context_passages: List[Dict[str, Any]]) -> str:
    """Generate a natural-language explanation for a predicted risk.

    Placeholder: returns a short templated explanation and pretends to persist it.
    """
    cites = ", ".join([p.get("doc_id") for p in context_passages[:2]])
    factors = ", ".join(influential_features[:3]) or "traffic density"
    explanation = (
        f"Estimated risk {risk_score:.2f}. Contributing factors include {factors}. "
        f"See sources: {cites}."
    )
    logger.info("generate_risk_explanation risk=%.3f explanation=%s", risk_score, explanation)
    # Pretend to persist
    return explanation


def validate_explanation_groundedness(explanation: str, retrieved_passages: List[Dict[str, Any]]) -> Tuple[bool, List[str]]:
    """Verify explanation is grounded in retrieved context.

    Placeholder: naively checks that at least one passage token appears in explanation.
    """
    flags = []
    grounded = False
    for p in retrieved_passages:
        if p.get("text") and p.get("text").split()[0] in explanation:
            grounded = True
    if not grounded:
        flags.append("no supporting passage found")
    logger.info("validate_explanation_groundedness grounded=%s flags=%s", grounded, flags)
    return (grounded, flags)


# Module D: Route Optimizer

def build_weighted_graph(coeffs: Dict[str, float] = None) -> Dict[str, Any]:
    """Construct the routing graph with composite edge weights.

    Placeholder: returns basic metadata describing the weighting.
    """
    coeffs = coeffs or {"time": 0.5, "distance": 0.3, "risk": 0.2}
    logger.info("build_weighted_graph coeffs=%s", coeffs)
    # Attempt to load a graph from default locations
    graph_path = "data/road_graph.graphml"
    g, src = _load_graph(graph_path, None)
    if g is None:
        return {"coeffs": coeffs, "nodes": 0, "edges": 0}

    try:
        import networkx as nx
    except Exception:
        return {"coeffs": coeffs, "nodes": 0, "edges": 0}

    # compute per-edge metrics: length (m), speed_kph if available, risk if available
    lengths = []
    times = []
    risks = []
    for u, v, k, data in g.edges(keys=True, data=True) if g.is_multigraph() else g.edges(data=True):
        length = data.get("length") or data.get("dist") or 0.0
        # normalize and handle units
        lengths.append(float(length))
        speed = None
        maxspeed = data.get("maxspeed") or data.get("speed_kph")
        if maxspeed:
            try:
                # maxspeed can be '50' or '50;60'
                if isinstance(maxspeed, (list, tuple)):
                    speed = float(maxspeed[0])
                else:
                    speed = float(str(maxspeed).split(';')[0])
            except Exception:
                speed = None
        if speed and speed > 0:
            t = float(length) / (speed / 3.6)
        else:
            t = float(length) / (50.0 / 3.6)
        times.append(t)
        risks.append(float(data.get("risk", 0.0)))

    max_len = max(lengths) if lengths else 1.0
    max_time = max(times) if times else 1.0
    max_risk = max(risks) if risks else 1.0

    # set composite weight attribute
    for u, v, k, data in g.edges(keys=True, data=True) if g.is_multigraph() else g.edges(data=True):
        length = float(data.get("length") or data.get("dist") or 0.0)
        # recompute time same as above
        maxspeed = data.get("maxspeed") or data.get("speed_kph")
        speed = None
        if maxspeed:
            try:
                speed = float(str(maxspeed).split(';')[0])
            except Exception:
                speed = None
        if speed and speed > 0:
            t = float(length) / (speed / 3.6)
        else:
            t = float(length) / (50.0 / 3.6)
        risk = float(data.get("risk", 0.0))
        w_time = (t / max_time) if max_time > 0 else 0.0
        w_dist = (length / max_len) if max_len > 0 else 0.0
        w_risk = (risk / max_risk) if max_risk > 0 else 0.0
        composite = coeffs.get("time", 0.5) * w_time + coeffs.get("distance", 0.3) * w_dist + coeffs.get("risk", 0.2) * w_risk
        data["composite_weight"] = composite
    return {"coeffs": coeffs, "nodes": g.number_of_nodes(), "edges": g.number_of_edges(), "graph": g}


def compute_optimal_route(origin: Dict[str, float], destination: Dict[str, float], coeffs: Dict[str, float] = None) -> Dict[str, Any]:
    """Run a multi-criteria shortest-path algorithm.

    Placeholder: returns a straight route with mocked metrics.
    """
    coeffs = coeffs or {"time": 0.5, "distance": 0.3, "risk": 0.2}
    logger.info("compute_optimal_route origin=%s destination=%s coeffs=%s", origin, destination, coeffs)
    # try to load or build a weighted graph
    gw = build_weighted_graph(coeffs=coeffs)
    g = gw.get("graph")
    if g is None:
        # fallback to simple straight-line estimation
        path = [origin, {"lat": (origin["lat"] + destination["lat"]) / 2, "lon": (origin["lon"] + destination["lon"]) / 2}, destination]
        distance_m = int(((abs(origin["lat"] - destination["lat"]) + abs(origin["lon"] - destination["lon"])) * 111000))
        est_time_s = distance_m / 1000 * 60
        risk = random.random() * 0.5
        return {"path": path, "distance_m": distance_m, "est_time_s": est_time_s, "risk": risk}

    try:
        import osmnx as ox
        import networkx as nx
    except Exception:
        return compute_optimal_route(origin, destination, coeffs=None)

    # snap origin/destination to nearest graph nodes
    try:
        origin_node = ox.distance.nearest_nodes(g, X=origin["lon"], Y=origin["lat"])
        dest_node = ox.distance.nearest_nodes(g, X=destination["lon"], Y=destination["lat"])
    except Exception:
        # fallback: pick arbitrary nodes
        origin_node = list(g.nodes())[0]
        dest_node = list(g.nodes())[-1]

    try:
        route_nodes = nx.shortest_path(g, origin_node, dest_node, weight="composite_weight")
    except Exception:
        route_nodes = nx.shortest_path(g, origin_node, dest_node)

    path_coords = []
    total_dist = 0.0
    total_time = 0.0
    total_risk = 0.0
    # convert to lat/lon
    for i in range(len(route_nodes)):
        n = route_nodes[i]
        data = g.nodes[n]
        lat = data.get("y") or data.get("lat")
        lon = data.get("x") or data.get("lon")
        path_coords.append({"lat": lat, "lon": lon})
        if i < len(route_nodes) - 1:
            u = route_nodes[i]; v = route_nodes[i + 1]
            try:
                edge_data = g.get_edge_data(u, v)
                # if multigraph pick first key
                if isinstance(edge_data, dict) and (list(edge_data.keys()) and not any(isinstance(k, str) and k.startswith('length') for k in edge_data.keys())):
                    # multi-edges
                    key = list(edge_data.keys())[0]
                    ed = edge_data[key]
                else:
                    # simple graph
                    ed = edge_data
                length = float(ed.get("length", 0.0))
                risk = float(ed.get("risk", 0.0))
                maxspeed = ed.get("maxspeed") or ed.get("speed_kph")
                sp = None
                if maxspeed:
                    try:
                        sp = float(str(maxspeed).split(';')[0])
                    except Exception:
                        sp = None
                if sp and sp > 0:
                    t = float(length) / (sp / 3.6)
                else:
                    t = float(length) / (50.0 / 3.6)
            except Exception:
                length = 0.0; risk = 0.0; t = 0.0
            total_dist += length
            total_time += t
            total_risk += risk * (length)

    avg_risk = (total_risk / total_dist) if total_dist > 0 else 0.0
    return {"path": path_coords, "distance_m": int(total_dist), "est_time_s": total_time, "risk": float(avg_risk)}


def compare_route_alternatives(origin: Dict[str, float], destination: Dict[str, float], n: int = 3) -> List[Dict[str, Any]]:
    """Generate and compare N route alternatives with different weight configs.

    Placeholder: returns n mocked alternatives and a simple trade-off summary.
    """
    # define representative coefficient sets for alternatives
    configs = [
        {"time": 0.1, "distance": 0.1, "risk": 0.8},  # SAFEST
        {"time": 0.8, "distance": 0.1, "risk": 0.1},  # FASTEST
        {"time": 0.4, "distance": 0.3, "risk": 0.3},  # BALANCED
    ]
    labels = ["SAFEST", "FASTEST", "BALANCED"]
    alternatives = []
    from concurrent.futures import ThreadPoolExecutor

    def _compute(cfg):
        return compute_optimal_route(origin, destination, coeffs=cfg)

    with ThreadPoolExecutor(max_workers=min(len(configs), 3)) as ex:
        futures = [ex.submit(_compute, cfg) for cfg in configs[:n]]
        for i, fut in enumerate(futures):
            try:
                res = fut.result(timeout=30)
            except Exception as e:
                logger.exception("alternative compute failed: %s", e)
                res = {"error": str(e)}
            res["label"] = labels[i % len(labels)]
            alternatives.append(res)

    logger.info("compare_route_alternatives count=%d", len(alternatives))
    return alternatives


def recompute_route_on_event(active_route: List[str], affected_edge: str, risk_delta: float) -> Optional[Dict[str, Any]]:
    """Trigger automatic rerouting if an affected edge impacts the active route.

    Placeholder: if affected_edge in active_route and risk_delta>0.3, returns a recomputed route.
    """
    logger.info("recompute_route_on_event affected=%s delta=%.3f", affected_edge, risk_delta)
    if affected_edge in active_route and risk_delta > 0.3:
        # return a mocked alternative
        return {"route": [n for n in active_route if n != affected_edge], "reason": "avoided high-risk edge"}
    return None


# Module E: Alert Engine

def evaluate_alert_rules(risk_scores: Dict[str, float], cooldown_seconds: int = 600) -> List[Dict[str, Any]]:
    """Evaluate road network risk scores against alert rules.

    Placeholder: returns alerts for edges exceeding 0.7 risk.
    """
    alerts = []
    for edge, score in risk_scores.items():
        if score >= 0.7:
            alerts.append({"edge_id": edge, "severity": "HIGH" if score >= 0.8 else "MEDIUM", "risk": score})
    logger.info("evaluate_alert_rules alerts=%d", len(alerts))
    return alerts


def dispatch_alert(alert: Dict[str, Any]) -> Dict[str, Any]:
    """Send an alert notification to configured channels.

    Placeholder: logs and returns a mocked delivery status.
    """
    logger.info("dispatch_alert alert=%s", alert)
    deliveries = {"websocket": "ok", "email": "queued", "sms": "queued"}
    return {"alert": alert, "deliveries": deliveries}


# Layer 4 — Application (helpers)

def map_risk_overlay(bbox: Tuple[float, float, float, float], min_risk: float = 0.0) -> Dict[str, Any]:
    """Return risk scores for all road edges in a bbox as GeoJSON-like structure.

    Placeholder: returns a few sample features.
    """
    features = []
    for i in range(5):
        risk = random.random()
        if risk < min_risk:
            continue
        features.append({"type": "Feature", "id": f"edge_{i}", "properties": {"risk": risk, "color": "red" if risk > 0.6 else "green"}})
    return {"type": "FeatureCollection", "features": features}


# Cross-Cutting Concerns

def authenticate_request(token: str) -> Dict[str, Any]:
    """Validate a JWT bearer token and return an auth context.

    Placeholder: accepts any non-empty token and returns a mock user.
    """
    if not token:
        raise ValueError("missing token")
    return {"user_id": "user_1", "role": "OPERATOR"}


def authorize_role(auth_context: Dict[str, Any], allowed_roles: List[str]) -> bool:
    """Enforce role-based access control.

    Placeholder: checks role membership.
    """
    role = auth_context.get("role")
    return role in allowed_roles


def log_inference_metrics(cycle_duration_s: float, scores: List[float]) -> None:
    """Emit structured metrics after inference cycle.

    Placeholder: logs metrics.
    """
    if not scores:
        return
    logger.info("log_inference_metrics duration=%.3f max=%.3f mean=%.3f", cycle_duration_s, max(scores), sum(scores) / len(scores))


def health_check() -> Dict[str, Any]:
    """Report operational status of critical dependencies.

    Placeholder: returns healthy by default.
    """
    status = {"database": "ok", "kafka": "ok", "digital_twin": "ok", "model_checkpoint_age_hours": 1}
    return {"status": "ok", "details": status}
