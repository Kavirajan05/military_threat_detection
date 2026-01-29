# Complete LSTM + Neo4j + PostgreSQL Integration

## Overview

The military intelligence system now has **complete temporal analysis integration** with LSTM neural networks, Neo4j graph database, and PostgreSQL relational database. This provides comprehensive threat intelligence tracking, prediction, and historical analysis.

---

## Architecture

```
Video Processing → LSTM Models → Dual Storage → Visualization
                      ↓              ↓              ↓
               Predictions    Neo4j Graph    Frontend Graph
               Threats        PostgreSQL     Alert Panel
                                             Timeline
```

### Data Flow

1. **Video Frame** → YOLOv8 Detection → Object Tracking
2. **LSTM Processing**:
   - Trajectory Predictor → Future positions (5 frames ahead)
   - Threat Classifier → Normal/Suspicious/Hostile classification
3. **Storage**:
   - **Neo4j**: Graph relationships, temporal patterns, convergence predictions
   - **PostgreSQL**: Time-series data, threat evolution, analytics
4. **Visualization**:
   - Map: Predicted trajectories as dashed lines
   - Graph: LSTM edges (predictions, threats, correlations)
   - Alerts: AI probability breakdown
   - Timeline: Threat evolution events

---

## Database Integration

### Neo4j Graph Database

#### Node Types

**1. Unit Nodes**
```cypher
(u:Unit {
    id: "Unit_Person_0",
    type: "person"
})
```

**2. Threat Assessment Nodes**
```cypher
(t:ThreatAssessment {
    unit_id: "Unit_Person_0",
    threat_level: "SUSPICIOUS",
    confidence: 0.87,
    prob_normal: 0.13,
    prob_suspicious: 0.87,
    prob_hostile: 0.10,
    timestamp: "2026-01-29T10:30:00",
    source: "LSTM"
})
```

**3. Predicted Position Nodes**
```cypher
(p:PredictedPosition {
    unit_id: "Unit_Person_0",
    position_index: 3,
    lat: 32.0015,
    lon: 75.0034,
    predicted_at: "2026-01-29T10:30:00",
    source: "LSTM_Trajectory"
})
```

#### Relationship Types

**1. HAS_THREAT_ASSESSMENT**
```cypher
(Unit)-[:HAS_THREAT_ASSESSMENT {timestamp: ...}]->(ThreatAssessment)
```

**2. PREDICTED_PATH**
```cypher
(Unit)-[:PREDICTED_PATH {timestamp: ...}]->(PredictedPosition)
```

**3. THREAT_CORRELATION**
```cypher
(Unit1)-[:THREAT_CORRELATION {
    type: "CONVERGENCE",
    confidence: 0.92,
    timestamp: ...,
    source: "LSTM_Analysis"
}]->(Unit2)
```

**4. MOVED_TO**
```cypher
(Unit)-[:MOVED_TO {timestamp: ...}]->(Location)
```

#### Cypher Query Examples

**Find Threat Evolution:**
```cypher
MATCH (u:Unit {id: "Unit_Person_0"})-[:HAS_THREAT_ASSESSMENT]->(t:ThreatAssessment)
WHERE t.timestamp > datetime() - duration({minutes: 60})
RETURN t.threat_level, t.confidence, t.timestamp
ORDER BY t.timestamp ASC
```

**Find Predicted Convergence Points:**
```cypher
MATCH (u1:Unit)-[:PREDICTED_PATH]->(p1:PredictedPosition)
MATCH (u2:Unit)-[:PREDICTED_PATH]->(p2:PredictedPosition)
WHERE u1.id < u2.id
  AND abs(p1.lat - p2.lat) < 0.0001
  AND abs(p1.lon - p2.lon) < 0.0001
  AND p1.position_index = p2.position_index
RETURN u1.id, u2.id, p1.lat, p1.lon, p1.position_index AS time_steps_ahead
```

