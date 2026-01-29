from neo4j import GraphDatabase
import os
from datetime import datetime

class GraphManager:
    def __init__(self, uri, user, password):
        self.driver = GraphDatabase.driver(uri, auth=(user, password))

    def close(self):
        self.driver.close()

    def create_unit_node(self, unit_id, unit_type):
        with self.driver.session() as session:
            session.run("MERGE (u:Unit {id: $id, type: $type})", id=unit_id, type=unit_type)

    def create_location_node(self, location_id, lat, lon):
        with self.driver.session() as session:
            session.run("MERGE (l:Location {id: $id, lat: $lat, lon: $lon})", id=location_id, lat=lat, lon=lon)

    def create_movement_relationship(self, unit_id, location_id, timestamp):
        with self.driver.session() as session:
            session.run("""
                MATCH (u:Unit {id: $unit_id})
                MATCH (l:Location {id: $location_id})
                MERGE (u)-[:MOVED_TO {timestamp: $timestamp}]->(l)
            """, unit_id=unit_id, location_id=location_id, timestamp=timestamp)

    def get_suspicious_patterns(self):
        # Example query to find units moving in a loop
        query = """
        MATCH (u:Unit)-[r1:MOVED_TO]->(l1:Location)
        MATCH (u)-[r2:MOVED_TO]->(l2:Location)
        MATCH (u)-[r3:MOVED_TO]->(l1)
        WHERE r1.timestamp < r2.timestamp AND r2.timestamp < r3.timestamp
        RETURN u.id AS unit, l1.id AS location, count(*) AS visits
        """
        with self.driver.session() as session:
            result = session.run(query)
            return [record.data() for record in result]
    
    # ============================================================
    # LSTM INTEGRATION METHODS
    # ============================================================
    
    def create_threat_assessment_node(self, unit_id, threat_level, confidence, probabilities, timestamp):
        """Create a threat assessment node with LSTM predictions"""
        with self.driver.session() as session:
            session.run("""
                CREATE (t:ThreatAssessment {
                    unit_id: $unit_id,
                    threat_level: $threat_level,
                    confidence: $confidence,
                    prob_normal: $prob_normal,
                    prob_suspicious: $prob_suspicious,
                    prob_hostile: $prob_hostile,
                    timestamp: $timestamp,
                    source: 'LSTM'
                })
            """, 
            unit_id=unit_id, 
            threat_level=threat_level, 
            confidence=confidence,
            prob_normal=probabilities.get('normal', 0),
            prob_suspicious=probabilities.get('suspicious', 0),
            prob_hostile=probabilities.get('hostile', 0),
            timestamp=timestamp)
    
    def create_predicted_position_node(self, unit_id, position_index, lat, lon, timestamp):
        """Create a predicted future position node"""
        with self.driver.session() as session:
            session.run("""
                CREATE (p:PredictedPosition {
                    unit_id: $unit_id,
                    position_index: $position_index,
                    lat: $lat,
                    lon: $lon,
                    predicted_at: $timestamp,
                    source: 'LSTM_Trajectory'
                })
            """, 
            unit_id=unit_id, 
            position_index=position_index,
            lat=lat, 
            lon=lon, 
            timestamp=timestamp)
    
    def link_unit_to_threat_assessment(self, unit_id, timestamp):
        """Link unit to its latest threat assessment"""
        with self.driver.session() as session:
            session.run("""
                MATCH (u:Unit {id: $unit_id})
                MATCH (t:ThreatAssessment {unit_id: $unit_id, timestamp: $timestamp})
                MERGE (u)-[:HAS_THREAT_ASSESSMENT {timestamp: $timestamp}]->(t)
            """, unit_id=unit_id, timestamp=timestamp)
    
    def link_unit_to_predicted_path(self, unit_id, timestamp):
        """Link unit to its predicted trajectory"""
        with self.driver.session() as session:
            session.run("""
                MATCH (u:Unit {id: $unit_id})
                MATCH (p:PredictedPosition {unit_id: $unit_id, predicted_at: $timestamp})
                MERGE (u)-[:PREDICTED_PATH {timestamp: $timestamp}]->(p)
                WITH u, p
                ORDER BY p.position_index
            """, unit_id=unit_id, timestamp=timestamp)
    
    def create_threat_correlation(self, unit_id1, unit_id2, correlation_type, confidence, timestamp):
        """Create correlation between units based on threat analysis"""
        with self.driver.session() as session:
            session.run("""
                MATCH (u1:Unit {id: $unit_id1})
                MATCH (u2:Unit {id: $unit_id2})
                MERGE (u1)-[:THREAT_CORRELATION {
                    type: $correlation_type,
                    confidence: $confidence,
                    timestamp: $timestamp,
                    source: 'LSTM_Analysis'
                }]->(u2)
            """, 
            unit_id1=unit_id1, 
            unit_id2=unit_id2, 
            correlation_type=correlation_type,
            confidence=confidence,
            timestamp=timestamp)
    
    def get_temporal_threat_evolution(self, unit_id, time_window_minutes=60):
        """Get threat level evolution for a unit over time"""
        query = """
        MATCH (u:Unit {id: $unit_id})-[:HAS_THREAT_ASSESSMENT]->(t:ThreatAssessment)
        WHERE t.timestamp > datetime() - duration({minutes: $time_window})
        RETURN t.threat_level AS level, 
               t.confidence AS confidence, 
               t.timestamp AS timestamp,
               t.prob_hostile AS hostile_prob
        ORDER BY t.timestamp ASC
        """
        with self.driver.session() as session:
            result = session.run(query, unit_id=unit_id, time_window=time_window_minutes)
            return [record.data() for record in result]
    
    def get_high_threat_clusters(self, min_threat_level='SUSPICIOUS'):
        """Find clusters of high-threat units in temporal proximity"""
        query = """
        MATCH (u:Unit)-[:HAS_THREAT_ASSESSMENT]->(t:ThreatAssessment)
        WHERE t.threat_level IN ['SUSPICIOUS', 'HOSTILE']
          AND t.timestamp > datetime() - duration({minutes: 10})
        WITH u, t
        ORDER BY t.confidence DESC
        RETURN u.id AS unit_id, 
               u.type AS unit_type,
               t.threat_level AS threat_level,
               t.confidence AS confidence,
               t.timestamp AS assessment_time
        """
        with self.driver.session() as session:
            result = session.run(query)
            return [record.data() for record in result]
    
    def get_predicted_convergence_points(self):
        """Find where predicted trajectories intersect (potential meeting points)"""
        query = """
        MATCH (u1:Unit)-[:PREDICTED_PATH]->(p1:PredictedPosition)
        MATCH (u2:Unit)-[:PREDICTED_PATH]->(p2:PredictedPosition)
        WHERE u1.id < u2.id
          AND abs(p1.lat - p2.lat) < 0.0001
          AND abs(p1.lon - p2.lon) < 0.0001
          AND p1.position_index = p2.position_index
        RETURN u1.id AS unit1, 
               u2.id AS unit2, 
               p1.lat AS convergence_lat,
               p1.lon AS convergence_lon,
               p1.position_index AS time_steps_ahead
        """
        with self.driver.session() as session:
            result = session.run(query)
            return [record.data() for record in result]
    
    def get_lstm_temporal_graph(self, time_window_minutes=30):
        """Get complete temporal graph with LSTM predictions and assessments"""
        query = """
        // Get units with recent activity
        MATCH (u:Unit)
        OPTIONAL MATCH (u)-[r1:MOVED_TO]->(l:Location)
        WHERE r1.timestamp > datetime() - duration({minutes: $time_window})
        OPTIONAL MATCH (u)-[r2:HAS_THREAT_ASSESSMENT]->(t:ThreatAssessment)
        WHERE t.timestamp > datetime() - duration({minutes: $time_window})
        OPTIONAL MATCH (u)-[r3:PREDICTED_PATH]->(p:PredictedPosition)
        WHERE p.predicted_at > datetime() - duration({minutes: $time_window})
        RETURN u.id AS unit_id,
               u.type AS unit_type,
               collect(DISTINCT {lat: l.lat, lon: l.lon, time: r1.timestamp}) AS locations,
               collect(DISTINCT {level: t.threat_level, confidence: t.confidence, time: t.timestamp}) AS threats,
               collect(DISTINCT {lat: p.lat, lon: p.lon, index: p.position_index}) AS predictions
        """
        with self.driver.session() as session:
            result = session.run(query, time_window=time_window_minutes)
            return [record.data() for record in result]
