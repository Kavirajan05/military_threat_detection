"""
LSTM Integration with Neo4j and PostgreSQL - Complete Example
Demonstrates how to use LSTM predictions with graph and relational databases
"""

import os
from video.tracker import VideoAnalyzer
from graph.neo4j import GraphManager
from database.postgres import DatabaseManager
from datetime import datetime

def setup_databases():
    """Setup database connections (use environment variables or config in production)"""
    
    # Neo4j configuration
    neo4j_uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    neo4j_user = os.getenv("NEO4J_USER", "neo4j")
    neo4j_password = os.getenv("NEO4J_PASSWORD", "password")
    
    # PostgreSQL configuration
    pg_dbname = os.getenv("PG_DATABASE", "military_intelligence")
    pg_user = os.getenv("PG_USER", "postgres")
    pg_password = os.getenv("PG_PASSWORD", "password")
    pg_host = os.getenv("PG_HOST", "localhost")
    pg_port = os.getenv("PG_PORT", "5432")
    
    try:
        graph_manager = GraphManager(neo4j_uri, neo4j_user, neo4j_password)
        print("✅ Connected to Neo4j")
    except Exception as e:
        print(f"⚠️  Neo4j not available: {e}")
        print("   Continuing without graph database...")
        graph_manager = None
    
    try:
        db_manager = DatabaseManager(pg_dbname, pg_user, pg_password, pg_host, pg_port)
        print("✅ Connected to PostgreSQL")
    except Exception as e:
        print(f"⚠️  PostgreSQL not available: {e}")
        print("   Continuing without relational database...")
        db_manager = None
    
    return graph_manager, db_manager


def analyze_video_with_lstm(video_path, graph_manager=None, db_manager=None):
    """
    Analyze video with LSTM predictions and store in databases
    
    This demonstrates the complete integration:
    1. Video processing with YOLOv8
    2. Object tracking
    3. LSTM trajectory prediction
    4. LSTM threat classification
    5. Neo4j graph storage
    6. PostgreSQL relational storage
    """
    
    print("="*70)
    print("LSTM-POWERED VIDEO ANALYSIS WITH DATABASE INTEGRATION")
    print("="*70)
    
    # Initialize video analyzer with database connections
    analyzer = VideoAnalyzer(video_path, graph_manager, db_manager)
    
    print(f"\n📹 Video: {video_path}")
    print(f"   Resolution: {analyzer.frame_width}x{analyzer.frame_height}")
    print(f"   FPS: {analyzer.fps}")
    
    frame_count = 0
    max_frames = 100  # Process 100 frames for demo
    
    print(f"\n🚀 Processing {max_frames} frames...")
    
    while frame_count < max_frames:
        result, annotated_frame = analyzer.process_frame()
        
        if result is None:
            print(f"\n✅ Video ended at frame {frame_count}")
            break
        
        frame_count += 1
        
        # Print progress every 10 frames
        if frame_count % 10 == 0:
            units_count = len(result['units'])
            alerts_count = len(result['alerts'])
            graph_edges_count = len(result['graph'])
            
            print(f"   Frame {frame_count}: {units_count} units, {alerts_count} alerts, {graph_edges_count} graph edges")
            
            # Show LSTM predictions
            for unit_name, unit_info in result['units'].items():
                if 'threat_level' in unit_info:
                    level = unit_info['threat_level']
                    conf = unit_info['threat_confidence']
                    pred_count = len(unit_info.get('predicted_path', []))
                    print(f"      {unit_name}: {level} ({conf:.1%}) | {pred_count} predicted positions")
    
    print(f"\n✅ Processed {frame_count} frames")
    
    # Query LSTM analytics if databases available
    if db_manager:
        print("\n" + "="*70)
        print("POSTGRESQL LSTM ANALYTICS")
        print("="*70)
        
        try:
            summary = db_manager.get_lstm_analytics_summary()
            if summary:
                hostile, suspicious, normal, unack_alerts = summary
                print(f"   Hostile units:     {hostile or 0}")
                print(f"   Suspicious units:  {suspicious or 0}")
                print(f"   Normal units:      {normal or 0}")
                print(f"   Unack. alerts:     {unack_alerts or 0}")
        except Exception as e:
            print(f"   Could not retrieve analytics: {e}")
    
    if graph_manager:
        print("\n" + "="*70)
        print("NEO4J TEMPORAL GRAPH ANALYTICS")
        print("="*70)
        
        try:
            # Get high threat clusters
            clusters = graph_manager.get_high_threat_clusters()
            print(f"   High-threat clusters: {len(clusters)}")
            for cluster in clusters[:5]:  # Show first 5
                print(f"      {cluster['unit_id']}: {cluster['threat_level']} ({cluster['confidence']:.1%})")
            
            # Get predicted convergence points
            convergences = graph_manager.get_predicted_convergence_points()
            print(f"\n   Predicted convergences: {len(convergences)}")
            for conv in convergences[:3]:  # Show first 3
                print(f"      {conv['unit1']} + {conv['unit2']} in {conv['time_steps_ahead']} steps")
        except Exception as e:
            print(f"   Could not retrieve graph analytics: {e}")
    
    # Cleanup
    analyzer.cap.release()
    
    print("\n" + "="*70)
    print("ANALYSIS COMPLETE")
    print("="*70)
    print("\n📊 Data stored in:")
    if graph_manager:
        print("   ✅ Neo4j - Temporal graph relationships")
    if db_manager:
        print("   ✅ PostgreSQL - Time-series threat data")
    print("\n🔍 Query databases to explore:")
    print("   • Threat evolution over time")
    print("   • Predicted convergence points")
    print("   • LSTM confidence trends")
    print("   • Spatial-temporal patterns")