**Find High-Threat Clusters:**
```cypher
MATCH (u:Unit)-[:HAS_THREAT_ASSESSMENT]->(t:ThreatAssessment)
WHERE t.threat_level IN ['SUSPICIOUS', 'HOSTILE']
  AND t.timestamp > datetime() - duration({minutes: 10})
RETURN u.id, u.type, t.threat_level, t.confidence
ORDER BY t.confidence DESC
```

---

### PostgreSQL Relational Database

#### Table Schema

**1. trajectory_predictions**
```sql
CREATE TABLE trajectory_predictions (
    id SERIAL PRIMARY KEY,
    unit_id VARCHAR(50),
    current_lat FLOAT,
    current_lon FLOAT,
    predicted_positions JSONB,  -- Array of {lat, lon} objects
    prediction_horizon INTEGER,
    model_confidence FLOAT,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    frame_number INTEGER
);
CREATE INDEX idx_trajectory_unit_time ON trajectory_predictions(unit_id, timestamp DESC);
```

**2. threat_assessments**
```sql
CREATE TABLE threat_assessments (
    id SERIAL PRIMARY KEY,
    unit_id VARCHAR(50),
    threat_level VARCHAR(20),  -- NORMAL, SUSPICIOUS, HOSTILE
    confidence FLOAT,
    prob_normal FLOAT,
    prob_suspicious FLOAT,
    prob_hostile FLOAT,
    sequence_length INTEGER,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    frame_number INTEGER
);
CREATE INDEX idx_threat_unit_time ON threat_assessments(unit_id, timestamp DESC);
```

**3. lstm_alerts**
```sql
CREATE TABLE lstm_alerts (
    id SERIAL PRIMARY KEY,
    unit_id VARCHAR(50),
    alert_type VARCHAR(50),  -- LSTM_THREAT_DETECTION
    threat_level VARCHAR(20),
    confidence FLOAT,
    message TEXT,
    probabilities JSONB,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    acknowledged BOOLEAN DEFAULT FALSE
);
CREATE INDEX idx_lstm_alerts_time ON lstm_alerts(timestamp DESC);
```

**4. threat_evolution**
```sql
CREATE TABLE threat_evolution (
    id SERIAL PRIMARY KEY,
    unit_id VARCHAR(50),
    previous_level VARCHAR(20),
    current_level VARCHAR(20),
    confidence_delta FLOAT,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_threat_evolution_unit ON threat_evolution(unit_id, timestamp DESC);
```

#### SQL Query Examples

**Get Threat History:**
```sql
SELECT threat_level, confidence, prob_hostile, timestamp, frame_number
FROM threat_assessments
WHERE unit_id = 'Unit_Person_0'
  AND timestamp > NOW() - INTERVAL '24 hours'
ORDER BY timestamp ASC;
```

**Get Recent Trajectory Predictions:**
```sql
SELECT predicted_positions, timestamp, frame_number
FROM trajectory_predictions
WHERE unit_id = 'Unit_Person_0'
ORDER BY timestamp DESC
LIMIT 10;
```

**Analytics Summary:**
```sql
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
    (SELECT alert_count FROM recent_alerts) as unacknowledged_alerts;
```

---

## Frontend Visualization

### Temporal Graph Component

The graph now shows LSTM-specific edges and nodes:

#### Node Styles

- **Standard Unit**: Blue circle (default)
- **Threat Level Node**: Red diamond (`THREAT_HOSTILE`, `THREAT_SUSPICIOUS`)
- **Future Prediction Node**: Purple octagon with dashed border (`Unit_Person_0_FUTURE`)

#### Edge Styles

1. **LSTM_PREDICTS** (Prediction Edge)
   - Style: Blue dashed line
   - Width: 2.5px
   - Represents: Current position → Predicted future position

2. **CLASSIFIED_AS** (Threat Edge)
   - Style: Red solid line
   - Width: 3px
   - Represents: Unit → Threat level classification

3. **SIMILAR_THREAT** (Correlation Edge)
   - Style: Orange dotted line
   - Width: 2px
   - Opacity: 0.6
   - Represents: Units with similar threat levels

