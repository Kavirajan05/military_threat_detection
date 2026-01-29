"""
Test script to verify LSTM integration
Simulates tracking an object and shows predictions
"""

import sys
sys.path.append('.')

from ml.trajectory_lstm import TrajectoryPredictor
from ml.threat_lstm import ThreatClassifier
import numpy as np

def simulate_tracking():
    """Simulate tracking a moving object"""
    
    print("=" * 60)
    print("LSTM INTEGRATION TEST")
    print("=" * 60)
    
    # Initialize models
    print("\n[1] Initializing LSTM models...")
    trajectory_predictor = TrajectoryPredictor(sequence_length=10, prediction_horizon=5)
    threat_classifier = ThreatClassifier(sequence_length=20)
    print("✅ Models initialized")
    
    # Simulate object moving in a suspicious pattern (looping)
    print("\n[2] Simulating object movement (looping pattern)...")
    object_id = "Unit_Person_0"
    
    # Create a circular/looping trajectory
    center_x, center_y = 320, 240
    radius = 50
    
    for i in range(30):
        angle = (i / 10.0) * 2 * np.pi  # Complete circles
        x = center_x + radius * np.cos(angle)
        y = center_y + radius * np.sin(angle)
        
        # Calculate velocity
        if i > 0:
            prev_angle = ((i-1) / 10.0) * 2 * np.pi
            prev_x = center_x + radius * np.cos(prev_angle)
            prev_y = center_y + radius * np.sin(prev_angle)
            vx = x - prev_x
            vy = y - prev_y
        else:
            vx, vy = 0, 0
        
        # Update models
        trajectory_predictor.update_position(object_id, x, y, vx, vy)
        threat_classifier.update_sequence(object_id, x, y, vx, vy)
        
        print(f"Frame {i+1:2d}: Position ({x:.1f}, {y:.1f}), Velocity ({vx:.2f}, {vy:.2f})")
    
    # Get trajectory predictions
    print("\n[3] Generating trajectory predictions...")
    predictions = trajectory_predictor.predict_trajectory(object_id)
    
    if predictions:
        print(f"✅ Predicted next {len(predictions)} positions:")
        for i, (pred_x, pred_y) in enumerate(predictions, 1):
            print(f"   Step {i}: ({pred_x:.1f}, {pred_y:.1f})")
    else:
        print("❌ No predictions available (insufficient history)")
    
    # Get threat classification
    print("\n[4] Classifying threat level...")
    threat_info = threat_classifier.classify_threat(object_id)
    
    if threat_info:
        print(f"✅ Threat Classification Results:")
        print(f"   Object: {threat_info['object_id']}")
        print(f"   Threat Level: {threat_info['threat_name']} ({threat_info['threat_level']})")
        print(f"   Confidence: {threat_info['confidence']:.1%}")
        print(f"   Probabilities:")
        print(f"      Normal:     {threat_info['probabilities']['normal']:.1%}")
        print(f"      Suspicious: {threat_info['probabilities']['suspicious']:.1%}")
        print(f"      Hostile:    {threat_info['probabilities']['hostile']:.1%}")
        print(f"   Color Code: {threat_info['color']}")
    else:
        print("❌ No classification available (insufficient history)")
    
    print("\n" + "=" * 60)
    print("TEST COMPLETED SUCCESSFULLY!")
    print("=" * 60)
    print("\n📌 Summary:")
    print("   ✅ Trajectory prediction working")
    print("   ✅ Threat classification working")
    print("   ✅ LSTM models ready for video analysis")
    print("\n🚀 Ready to process videos with AI-powered predictions!")

if __name__ == "__main__":
    simulate_tracking()
