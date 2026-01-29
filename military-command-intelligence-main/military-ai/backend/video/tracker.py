import cv2
import numpy as np
from collections import defaultdict, deque
from detection.yolo import YOLODetector
import random
import math
from ml.trajectory_lstm import TrajectoryPredictor
from ml.threat_lstm import ThreatClassifier
from threat.advanced_detection import AdvancedThreatDetector

class ObjectTracker:
    """Tracks objects across video frames and assigns unique IDs"""
    
    def __init__(self):
        self.next_object_id = 0
        self.objects = {}  # {object_id: {'class': 'person', 'positions': deque([...]), 'last_seen': frame_num}}
        self.disappeared = {}  # Track frames since object was last seen
        self.max_disappeared = 30  # Remove object after 30 frames
        self.max_distance = 50  # Max pixel distance to match objects between frames
        
    def register(self, centroid, obj_class):
        """Register a new object"""
        object_id = self.next_object_id
        self.objects[object_id] = {
            'class': obj_class,
            'positions': deque(maxlen=100),  # Keep last 100 positions
            'centroid': centroid,
            'last_seen': 0
        }
        self.objects[object_id]['positions'].append(centroid)
        self.disappeared[object_id] = 0
        self.next_object_id += 1
        return object_id
    
    def deregister(self, object_id):
        """Remove an object that hasn't been seen"""
        del self.objects[object_id]
        del self.disappeared[object_id]
    
    def update(self, detections, frame_num):
        """Update tracked objects with new detections"""
        
        # If no detections, mark all as disappeared
        if len(detections) == 0:
            for object_id in list(self.disappeared.keys()):
                self.disappeared[object_id] += 1
                if self.disappeared[object_id] > self.max_disappeared:
                    self.deregister(object_id)
            return self.objects
        
        # Calculate centroids from bounding boxes
        input_centroids = []
        input_classes = []
        for det in detections:
            x1, y1, x2, y2 = det['bbox']
            cx = int((x1 + x2) / 2)
            cy = int((y1 + y2) / 2)
            input_centroids.append((cx, cy))
            input_classes.append(det['class'])
        
        # If no existing objects, register all as new
        if len(self.objects) == 0:
            for i, centroid in enumerate(input_centroids):
                self.register(centroid, input_classes[i])
        else:
            # Match existing objects to new detections
            object_ids = list(self.objects.keys())
            object_centroids = [self.objects[oid]['centroid'] for oid in object_ids]
            
            # Calculate distance matrix
            distances = np.zeros((len(object_centroids), len(input_centroids)))
            for i, oc in enumerate(object_centroids):
                for j, ic in enumerate(input_centroids):
                    distances[i, j] = np.linalg.norm(np.array(oc) - np.array(ic))
            
            # Match objects (simple greedy matching)
            matched_objects = set()
            matched_inputs = set()
            
            # Sort by distance
            sorted_indices = np.unravel_index(np.argsort(distances, axis=None), distances.shape)
            
            for i, j in zip(sorted_indices[0], sorted_indices[1]):
                if i in matched_objects or j in matched_inputs:
                    continue
                if distances[i, j] < self.max_distance:
                    object_id = object_ids[i]
                    self.objects[object_id]['centroid'] = input_centroids[j]
                    self.objects[object_id]['positions'].append(input_centroids[j])
                    self.objects[object_id]['last_seen'] = frame_num
                    self.disappeared[object_id] = 0
                    matched_objects.add(i)
                    matched_inputs.add(j)
            
            # Mark unmatched objects as disappeared
            for i, object_id in enumerate(object_ids):
                if i not in matched_objects:
                    self.disappeared[object_id] += 1
                    if self.disappeared[object_id] > self.max_disappeared:
                        self.deregister(object_id)
            
            # Register new objects
            for j, centroid in enumerate(input_centroids):
                if j not in matched_inputs:
                    self.register(centroid, input_classes[j])
        
        return self.objects