4. **THREAT_CORRELATION** (Convergence Edge)
   - Style: Standard with high confidence
   - Represents: Units converging or coordinating

#### Graph Legend

```jsx
🔵 Circle - Unit
🔶 Diamond - Threat Level
🟣 Octagon - Predicted Position
━━━ Solid - Observed relationship
- - - Dashed - LSTM prediction
··· Dotted - Threat correlation
```

---

## API Methods

### Neo4j GraphManager

```python
# Store LSTM data
graph_manager.create_threat_assessment_node(unit_id, threat_level, confidence, probabilities, timestamp)
graph_manager.create_predicted_position_node(unit_id, position_index, lat, lon, timestamp)
graph_manager.link_unit_to_threat_assessment(unit_id, timestamp)
graph_manager.link_unit_to_predicted_path(unit_id, timestamp)
graph_manager.create_threat_correlation(unit_id1, unit_id2, correlation_type, confidence, timestamp)

# Query LSTM data
graph_manager.get_temporal_threat_evolution(unit_id, time_window_minutes=60)
graph_manager.get_high_threat_clusters(min_threat_level='SUSPICIOUS')
graph_manager.get_predicted_convergence_points()
graph_manager.get_lstm_temporal_graph(time_window_minutes=30)
```

### PostgreSQL DatabaseManager

```python
# Store LSTM data
db_manager.insert_trajectory_prediction(unit_id, current_lat, current_lon, predicted_positions, frame_number)
db_manager.insert_threat_assessment(unit_id, threat_level, confidence, probabilities, sequence_length, frame_number)
db_manager.insert_lstm_alert(unit_id, alert_type, threat_level, confidence, message, probabilities)
db_manager.track_threat_evolution(unit_id, previous_level, current_level, confidence_delta)

# Query LSTM data
db_manager.get_threat_history(unit_id, hours=24)
db_manager.get_trajectory_predictions(unit_id, limit=10)
db_manager.get_lstm_analytics_summary()
db_manager.acknowledge_lstm_alert(alert_id)
```

---

## Usage Example

### Complete Integration

```python
from video.tracker import VideoAnalyzer
from graph.neo4j import GraphManager
from database.postgres import DatabaseManager

# Setup databases
graph_manager = GraphManager("bolt://localhost:7687", "neo4j", "password")
db_manager = DatabaseManager("military_intelligence", "postgres", "password", "localhost", "5432")

# Initialize analyzer with database connections
analyzer = VideoAnalyzer("video.mp4", graph_manager, db_manager)

# Process video
while True:
    result, frame = analyzer.process_frame()
    if result is None:
        break
    
    # Data automatically stored in Neo4j and PostgreSQL
    # - Trajectory predictions
    # - Threat assessments
    # - Graph relationships
    # - Temporal patterns

# Query analytics
summary = db_manager.get_lstm_analytics_summary()
clusters = graph_manager.get_high_threat_clusters()
convergences = graph_manager.get_predicted_convergence_points()

# Cleanup
analyzer.cap.release()
graph_manager.close()
db_manager.close()
```

### Standalone Usage (No Databases)

```python
# Works without Neo4j/PostgreSQL
analyzer = VideoAnalyzer("video.mp4")  # No database connections

result, frame = analyzer.process_frame()
# LSTM predictions still work, just not persisted
```

---

## Setup Instructions

### 1. Install Dependencies

```bash
pip install neo4j psycopg2-binary torch
```

### 2. Setup Neo4j (Optional)

```bash
# Using Docker
docker run -d \
    --name neo4j \
    -p 7474:7474 -p 7687:7687 \
    -e NEO4J_AUTH=neo4j/password \
    neo4j:latest

# Or download from https://neo4j.com/download/
```

### 3. Setup PostgreSQL (Optional)

```bash
# Using Docker
docker run -d \
    --name postgres \
    -p 5432:5432 \
    -e POSTGRES_PASSWORD=password \
    -e POSTGRES_DB=military_intelligence \
    postgres:latest

# Or download from https://www.postgresql.org/download/
```