def query_threat_evolution_example(db_manager, unit_id):
    """Example: Query how a unit's threat level evolved over time"""
    
    print(f"\n🔍 Threat Evolution for {unit_id}:")
    print("-" * 50)
    
    history = db_manager.get_threat_history(unit_id, hours=24)
    
    if not history:
        print(f"   No threat history found for {unit_id}")
        return
    
    for threat_level, confidence, hostile_prob, timestamp, frame in history:
        print(f"   Frame {frame} @ {timestamp}:")
        print(f"      Level: {threat_level} (confidence: {confidence:.1%})")
        print(f"      Hostile probability: {hostile_prob:.1%}")


def query_graph_predictions_example(graph_manager, unit_id):
    """Example: Query LSTM predictions from Neo4j graph"""
    
    print(f"\n🔍 LSTM Graph Data for {unit_id}:")
    print("-" * 50)
    
    evolution = graph_manager.get_temporal_threat_evolution(unit_id, time_window_minutes=60)
    
    if not evolution:
        print(f"   No graph data found for {unit_id}")
        return
    
    for record in evolution:
        print(f"   {record['timestamp']}:")
        print(f"      Level: {record['level']} (confidence: {record['confidence']:.1%})")
        print(f"      Hostile: {record['hostile_prob']:.1%}")


if __name__ == "__main__":
    import sys
    
    print("\n" + "="*70)
    print("LSTM + NEO4J + POSTGRESQL INTEGRATION DEMO")
    print("="*70)
    
    # Setup databases
    print("\n[1] Connecting to databases...")
    graph_manager, db_manager = setup_databases()
    
    # Check if video path provided
    if len(sys.argv) > 1:
        video_path = sys.argv[1]
    else:
        print("\n⚠️  No video path provided")
        print("Usage: python lstm_db_integration.py <path_to_video>")
        print("\nUsing default (will fail if video doesn't exist):")
        video_path = "test_video.mp4"
    
    if not os.path.exists(video_path):
        print(f"\n❌ Video file not found: {video_path}")
        print("\nTo use this demo:")
        print("1. Provide a video file path as argument")
        print("2. Ensure Neo4j is running (optional)")
        print("3. Ensure PostgreSQL is running (optional)")
        print("\nExample:")
        print("   python lstm_db_integration.py /path/to/your/video.mp4")
        sys.exit(1)
    
    # Analyze video
    print("\n[2] Analyzing video with LSTM...")
    analyze_video_with_lstm(video_path, graph_manager, db_manager)
    
    # Example queries
    if db_manager:
        print("\n[3] Example PostgreSQL Queries...")
        try:
            query_threat_evolution_example(db_manager, "Unit_Person_0")
        except Exception as e:
            print(f"   Could not query: {e}")
    
    if graph_manager:
        print("\n[4] Example Neo4j Queries...")
        try:
            query_graph_predictions_example(graph_manager, "Unit_Person_0")
        except Exception as e:
            print(f"   Could not query: {e}")
    
    # Cleanup
    if graph_manager:
        graph_manager.close()
    if db_manager:
        db_manager.close()
    
    print("\n✅ Demo complete!\n")