class CoordinateConverter:
    """Converts pixel coordinates to fake GPS coordinates"""
    
    def __init__(self, frame_width, frame_height, base_lat=32.0000, base_lon=75.0000):
        self.frame_width = frame_width
        self.frame_height = frame_height
        self.base_lat = base_lat  # India-Pakistan border (Punjab region)
        self.base_lon = base_lon
        # Map frame to ~500m x 500m area
        self.lat_scale = 0.0045 / frame_height  # ~500m
        self.lon_scale = 0.0045 / frame_width
    
    def pixel_to_gps(self, x, y):
        """Convert pixel coordinates to GPS"""
        # Center the coordinates
        dx = x - (self.frame_width / 2)
        dy = (self.frame_height / 2) - y  # Flip Y axis
        
        lat = self.base_lat + (dy * self.lat_scale)
        lon = self.base_lon + (dx * self.lon_scale)
        return lat, lon


class PatternDetector:
    """Detects looping and convergence patterns from tracked objects"""
    
    def __init__(self):
        self.loop_threshold = 20  # Pixel distance to consider revisiting
        self.min_loop_points = 3  # Minimum positions to check for loop
    
    def detect_looping(self, positions):
        """Detect if object is looping (revisiting same areas)"""
        if len(positions) < self.min_loop_points:
            return False, 0
        
        # Check if recent positions are close to older positions
        recent_positions = list(positions)[-10:]  # Last 10 positions
        older_positions = list(positions)[:-10] if len(positions) > 10 else []
        
        if not older_positions:
            return False, 0
        
        revisit_count = 0
        for recent_pos in recent_positions:
            for old_pos in older_positions:
                distance = np.linalg.norm(np.array(recent_pos) - np.array(old_pos))
                if distance < self.loop_threshold:
                    revisit_count += 1
                    break
        
        loop_ratio = revisit_count / len(recent_positions) if recent_positions else 0
        is_looping = loop_ratio > 0.5
        
        return is_looping, loop_ratio
    
    def detect_convergence(self, tracked_objects):
        """Detect if multiple objects are moving toward the same point"""
        if len(tracked_objects) < 2:
            return False, []
        
        # Get current positions and recent velocities
        object_data = []
        for obj_id, obj_info in tracked_objects.items():
            if len(obj_info['positions']) < 2:
                continue
            
            positions = list(obj_info['positions'])
            current_pos = np.array(positions[-1])
            
            # Calculate velocity (direction of movement)
            if len(positions) >= 5:
                prev_pos = np.array(positions[-5])
                velocity = current_pos - prev_pos
                object_data.append({
                    'id': obj_id,
                    'pos': current_pos,
                    'velocity': velocity,
                    'class': obj_info['class']
                })
        
        if len(object_data) < 2:
            return False, []
        
        # Check if objects are moving toward each other
        converging_groups = []
        
        for i, obj1 in enumerate(object_data):
            for j, obj2 in enumerate(object_data[i+1:], i+1):
                # Calculate if they're moving toward each other
                direction_vector = obj2['pos'] - obj1['pos']
                distance = np.linalg.norm(direction_vector)
                
                if distance > 200:  # Too far apart
                    continue
                
                # Check if velocities point toward each other
                vel1_norm = np.linalg.norm(obj1['velocity'])
                vel2_norm = np.linalg.norm(obj2['velocity'])
                
                if vel1_norm < 1 or vel2_norm < 1:  # Not moving
                    continue
                
                # Dot product to check direction
                v1_toward_v2 = np.dot(obj1['velocity'], direction_vector) / (vel1_norm * distance)
                v2_toward_v1 = np.dot(obj2['velocity'], -direction_vector) / (vel2_norm * distance)
                
                if v1_toward_v2 > 0.3 and v2_toward_v1 > 0.3:  # Both moving toward each other
                    converging_groups.append([obj1['id'], obj2['id']])
        
        return len(converging_groups) > 0, converging_groups