### 4. Configure Environment Variables

```bash
export NEO4J_URI="bolt://localhost:7687"
export NEO4J_USER="neo4j"
export NEO4J_PASSWORD="password"

export PG_DATABASE="military_intelligence"
export PG_USER="postgres"
export PG_PASSWORD="password"
export PG_HOST="localhost"
export PG_PORT="5432"
```

### 5. Run Integration Demo

```bash
cd backend
python lstm_db_integration.py path/to/video.mp4
```

---

## Data Retention & Performance

### Neo4j

- **Indexes**: Automatic on node IDs
- **Retention**: Manual cleanup recommended
- **Performance**: ~1-5ms per query
- **Cleanup Query**:
```cypher
// Delete old predictions (>1 day)
MATCH (p:PredictedPosition)
WHERE p.predicted_at < datetime() - duration({days: 1})
DETACH DELETE p
```

### PostgreSQL

- **Indexes**: Created on unit_id + timestamp
- **Retention**: Set up partitioning for large datasets
- **Performance**: ~2-10ms per query
- **Cleanup Query**:
```sql
-- Delete old data (>7 days)
DELETE FROM trajectory_predictions WHERE timestamp < NOW() - INTERVAL '7 days';
DELETE FROM threat_assessments WHERE timestamp < NOW() - INTERVAL '7 days';
```

---

## Visualization Examples

### Map Component
- **Current Position**: Marker
- **Predicted Path**: Dashed polyline (color-coded by threat)
- **Endpoint**: Small circle

### Graph Component
- **Units**: Blue circles
- **Threats**: Red diamonds
- **Predictions**: Purple octagons
- **Edges**: Color + style indicate relationship type

### Alert Panel
- **LSTM Alerts**: Show probability distribution
- **Threat Evolution**: Track changes over time

---

## Benefits

### Temporal Analysis
✅ Track threat evolution over time
✅ Identify escalating patterns
✅ Historical threat comparison

### Predictive Intelligence
✅ Forecast future positions
✅ Predict convergence points
✅ Early threat detection

### Graph Insights
✅ Relationship discovery
✅ Threat clustering
✅ Coordinated movement detection

### Historical Analytics
✅ Time-series threat data
✅ Confidence trend analysis
✅ Pattern frequency tracking

---

## Troubleshooting

### Neo4j Connection Issues
```python
# Check if Neo4j is running
curl http://localhost:7474

# Test connection
from neo4j import GraphDatabase
driver = GraphDatabase.driver("bolt://localhost:7687", auth=("neo4j", "password"))
driver.verify_connectivity()
```

### PostgreSQL Connection Issues
```python
# Check if PostgreSQL is running
psql -h localhost -U postgres -d military_intelligence

# Test connection
import psycopg2
conn = psycopg2.connect(dbname="military_intelligence", user="postgres", password="password")
```

### System Works Without Databases
The system gracefully degrades:
- If Neo4j unavailable → No graph storage (visualization still works)
- If PostgreSQL unavailable → No time-series storage (LSTM still works)
- LSTM predictions always work regardless of database availability

---

## Future Enhancements

1. **Real-time Graph Updates**: WebSocket streaming to graph visualization
2. **Advanced Temporal Queries**: Time-travel queries for pattern replay
3. **Predictive Alerts**: Alert on predicted future threats
4. **Automated Clustering**: Graph algorithms for threat group detection
5. **LSTM Retraining**: Online learning from operator feedback

---

## Complete Integration Summary

✅ **LSTM Models**: Trajectory prediction + Threat classification
✅ **Neo4j**: Graph relationships, temporal patterns
✅ **PostgreSQL**: Time-series data, analytics
✅ **Frontend**: Enhanced graph with LSTM edges
✅ **API**: Complete database methods
✅ **Demo**: Full integration example script

🚀 **Fully Operational** - Upload videos and watch AI-powered temporal intelligence tracking!
