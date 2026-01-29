import numpy as np

class ThreatEngine:
    def __init__(self):
        self.baseline_dwell_time = 120  # seconds
        self.baseline_speed = 5.0       # m/s

    def calculate_threat_score(self, unit_data, graph_patterns):
        temporal_deviation = self._calculate_temporal_deviation(unit_data)
        coordination_strength = self._calculate_coordination(graph_patterns)
        repetition_frequency = self._calculate_repetition(graph_patterns)

        # Weighted sum for risk
        risk_score = (0.4 * temporal_deviation) + (0.3 * coordination_strength) + (0.3 * repetition_frequency)
        
        # Confidence Scoring (New)
        confidence = self._calculate_confidence(unit_data, graph_patterns)
        
        level = "LOW"
        if risk_score > 0.7:
            level = "HIGH"
        elif risk_score > 0.4:
            level = "MEDIUM"
            
        return {
            "score": round(risk_score, 2),
            "level": level,
            "confidence": round(confidence, 2),
            "details": {
                "temporal": temporal_deviation,
                "coordination": coordination_strength,
                "repetition": repetition_frequency,
                "pattern_match": self._check_pattern_memory(graph_patterns)
            }
        }

    def _calculate_confidence(self, data, patterns):
        # Confidence based on data density and consistency
        event_count = len(patterns)
        consistency = 0.8 if event_count > 5 else 0.4
        return min(1.0, (event_count * 0.1) + consistency)

    def _check_pattern_memory(self, patterns):
        # Mock pattern memory check
        return "Similar to incident on Jan 12" if len(patterns) > 3 else "Unique pattern"

    def _calculate_temporal_deviation(self, data):
        dwell_time = data.get('dwell_time', 0)
        if dwell_time > self.baseline_dwell_time * 2:
            return 0.8
        elif dwell_time > self.baseline_dwell_time:
            return 0.4
        return 0.1

    def _calculate_coordination(self, patterns):
        if len(patterns) > 2:
            return 0.9
        elif len(patterns) > 0:
            return 0.5
        return 0.0

    def _calculate_repetition(self, patterns):
        loops = len([p for p in patterns if p.get('type') == 'loop'])
        if loops > 2:
            return 0.9
        elif loops > 0:
            return 0.6
        return 0.1