class VideoAnalyzer:
    """Main video analysis class that processes video and generates data like simulator"""
    
    def __init__(self, video_path, graph_manager=None, db_manager=None):
        self.video_path = video_path
        self.cap = cv2.VideoCapture(video_path)
        self.detector = YOLODetector()
        self.tracker = ObjectTracker()
        self.pattern_detector = PatternDetector()
        
        # Get video properties
        self.frame_width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        self.frame_height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        self.fps = int(self.cap.get(cv2.CAP_PROP_FPS)) or 30
        
        self.converter = CoordinateConverter(self.frame_width, self.frame_height)
        
        # Generate random zones
        self.zones = self._generate_random_zones(3)
        
        self.frame_num = 0
        self.units_data = {}
        self.timeline_events = []
        self.alerted_objects = set()  # Track which objects already have alerts
        self.alert_cooldown = {}  # Cooldown per object
        
        # Initialize LSTM models
        self.trajectory_predictor = TrajectoryPredictor(sequence_length=10, prediction_horizon=5)
        self.threat_classifier = ThreatClassifier(sequence_length=20)
        print("[LSTM] Initialized trajectory prediction and threat classification models")
        
        # Initialize Advanced Threat Detection algorithms
        self.advanced_detector = AdvancedThreatDetector()
        print("[Advanced Detection] Initialized 4-algorithm threat detection system:")
        print("  • Algorithm 1: Repeated Pattern Detection (Loitering)")
        print("  • Algorithm 2: Coordinated Movement Detection")
        print("  • Algorithm 3: Temporal Anomaly Detection")
        print("  • Algorithm 4: Communication Silence Detection")
        
        # Database integrations (optional)
        self.graph_manager = graph_manager
        self.db_manager = db_manager
        if graph_manager:
            print("[Neo4j] Graph database integration enabled")
        if db_manager:
            print("[PostgreSQL] Relational database integration enabled")
        
        # Track previous threat levels for evolution
        self.previous_threat_levels = {}
        
    def _generate_random_zones(self, count=3):
        """Generate random zones in the GPS space"""
        zones = {}
        zone_names = ['Zone_Alpha', 'Zone_Bravo', 'Zone_Charlie', 'Zone_Delta', 'Zone_Echo']
        
        for i in range(min(count, len(zone_names))):
            # Random position in frame
            x = random.randint(100, self.frame_width - 100)
            y = random.randint(100, self.frame_height - 100)
            lat, lon = self.converter.pixel_to_gps(x, y)
            
            zones[zone_names[i]] = {
                'lat': lat,
                'lon': lon,
                'radius': 0.0003,  # ~30m radius
                'pixel_x': x,
                'pixel_y': y,
                'pixel_radius': 40
            }
        
        return zones
    
    def _check_zone_entry(self, unit_id, pixel_pos):
        """Check if unit entered/exited any zone"""
        x, y = pixel_pos
        
        for zone_name, zone_info in self.zones.items():
            zx, zy = zone_info['pixel_x'], zone_info['pixel_y']
            distance = math.sqrt((x - zx)**2 + (y - zy)**2)
            
            if distance < zone_info['pixel_radius']:
                # Unit is in zone
                self.timeline_events.append({
                    'time': f"{self.frame_num // self.fps // 60:02d}:{self.frame_num // self.fps % 60:02d}",
                    'unit': unit_id,
                    'zone': zone_name,
                    'event': 'ENTERED'
                })
                return zone_name
        
        return None
    
    def process_frame(self):
        """Process a single frame"""
        ret, frame = self.cap.read()
        if not ret:
            return None, None
        
        self.frame_num += 1
        
        # Run detection
        detections, annotated_frame = self.detector.detect(frame)
        
        # Update tracker
        tracked_objects = self.tracker.update(detections, self.frame_num)
        
        # Convert to units data
        self.units_data = {}
        for obj_id, obj_info in tracked_objects.items():
            unit_name = f"Unit_{obj_info['class'].capitalize()}_{obj_id}"
            
            x, y = obj_info['centroid']
            lat, lon = self.converter.pixel_to_gps(x, y)
            
            # Calculate velocity
            vx, vy = 0, 0
            if len(obj_info['positions']) >= 2:
                prev_x, prev_y = obj_info['positions'][-2]
                vx = x - prev_x
                vy = y - prev_y
            
            # Update LSTM models with position and velocity
            self.trajectory_predictor.update_position(unit_name, x, y, vx, vy)
            self.threat_classifier.update_sequence(unit_name, x, y, vx, vy)
            
            # Check zone entry
            zone = self._check_zone_entry(unit_name, (x, y))
            
            self.units_data[unit_name] = {
                'lat': lat,
                'lon': lon,
                'type': obj_info['class'],
                'status': 'active',
                'object_id': obj_id,
                'zone': zone,
                'velocity': {'vx': vx, 'vy': vy}
            }
        
        # Detect patterns
        alerts = []
        
        # Get LSTM predictions and threat classifications
        trajectory_predictions = self.trajectory_predictor.predict_all()
        threat_classifications = self.threat_classifier.classify_all()
        
        # ============================================================
        # ADVANCED THREAT DETECTION (4 Algorithms)
        # ============================================================
        
        # Prepare unit positions for coordinated movement detection
        units_positions = {}
        for unit_name, unit_info in self.units_data.items():
            obj_id = unit_info['object_id']
            if obj_id in tracked_objects:
                obj_data = tracked_objects[obj_id]
                x, y = obj_data['centroid']
                vx = unit_info['velocity']['vx']
                vy = unit_info['velocity']['vy']
                units_positions[unit_name] = {'x': x, 'y': y, 'vx': vx, 'vy': vy}
        
        # Algorithm 2: Coordinated Movement Detection
        coordination_result = self.advanced_detector.detect_coordinated_movement(units_positions, self.frame_num)
        
        # Run advanced detection for each unit
        threat_assessments = {}
        for unit_name, unit_info in self.units_data.items():
            obj_id = unit_info['object_id']
            if obj_id not in tracked_objects:
                continue
            
            obj_data = tracked_objects[obj_id]
            x, y = obj_data['centroid']
            
            # Algorithm 1: Repeated Pattern Detection
            repetition_result = self.advanced_detector.detect_repeated_patterns(
                unit_name, x, y, self.frame_num
            )
            
            # Algorithm 3: Temporal Anomaly Detection
            temporal_result = self.advanced_detector.detect_temporal_anomalies(
                unit_name, self.frame_num
            )
            
            # Algorithm 4: Communication Silence Detection
            silence_result = self.advanced_detector.detect_communication_silence(
                unit_name, self.frame_num
            )
            
            # Get LSTM threat info if available
            lstm_threat_info = None
            if unit_name in threat_classifications:
                lstm_info = threat_classifications[unit_name]
                lstm_threat_info = {
                    'threat_level': lstm_info['threat_level'],
                    'confidence': lstm_info['confidence'],
                    'threat_name': lstm_info['threat_name']
                }
            
            # Calculate comprehensive threat score
            threat_assessment = self.advanced_detector.calculate_threat_score(
                unit_name,
                repetition_result,
                coordination_result,
                temporal_result,
                silence_result,
                lstm_threat_info
            )
            
            threat_assessments[unit_name] = threat_assessment
            
            # Add threat assessment to unit data
            self.units_data[unit_name]['threat_assessment'] = threat_assessment
            self.units_data[unit_name]['advanced_threat_score'] = threat_assessment['threat_score']
            self.units_data[unit_name]['advanced_threat_level'] = threat_assessment['threat_level']
        
        # Add predicted trajectories to units data
        for unit_name in self.units_data.keys():
            if unit_name in trajectory_predictions:
                # Convert predicted pixel positions to GPS
                predicted_gps = []
                for i, (pred_x, pred_y) in enumerate(trajectory_predictions[unit_name]):
                    pred_lat, pred_lon = self.converter.pixel_to_gps(pred_x, pred_y)
                    predicted_gps.append({'lat': pred_lat, 'lon': pred_lon})
                    
                    # Store in Neo4j if available
                    if self.graph_manager:
                        try:
                            from datetime import datetime
                            timestamp = datetime.now().isoformat()
                            self.graph_manager.create_predicted_position_node(
                                unit_name, i, pred_lat, pred_lon, timestamp
                            )
                        except Exception as e:
                            print(f"[Neo4j] Warning: Could not store predicted position: {e}")
                
                self.units_data[unit_name]['predicted_path'] = predicted_gps
                
                # Store in PostgreSQL if available
                if self.db_manager:
                    try:
                        current_lat = self.units_data[unit_name]['lat']
                        current_lon = self.units_data[unit_name]['lon']
                        self.db_manager.insert_trajectory_prediction(
                            unit_name, current_lat, current_lon, predicted_gps, self.frame_num
                        )
                    except Exception as e:
                        print(f"[PostgreSQL] Warning: Could not store trajectory: {e}")
            
            # Add threat classification
            if unit_name in threat_classifications:
                threat_info = threat_classifications[unit_name]
                self.units_data[unit_name]['threat_level'] = threat_info['threat_name']
                self.units_data[unit_name]['threat_confidence'] = threat_info['confidence']
                self.units_data[unit_name]['threat_probabilities'] = threat_info['probabilities']
                
                # Store in Neo4j if available
                if self.graph_manager:
                    try:
                        from datetime import datetime
                        timestamp = datetime.now().isoformat()
                        self.graph_manager.create_threat_assessment_node(
                            unit_name,
                            threat_info['threat_name'],
                            threat_info['confidence'],
                            threat_info['probabilities'],
                            timestamp
                        )
                        self.graph_manager.link_unit_to_threat_assessment(unit_name, timestamp)
                    except Exception as e:
                        print(f"[Neo4j] Warning: Could not store threat assessment: {e}")
                
                # Store in PostgreSQL if available
                if self.db_manager:
                    try:
                        sequence_length = 20  # From ThreatClassifier
                        self.db_manager.insert_threat_assessment(
                            unit_name,
                            threat_info['threat_name'],
                            threat_info['confidence'],
                            threat_info['probabilities'],
                            sequence_length,
                            self.frame_num
                        )
                        
                        # Track threat evolution
                        prev_level = self.previous_threat_levels.get(unit_name)
                        if prev_level and prev_level != threat_info['threat_name']:
                            confidence_delta = threat_info['confidence'] - 0.5  # Simplified
                            self.db_manager.track_threat_evolution(
                                unit_name, prev_level, threat_info['threat_name'], confidence_delta
                            )
                        self.previous_threat_levels[unit_name] = threat_info['threat_name']
                    except Exception as e:
                        print(f"[PostgreSQL] Warning: Could not store threat assessment: {e}")
                
                # Generate comprehensive alert based on advanced threat assessment
                if unit_name in threat_assessments:
                    assessment = threat_assessments[unit_name]
                    threat_score = assessment['threat_score']
                    threat_level = assessment['threat_level']
                    
                    # Alert threshold: HIGH (0.55+) or CRITICAL (0.75+)
                    if threat_score >= 0.55:
                        alert_key = f'comprehensive-threat-{unit_name}'
                        cooldown_frames = self.alert_cooldown.get(alert_key, 0)
                        
                        if cooldown_frames <= 0:
                            # Build detailed message with component scores
                            components = []
                            if assessment['components']['repetition'] > 0:
                                components.append(f"Loitering: {assessment['components']['repetition']:.2f}")
                            if assessment['components']['coordination'] > 0:
                                components.append(f"Coordination: {assessment['components']['coordination']:.2f}")
                            if assessment['components']['temporal'] > 0:
                                components.append(f"Temporal Anomaly: {assessment['components']['temporal']:.2f}")
                            if assessment['components']['silence'] > 0:
                                components.append(f"Communication Silence: {assessment['components']['silence']:.2f}")
                            
                            lstm_boost = ""
                            if assessment['lstm_boost'] > 0:
                                lstm_boost = f" +LSTM Boost: {assessment['lstm_boost']:.2f}"
                            
                            component_msg = " | ".join(components) if components else "Multiple factors"
                            
                            alert_data = {
                                'id': f'alert-comprehensive-{unit_name}-{self.frame_num}',
                                'level': threat_level,
                                'type': f'Comprehensive Threat: {assessment["threat_category"]}',
                                'message': f'{unit_name} - Overall Threat Score: {threat_score:.2f} ({component_msg}{lstm_boost})',
                                'confidence': assessment['confidence'],
                                'pattern': 'Advanced Multi-Algorithm Detection',
                                'entities': [unit_name],
                                'deviation': int(threat_score * 100),
                                'time': 'Just now',
                                'recommendations': self._generate_recommendations(assessment),
                                'threat_assessment': assessment  # Full assessment details
                            }
                            alerts.append(alert_data)
                        
                        # Store alert in PostgreSQL if available
                        if self.db_manager:
                            try:
                                self.db_manager.insert_lstm_alert(
                                    unit_name,
                                    'LSTM_THREAT_DETECTION',
                                    threat_info['threat_name'],
                                    threat_info['confidence'],
                                    alert_data['message'],
                                    threat_info['probabilities']
                                )
                            except Exception as e:
                                print(f"[PostgreSQL] Warning: Could not store alert: {e}")
                        
                        self.alert_cooldown[alert_key] = 120  # 120 frames cooldown
                    elif cooldown_frames > 0:
                        self.alert_cooldown[alert_key] = cooldown_frames - 1
        
        # Check for looping (with cooldown to avoid spam)
        for obj_id, obj_info in tracked_objects.items():
            is_looping, loop_ratio = self.pattern_detector.detect_looping(obj_info['positions'])
            
            alert_key = f'loop-{obj_id}'
            cooldown_frames = self.alert_cooldown.get(alert_key, 0)
            
            if is_looping and cooldown_frames <= 0:
                unit_name = f"Unit_{obj_info['class'].capitalize()}_{obj_id}"
                alerts.append({
                    'id': f'alert-loop-{obj_id}-{self.frame_num}',
                    'level': 'HIGH',
                    'type': 'Looping Movement',
                    'message': f'{unit_name} detected in repetitive loop pattern.',
                    'confidence': min(0.95, 0.6 + loop_ratio * 0.4),
                    'pattern': 'Looping',
                    'entities': [unit_name],
                    'deviation': int(loop_ratio * 100),
                    'time': 'Just now',
                    'recommendations': ['Monitor unit closely', 'Check historical path']
                })
                self.alert_cooldown[alert_key] = 120  # 120 frames cooldown (~60 seconds at 2 FPS)
            elif cooldown_frames > 0:
                self.alert_cooldown[alert_key] = cooldown_frames - 1
        
        # Check for convergence (with cooldown)
        is_converging, converging_groups = self.pattern_detector.detect_convergence(tracked_objects)
        
        if is_converging:
            for group in converging_groups:
                alert_key = f'converge-{"-".join(map(str, sorted(group)))}'
                cooldown_frames = self.alert_cooldown.get(alert_key, 0)
                
                if cooldown_frames <= 0:
                    unit_names = [f"Unit_{tracked_objects[oid]['class'].capitalize()}_{oid}" 
                                 for oid in group]
                    alerts.append({
                        'id': f'alert-converge-{self.frame_num}',
                        'level': 'CRITICAL',
                        'type': 'Convergence',
                        'message': f'Multiple units converging: {", ".join(unit_names)}',
                        'confidence': 0.92,
                        'pattern': 'Convergence',
                        'entities': unit_names,
                        'deviation': 75,
                        'time': 'Just now',
                        'recommendations': ['Deploy surveillance', 'Alert nearby units']
                    })
                    self.alert_cooldown[alert_key] = 120  # 120 frames cooldown
                else:
                    self.alert_cooldown[alert_key] = cooldown_frames - 1
        
        # Generate graph edges
        graph_edges = []
        for unit_name, unit_info in self.units_data.items():
            if unit_info.get('zone'):
                graph_edges.append({
                    'source': unit_name,
                    'target': unit_info['zone'],
                    'label': 'OBSERVED_AT'
                })
            
            # Add LSTM prediction edges
            if 'predicted_path' in unit_info and len(unit_info['predicted_path']) > 0:
                graph_edges.append({
                    'source': unit_name,
                    'target': f'{unit_name}_FUTURE',
                    'label': 'LSTM_PREDICTS',
                    'confidence': unit_info.get('threat_confidence', 0.5),
                    'style': 'dashed'
                })
            
            # Add threat level edges
            if 'threat_level' in unit_info:
                threat_node = f'THREAT_{unit_info["threat_level"]}'
                graph_edges.append({
                    'source': unit_name,
                    'target': threat_node,
                    'label': 'CLASSIFIED_AS',
                    'confidence': unit_info['threat_confidence'],
                    'threat_level': unit_info['threat_level']
                })
        
        # Add convergence edges
        for group in converging_groups:
            if len(group) >= 2:
                unit_names = [f"Unit_{tracked_objects[oid]['class'].capitalize()}_{oid}" 
                             for oid in group]
                for i in range(len(unit_names) - 1):
                    graph_edges.append({
                        'source': unit_names[i],
                        'target': unit_names[i+1],
                        'label': 'CO_OCCURRED'
                    })
                
                # Store in Neo4j if available
                if self.graph_manager:
                    try:
                        from datetime import datetime
                        timestamp = datetime.now().isoformat()
                        self.graph_manager.create_threat_correlation(
                            unit_names[i], unit_names[i+1],
                            'CONVERGENCE', 0.92, timestamp
                        )
                    except Exception as e:
                        print(f"[Neo4j] Warning: Could not store correlation: {e}")
        
        # Add LSTM threat correlations for units with similar threat levels
        high_threat_units = [
            (name, info) for name, info in self.units_data.items()
            if info.get('threat_level') in ['SUSPICIOUS', 'HOSTILE']
        ]
        
        for i, (unit1, info1) in enumerate(high_threat_units):
            for unit2, info2 in high_threat_units[i+1:]:
                if info1.get('threat_level') == info2.get('threat_level'):
                    avg_confidence = (info1['threat_confidence'] + info2['threat_confidence']) / 2
                    graph_edges.append({
                        'source': unit1,
                        'target': unit2,
                        'label': 'SIMILAR_THREAT',
                        'confidence': avg_confidence,
                        'style': 'dotted'
                    })
        
        # Generate heatmap (simple density-based)
        heatmap = self._generate_heatmap()
        
        return {
            'units': self.units_data,
            'alerts': alerts,
            'graph': graph_edges,
            'timeline': self.timeline_events[-10:],  # Last 10 events
            'heatmap': heatmap,
            'zones': self.zones
        }, annotated_frame
    
    def _generate_recommendations(self, assessment):
        """Generate contextual recommendations based on threat assessment"""
        recommendations = []
        
        components = assessment['components']
        
        # Repetition/loitering
        if components['repetition'] > 0.3:
            recommendations.append('Investigate loitering behavior - possible surveillance')
            recommendations.append('Review area for sensitive installations')
        
        # Coordination
        if components['coordination'] > 0.3:
            recommendations.append('Monitor coordinated units - possible planned operation')
            recommendations.append('Track convergence points for potential threats')
        
        # Temporal anomalies
        if components['temporal'] > 0.3:
            recommendations.append('Activity during unusual hours - increase alert level')
            recommendations.append('Cross-reference with normal activity patterns')
        
        # Communication silence
        if components['silence'] > 0.3:
            recommendations.append('Communication silence detected - stealth operation suspected')
            recommendations.append('Increase sensor coverage for affected units')
        
        # LSTM enhancement
        if assessment['lstm_boost'] > 0:
            recommendations.append('AI model confirms elevated threat - prioritize response')
        
        # General recommendations based on threat level
        if assessment['threat_level'] == 'CRITICAL':
            recommendations.append('IMMEDIATE ACTION REQUIRED - Deploy response teams')
        elif assessment['threat_level'] == 'HIGH':
            recommendations.append('Escalate to command - prepare countermeasures')
        
        return recommendations[:5]  # Limit to 5 recommendations
    
    def _generate_heatmap(self):
        """Generate heatmap from unit positions"""
        grid = [[0 for _ in range(5)] for _ in range(5)]
        
        # Divide frame into 5x5 grid
        cell_width = self.frame_width / 5
        cell_height = self.frame_height / 5
        
        for unit_info in self.units_data.values():
            # Get pixel position from GPS
            lat, lon = unit_info['lat'], unit_info['lon']
            # Reverse conversion (approximate)
            for obj_info in self.tracker.objects.values():
                x, y = obj_info['centroid']
                grid_x = min(int(x / cell_width), 4)
                grid_y = min(int(y / cell_height), 4)
                grid[grid_y][grid_x] = min(9, grid[grid_y][grid_x] + 3)
        
        return grid
    
    def release(self):
        """Release video capture"""
        if self.cap:
            self.cap.release()
