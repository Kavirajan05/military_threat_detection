"""
Advanced Threat Detection Algorithms
Implements 4 core detection algorithms integrated with LSTM predictions and Neo4j graph
"""

import numpy as np
from collections import defaultdict, deque
from datetime import datetime, time
import math


class AdvancedThreatDetector:
    """
    Implements 4 threat detection algorithms:
    1. Repeated Pattern Detection (Loitering/Surveillance)
    2. Coordinated Movement Detection (Convergence)
    3. Temporal Anomaly Detection (Unusual hours)
    4. Communication Silence Detection (Stealth behavior)
    
    Combines with LSTM predictions for enhanced threat scoring
    """
    
    def __init__(self):
        # Algorithm 1: Repeated Pattern Detection
        self.location_visits = defaultdict(lambda: defaultdict(int))  # unit_id -> location -> count
        self.baseline_visit_threshold = 3  # Normal units don't revisit same spot >3 times
        self.location_grid_size = 20  # Pixel grid size for location bucketing
        
        # Algorithm 2: Coordinated Movement Detection
        self.convergence_window_frames = 30  # Time window for convergence detection
        self.convergence_threshold = 50  # Pixel distance for convergence
        self.unit_proximity_history = defaultdict(lambda: deque(maxlen=100))
        
        # Algorithm 3: Temporal Anomaly Detection
        self.suspicious_hours = [
            (time(0, 0), time(5, 0)),    # Midnight to 5 AM
            (time(22, 0), time(23, 59))  # 10 PM to midnight
        ]
        self.movement_frequency_history = defaultdict(lambda: deque(maxlen=100))
        self.baseline_movement_frequency = 2.0  # moves per minute
        
        # Algorithm 4: Communication Silence Detection
        self.expected_communication_interval = 60  # frames (~30 seconds at 2 FPS)
        self.last_communication = {}  # unit_id -> frame_number
        self.communication_silence_threshold = 120  # frames without communication
        
        # Threat scoring weights (as specified)
        self.weights = {
            'repetition': 0.3,
            'coordination': 0.3,
            'temporal_anomaly': 0.2,
            'communication_silence': 0.2
        }
        
        # Historical threat scores
        self.threat_score_history = defaultdict(lambda: deque(maxlen=50))
    
    # ============================================================
    # ALGORITHM 1: REPEATED PATTERN DETECTION
    # ============================================================
    
    def detect_repeated_patterns(self, unit_id, x, y, frame_number):
        """
        Detect if unit is repeatedly visiting same locations (loitering/surveillance)
        
        Args:
            unit_id: Unique unit identifier
            x, y: Current position in pixels
            frame_number: Current frame number
        
        Returns:
            dict: {
                'is_loitering': bool,
                'visit_count': int,
                'repetition_score': float (0-1),
                'location_key': str
            }
        """
        # Bucket location into grid
        grid_x = int(x // self.location_grid_size)
        grid_y = int(y // self.location_grid_size)
        location_key = f"{grid_x},{grid_y}"
        
        # Increment visit count
        self.location_visits[unit_id][location_key] += 1
        visit_count = self.location_visits[unit_id][location_key]
        
        # Calculate repetition score (0-1)
        # Exceeding baseline = suspicious
        repetition_score = min(1.0, max(0, (visit_count - self.baseline_visit_threshold) / 5.0))
        
        is_loitering = visit_count > self.baseline_visit_threshold
        
        return {
            'is_loitering': is_loitering,
            'visit_count': visit_count,
            'repetition_score': repetition_score,
            'location_key': location_key,
            'grid_position': (grid_x, grid_y)
        }
    
    def get_most_visited_locations(self, unit_id, top_n=5):
        """Get top N most visited locations for a unit"""
        if unit_id not in self.location_visits:
            return []
        
        visits = self.location_visits[unit_id]
        sorted_locations = sorted(visits.items(), key=lambda x: x[1], reverse=True)
        
        return [
            {
                'location': loc,
                'visit_count': count,
                'is_suspicious': count > self.baseline_visit_threshold
            }
            for loc, count in sorted_locations[:top_n]
        ]
    
    # ============================================================
    # ALGORITHM 2: COORDINATED MOVEMENT DETECTION
    # ============================================================
    
    def detect_coordinated_movement(self, units_positions, frame_number):
        """
        Detect multiple units converging or moving in coordination
        
        Args:
            units_positions: dict of {unit_id: {'x': x, 'y': y, 'vx': vx, 'vy': vy}}
            frame_number: Current frame number
        
        Returns:
            dict: {
                'is_coordinated': bool,
                'coordination_score': float (0-1),
                'converging_groups': list of unit groups,
                'coordination_strength': float
            }
        """
        unit_ids = list(units_positions.keys())
        converging_groups = []
        coordination_metrics = []
        
        # Check all pairs of units
        for i, unit_id1 in enumerate(unit_ids):
            for unit_id2 in unit_ids[i+1:]:
                pos1 = units_positions[unit_id1]
                pos2 = units_positions[unit_id2]
                
                # Calculate distance
                dx = pos2['x'] - pos1['x']
                dy = pos2['y'] - pos1['y']
                distance = math.sqrt(dx**2 + dy**2)
                
                # Store proximity history
                proximity_key = f"{unit_id1}_{unit_id2}"
                self.unit_proximity_history[proximity_key].append({
                    'frame': frame_number,
                    'distance': distance
                })
                
                # Check if converging (distance decreasing over time)
                history = list(self.unit_proximity_history[proximity_key])
                if len(history) >= 5:
                    recent_distances = [h['distance'] for h in history[-5:]]
                    is_converging = all(
                        recent_distances[j] >= recent_distances[j+1] 
                        for j in range(len(recent_distances)-1)
                    )
                    
                    if is_converging and distance < self.convergence_threshold:
                        converging_groups.append([unit_id1, unit_id2])
                        
                        # Calculate convergence rate
                        distance_delta = recent_distances[0] - recent_distances[-1]
                        convergence_rate = distance_delta / len(recent_distances)
                        coordination_metrics.append(convergence_rate)
                
                # Check for synchronized movement (similar velocities)
                if 'vx' in pos1 and 'vx' in pos2:
                    v1_magnitude = math.sqrt(pos1['vx']**2 + pos1['vy']**2)
                    v2_magnitude = math.sqrt(pos2['vx']**2 + pos2['vy']**2)
                    
                    if v1_magnitude > 0.1 and v2_magnitude > 0.1:
                        # Dot product to check direction similarity
                        dot_product = (pos1['vx'] * pos2['vx'] + pos1['vy'] * pos2['vy'])
                        cos_angle = dot_product / (v1_magnitude * v2_magnitude)
                        
                        # Similar direction (cos > 0.7) = coordinated
                        if cos_angle > 0.7:
                            coordination_metrics.append(cos_angle)
        
        # Calculate overall coordination score
        coordination_score = 0.0
        if coordination_metrics:
            coordination_score = min(1.0, np.mean(coordination_metrics))
        
        coordination_strength = len(converging_groups) / max(1, len(unit_ids) * (len(unit_ids) - 1) / 2)
        
        return {
            'is_coordinated': len(converging_groups) > 0,
            'coordination_score': coordination_score,
            'converging_groups': converging_groups,
            'coordination_strength': min(1.0, coordination_strength),
            'num_coordinated_units': len(set([u for group in converging_groups for u in group]))
        }
    
    # ============================================================
    # ALGORITHM 3: TEMPORAL ANOMALY DETECTION
    # ============================================================
    
    def detect_temporal_anomalies(self, unit_id, frame_number, current_time=None):
        """
        Detect activity during unusual hours or abnormal movement frequency
        
        Args:
            unit_id: Unique unit identifier
            frame_number: Current frame number
            current_time: datetime object (if None, uses system time)
        
        Returns:
            dict: {
                'is_unusual_hour': bool,
                'is_abnormal_frequency': bool,
                'temporal_anomaly_score': float (0-1),
                'hour_suspicion_level': float,
                'frequency_deviation': float
            }
        """
        if current_time is None:
            current_time = datetime.now()
        
        # Check if current time falls in suspicious hours
        is_unusual_hour = False
        hour_suspicion_level = 0.0
        
        current_time_only = current_time.time()
        for start_time, end_time in self.suspicious_hours:
            if start_time <= current_time_only <= end_time:
                is_unusual_hour = True
                # Higher score for deeper into night
                if current_time_only.hour <= 3:
                    hour_suspicion_level = 1.0
                else:
                    hour_suspicion_level = 0.7
                break
        
        # Track movement frequency
        self.movement_frequency_history[unit_id].append(frame_number)
        
        # Calculate recent movement frequency (movements per 100 frames)
        is_abnormal_frequency = False
        frequency_deviation = 0.0
        
        if len(self.movement_frequency_history[unit_id]) >= 10:
            recent_frames = list(self.movement_frequency_history[unit_id])[-10:]
            frame_diffs = [recent_frames[i+1] - recent_frames[i] for i in range(len(recent_frames)-1)]
            
            if frame_diffs:
                avg_interval = np.mean(frame_diffs)
                
                # Sudden increase in frequency (shorter intervals)
                if avg_interval < 5:  # Very frequent movements
                    frequency_deviation = min(1.0, 10 / avg_interval - 1)
                    is_abnormal_frequency = True
                
                # Sudden decrease (very slow movements)
                elif avg_interval > 50:  # Very infrequent
                    frequency_deviation = min(1.0, (avg_interval - 50) / 50)
                    is_abnormal_frequency = True
        
        # Combined temporal anomaly score
        temporal_anomaly_score = max(hour_suspicion_level, frequency_deviation)
        
        return {
            'is_unusual_hour': is_unusual_hour,
            'is_abnormal_frequency': is_abnormal_frequency,
            'temporal_anomaly_score': temporal_anomaly_score,
            'hour_suspicion_level': hour_suspicion_level,
            'frequency_deviation': frequency_deviation,
            'current_hour': current_time_only.hour
        }
    
    # ============================================================
    # ALGORITHM 4: COMMUNICATION SILENCE DETECTION
    # ============================================================
    
    def detect_communication_silence(self, unit_id, frame_number, has_communication=None):
        """
        Detect movement without expected communication (stealth behavior)
        
        Args:
            unit_id: Unique unit identifier
            frame_number: Current frame number
            has_communication: bool (if None, simulates based on random probability)
        
        Returns:
            dict: {
                'is_silent': bool,
                'silence_duration': int (frames),
                'silence_score': float (0-1),
                'expected_communication': bool
            }
        """
        # Simulate communication if not provided
        if has_communication is None:
            # Normal units communicate every ~60 frames
            has_communication = (frame_number % self.expected_communication_interval) < 5
        
        # Update last communication time
        if has_communication:
            self.last_communication[unit_id] = frame_number
        
        # Calculate silence duration
        if unit_id in self.last_communication:
            silence_duration = frame_number - self.last_communication[unit_id]
        else:
            silence_duration = frame_number  # No communication since start
            self.last_communication[unit_id] = 0
        
        # Determine if silence is suspicious
        is_silent = silence_duration > self.communication_silence_threshold
        
        # Score increases with silence duration
        silence_score = min(1.0, silence_duration / (self.communication_silence_threshold * 2))
        
        # Expected communication every N frames
        expected_communication = (silence_duration >= self.expected_communication_interval)
        
        return {
            'is_silent': is_silent,
            'silence_duration': silence_duration,
            'silence_score': silence_score,
            'expected_communication': expected_communication,
            'frames_since_last_comm': silence_duration
        }
    
    # ============================================================
    # THREAT SCORING ALGORITHM (WEIGHTED COMBINATION)
    # ============================================================
    
    def calculate_threat_score(self, unit_id, 
                              repetition_result, 
                              coordination_result, 
                              temporal_result, 
                              silence_result,
                              lstm_threat_info=None):
        """
        Calculate comprehensive threat score using weighted algorithm:
        
        Threat Score = 
            (Repetition × 0.3) + 
            (Coordination × 0.3) + 
            (Temporal Anomaly × 0.2) + 
            (Communication Silence × 0.2)
        
        Args:
            unit_id: Unique unit identifier
            repetition_result: Result from detect_repeated_patterns
            coordination_result: Result from detect_coordinated_movement
            temporal_result: Result from detect_temporal_anomalies
            silence_result: Result from detect_communication_silence
            lstm_threat_info: Optional LSTM threat classification (enhances score)
        
        Returns:
            dict: Complete threat assessment
        """
        # Extract individual scores
        repetition_score = repetition_result.get('repetition_score', 0)
        coordination_score = coordination_result.get('coordination_score', 0)
        temporal_score = temporal_result.get('temporal_anomaly_score', 0)
        silence_score = silence_result.get('silence_score', 0)
        
        # Calculate weighted threat score
        threat_score = (
            repetition_score * self.weights['repetition'] +
            coordination_score * self.weights['coordination'] +
            temporal_score * self.weights['temporal_anomaly'] +
            silence_score * self.weights['communication_silence']
        )
        
        # Enhance with LSTM if available
        lstm_boost = 0.0
        if lstm_threat_info:
            lstm_level = lstm_threat_info.get('threat_level', 0)
            lstm_confidence = lstm_threat_info.get('confidence', 0)
            
            # LSTM adds up to 0.2 to threat score based on classification
            if lstm_level == 2:  # HOSTILE
                lstm_boost = 0.2 * lstm_confidence
            elif lstm_level == 1:  # SUSPICIOUS
                lstm_boost = 0.1 * lstm_confidence
        
        # Combined score (capped at 1.0)
        combined_score = min(1.0, threat_score + lstm_boost)
        
        # Determine threat level
        if combined_score >= 0.75:
            threat_level = 'CRITICAL'
        elif combined_score >= 0.55:
            threat_level = 'HIGH'
        elif combined_score >= 0.35:
            threat_level = 'MEDIUM'
        else:
            threat_level = 'LOW'
        
        # Store in history
        self.threat_score_history[unit_id].append({
            'score': combined_score,
            'level': threat_level,
            'timestamp': datetime.now().isoformat()
        })
        
        # Build comprehensive assessment
        assessment = {
            'unit_id': unit_id,
            'threat_score': round(combined_score, 3),
            'threat_level': threat_level,
            'confidence': self._calculate_confidence(repetition_result, coordination_result, temporal_result, silence_result),
            
            # Individual components
            'component_scores': {
                'repetition': round(repetition_score, 3),
                'coordination': round(coordination_score, 3),
                'temporal_anomaly': round(temporal_score, 3),
                'communication_silence': round(silence_score, 3),
                'lstm_boost': round(lstm_boost, 3)
            },
            
            # Detailed breakdowns
            'repetition_details': {
                'is_loitering': repetition_result.get('is_loitering', False),
                'visit_count': repetition_result.get('visit_count', 0),
                'location': repetition_result.get('location_key', 'unknown')
            },
            
            'coordination_details': {
                'is_coordinated': coordination_result.get('is_coordinated', False),
                'num_coordinated_units': coordination_result.get('num_coordinated_units', 0),
                'converging_groups': coordination_result.get('converging_groups', [])
            },
            
            'temporal_details': {
                'is_unusual_hour': temporal_result.get('is_unusual_hour', False),
                'is_abnormal_frequency': temporal_result.get('is_abnormal_frequency', False),
                'current_hour': temporal_result.get('current_hour', 0)
            },
            
            'silence_details': {
                'is_silent': silence_result.get('is_silent', False),
                'silence_duration': silence_result.get('silence_duration', 0)
            },
            
            # LSTM integration
            'lstm_classification': lstm_threat_info.get('threat_name', 'UNKNOWN') if lstm_threat_info else None,
            'lstm_confidence': lstm_threat_info.get('confidence', 0) if lstm_threat_info else 0,
            
            # Historical context
            'threat_trend': self._analyze_threat_trend(unit_id)
        }
        
        return assessment
    
    def _calculate_confidence(self, rep_result, coord_result, temp_result, sil_result):
        """Calculate confidence in threat assessment based on data quality"""
        # More detections = higher confidence
        detection_count = sum([
            rep_result.get('is_loitering', False),
            coord_result.get('is_coordinated', False),
            temp_result.get('is_unusual_hour', False) or temp_result.get('is_abnormal_frequency', False),
            sil_result.get('is_silent', False)
        ])
        
        # Base confidence on number of positive detections
        confidence = 0.5 + (detection_count * 0.125)  # 0.5 to 1.0
        
        return round(min(1.0, confidence), 3)
    
    def _analyze_threat_trend(self, unit_id):
        """Analyze if threat is increasing, decreasing, or stable"""
        if unit_id not in self.threat_score_history or len(self.threat_score_history[unit_id]) < 3:
            return 'INSUFFICIENT_DATA'
        
        recent_scores = [h['score'] for h in list(self.threat_score_history[unit_id])[-5:]]
        
        # Calculate trend
        if len(recent_scores) >= 3:
            early_avg = np.mean(recent_scores[:2])
            late_avg = np.mean(recent_scores[-2:])
            
            if late_avg > early_avg + 0.1:
                return 'ESCALATING'
            elif late_avg < early_avg - 0.1:
                return 'DECREASING'
            else:
                return 'STABLE'
        
        return 'STABLE'
    
    def get_threat_summary(self, unit_id):
        """Get historical threat summary for a unit"""
        if unit_id not in self.threat_score_history:
            return None
        
        history = list(self.threat_score_history[unit_id])
        if not history:
            return None
        
        scores = [h['score'] for h in history]
        
        return {
            'unit_id': unit_id,
            'current_score': scores[-1] if scores else 0,
            'max_score': max(scores) if scores else 0,
            'avg_score': np.mean(scores) if scores else 0,
            'trend': self._analyze_threat_trend(unit_id),
            'history_length': len(history)
        }
    
    def clear_unit_data(self, unit_id):
        """Clear all tracking data for a unit"""
        self.location_visits.pop(unit_id, None)
        self.movement_frequency_history.pop(unit_id, None)
        self.last_communication.pop(unit_id, None)
        self.threat_score_history.pop(unit_id, None)
