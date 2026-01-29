import psycopg2
from psycopg2 import sql
import os

class DatabaseManager:
    def __init__(self, dbname, user, password, host, port):
        self.conn = psycopg2.connect(
            dbname=dbname,
            user=user,
            password=password,
            host=host,
            port=port
        )
        self.cursor = self.conn.cursor()
        self._create_tables()

    def _create_tables(self):
        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS events (
                id SERIAL PRIMARY KEY,
                unit_id VARCHAR(50),
                event_type VARCHAR(50),
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                location_lat FLOAT,
                location_lon FLOAT,
                details JSONB
            );

            CREATE TABLE IF NOT EXISTS timeline_events (
                id SERIAL PRIMARY KEY,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                unit_id VARCHAR(50),
                zone_id VARCHAR(50),
                event_type VARCHAR(50),
                details JSONB
            );

            CREATE TABLE IF NOT EXISTS pattern_history (
                id SERIAL PRIMARY KEY,
                pattern_type VARCHAR(50),
                signature JSONB,
                occurrence_count INTEGER DEFAULT 1,
                last_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            
            -- LSTM Integration Tables
            CREATE TABLE IF NOT EXISTS trajectory_predictions (
                id SERIAL PRIMARY KEY,
                unit_id VARCHAR(50),
                current_lat FLOAT,
                current_lon FLOAT,
                predicted_positions JSONB,
                prediction_horizon INTEGER,
                model_confidence FLOAT,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                frame_number INTEGER
            );
            
            CREATE TABLE IF NOT EXISTS threat_assessments (
                id SERIAL PRIMARY KEY,
                unit_id VARCHAR(50),
                threat_level VARCHAR(20),
                confidence FLOAT,
                prob_normal FLOAT,
                prob_suspicious FLOAT,
                prob_hostile FLOAT,
                sequence_length INTEGER,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                frame_number INTEGER
            );
            
            CREATE TABLE IF NOT EXISTS lstm_alerts (
                id SERIAL PRIMARY KEY,
                unit_id VARCHAR(50),
                alert_type VARCHAR(50),
                threat_level VARCHAR(20),
                confidence FLOAT,
                message TEXT,
                probabilities JSONB,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                acknowledged BOOLEAN DEFAULT FALSE
            );
            
            CREATE TABLE IF NOT EXISTS threat_evolution (
                id SERIAL PRIMARY KEY,
                unit_id VARCHAR(50),
                previous_level VARCHAR(20),
                current_level VARCHAR(20),
                confidence_delta FLOAT,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            
            -- Indexes for performance
            CREATE INDEX IF NOT EXISTS idx_trajectory_unit_time ON trajectory_predictions(unit_id, timestamp DESC);
            CREATE INDEX IF NOT EXISTS idx_threat_unit_time ON threat_assessments(unit_id, timestamp DESC);
            CREATE INDEX IF NOT EXISTS idx_lstm_alerts_time ON lstm_alerts(timestamp DESC);
            CREATE INDEX IF NOT EXISTS idx_threat_evolution_unit ON threat_evolution(unit_id, timestamp DESC);

            CREATE TABLE IF NOT EXISTS recommendations (
                id SERIAL PRIMARY KEY,
                alert_id INTEGER,
                action VARCHAR(255),
                status VARCHAR(50) DEFAULT 'PENDING',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS analyst_notes (
                id SERIAL PRIMARY KEY,
                alert_id INTEGER,
                note TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        self.conn.commit()

    def insert_event(self, unit_id, event_type, lat, lon, details=None):
        query = sql.SQL("INSERT INTO events (unit_id, event_type, location_lat, location_lon, details) VALUES (%s, %s, %s, %s, %s)")
        self.cursor.execute(query, (unit_id, event_type, lat, lon, json.dumps(details) if details else '{}'))
        self.conn.commit()
    
    # ============================================================
    # LSTM INTEGRATION METHODS
    # ============================================================
    
    def insert_trajectory_prediction(self, unit_id, current_lat, current_lon, predicted_positions, frame_number):
        """Store LSTM trajectory prediction"""
        import json
        query = sql.SQL("""
            INSERT INTO trajectory_predictions 
            (unit_id, current_lat, current_lon, predicted_positions, prediction_horizon, model_confidence, frame_number)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """)
        horizon = len(predicted_positions)
        confidence = 1.0  # Can be calculated from model uncertainty
        self.cursor.execute(query, (
            unit_id, current_lat, current_lon, 
            json.dumps(predicted_positions), 
            horizon, confidence, frame_number
        ))
        self.conn.commit()
    
    def insert_threat_assessment(self, unit_id, threat_level, confidence, probabilities, sequence_length, frame_number):
        """Store LSTM threat assessment"""
        query = sql.SQL("""
            INSERT INTO threat_assessments 
            (unit_id, threat_level, confidence, prob_normal, prob_suspicious, prob_hostile, sequence_length, frame_number)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """)
        self.cursor.execute(query, (
            unit_id, threat_level, confidence,
            probabilities.get('normal', 0),
            probabilities.get('suspicious', 0),
            probabilities.get('hostile', 0),
            sequence_length, frame_number
        ))
        self.conn.commit()
    
    def insert_lstm_alert(self, unit_id, alert_type, threat_level, confidence, message, probabilities):
        """Store LSTM-generated alert"""
        import json
        query = sql.SQL("""
            INSERT INTO lstm_alerts 
            (unit_id, alert_type, threat_level, confidence, message, probabilities)
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING id
        """)
        self.cursor.execute(query, (
            unit_id, alert_type, threat_level, confidence, message,
            json.dumps(probabilities)
        ))
        alert_id = self.cursor.fetchone()[0]
        self.conn.commit()
        return alert_id
    
    def track_threat_evolution(self, unit_id, previous_level, current_level, confidence_delta):
        """Track changes in threat level over time"""
        query = sql.SQL("""
            INSERT INTO threat_evolution 
            (unit_id, previous_level, current_level, confidence_delta)
            VALUES (%s, %s, %s, %s)
        """)
        self.cursor.execute(query, (unit_id, previous_level, current_level, confidence_delta))
        self.conn.commit()
    
    def get_threat_history(self, unit_id, hours=24):
        """Get threat assessment history for a unit"""
        query = sql.SQL("""
            SELECT threat_level, confidence, prob_hostile, timestamp, frame_number
            FROM threat_assessments
            WHERE unit_id = %s 
              AND timestamp > NOW() - INTERVAL '%s hours'
            ORDER BY timestamp ASC
        """)
        self.cursor.execute(query, (unit_id, hours))
        return self.cursor.fetchall()
    
    def get_trajectory_predictions(self, unit_id, limit=10):
        """Get recent trajectory predictions for a unit"""
        query = sql.SQL("""
            SELECT predicted_positions, timestamp, frame_number
            FROM trajectory_predictions
            WHERE unit_id = %s
            ORDER BY timestamp DESC
            LIMIT %s
        """)
        self.cursor.execute(query, (unit_id, limit))
        return self.cursor.fetchall()
    
    def get_lstm_analytics_summary(self):
        """Get overall LSTM analytics summary"""
        query = sql.SQL("""
            WITH recent_threats AS (
                SELECT threat_level, COUNT(*) as count
                FROM threat_assessments
                WHERE timestamp > NOW() - INTERVAL '1 hour'
                GROUP BY threat_level
            ),
            recent_alerts AS (
                SELECT COUNT(*) as alert_count
                FROM lstm_alerts
                WHERE timestamp > NOW() - INTERVAL '1 hour'
                  AND acknowledged = FALSE
            )
            SELECT 
                (SELECT count FROM recent_threats WHERE threat_level = 'HOSTILE') as hostile_count,
                (SELECT count FROM recent_threats WHERE threat_level = 'SUSPICIOUS') as suspicious_count,
                (SELECT count FROM recent_threats WHERE threat_level = 'NORMAL') as normal_count,
                (SELECT alert_count FROM recent_alerts) as unacknowledged_alerts
        """)
        self.cursor.execute(query)
        return self.cursor.fetchone()
    
    def acknowledge_lstm_alert(self, alert_id):
        """Mark an LSTM alert as acknowledged"""
        query = sql.SQL("UPDATE lstm_alerts SET acknowledged = TRUE WHERE id = %s")
        self.cursor.execute(query, (alert_id,))
        self.conn.commit()

    def close(self):
        self.cursor.close()
        self.conn.close()
