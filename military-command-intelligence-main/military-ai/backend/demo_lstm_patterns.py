"""
Visual demonstration of LSTM predictions
Shows how the models work with different movement patterns
"""

from ml.trajectory_lstm import TrajectoryPredictor
from ml.threat_lstm import ThreatClassifier
import numpy as np

def demo_pattern(name, positions):
    """Demonstrate LSTM predictions for a movement pattern"""
    print(f"\n{'='*70}")
    print(f"PATTERN: {name}")
    print('='*70)
    
    trajectory_predictor = TrajectoryPredictor(sequence_length=10, prediction_horizon=5)
    threat_classifier = ThreatClassifier(sequence_length=20)
    
    object_id = f"Demo_{name.replace(' ', '_')}"
    
    # Feed positions
    for i, (x, y) in enumerate(positions):
        if i > 0:
            vx = x - positions[i-1][0]
            vy = y - positions[i-1][1]
        else:
            vx, vy = 0, 0
        
        trajectory_predictor.update_position(object_id, x, y, vx, vy)
        threat_classifier.update_sequence(object_id, x, y, vx, vy)
    
    # Get predictions
    predictions = trajectory_predictor.predict_trajectory(object_id)
    threat_info = threat_classifier.classify_threat(object_id)
    
    # Display results
    print(f"\n📍 Movement Pattern ({len(positions)} frames):")
    print(f"   Start: ({positions[0][0]:.0f}, {positions[0][1]:.0f})")
    print(f"   End:   ({positions[-1][0]:.0f}, {positions[-1][1]:.0f})")
    
    if predictions:
        print(f"\n🎯 Trajectory Predictions (next 5 positions):")
        for i, (px, py) in enumerate(predictions, 1):
            print(f"   Frame +{i}: ({px:.1f}, {py:.1f})")
    
    if threat_info:
        print(f"\n🚨 Threat Assessment:")
        print(f"   Level: {threat_info['threat_name']}")
        print(f"   Confidence: {threat_info['confidence']:.1%}")
        print(f"   Probabilities:")
        print(f"      🟢 Normal:     {threat_info['probabilities']['normal']:.1%}")
        print(f"      🟡 Suspicious: {threat_info['probabilities']['suspicious']:.1%}")
        print(f"      🔴 Hostile:    {threat_info['probabilities']['hostile']:.1%}")
        
        if threat_info['threat_level'] >= 1:
            print(f"\n   ⚠️  ALERT TRIGGERED: {threat_info['threat_name']} behavior detected!")

def main():
    print("\n" + "="*70)
    print("LSTM PATTERN RECOGNITION DEMONSTRATION")
    print("="*70)
    print("\nThis demo shows how LSTM models analyze different movement patterns.")
    print("The models are initialized with random weights (not trained),")
    print("but they still demonstrate the prediction and classification pipeline.")
    
    # Pattern 1: Straight line (Normal)
    straight = [(100 + i*5, 100) for i in range(30)]
    demo_pattern("Straight Line Movement", straight)
    
    # Pattern 2: Circular loop (Suspicious)
    center_x, center_y, radius = 320, 240, 60
    circular = [
        (center_x + radius * np.cos(i/5 * 2*np.pi), 
         center_y + radius * np.sin(i/5 * 2*np.pi))
        for i in range(30)
    ]
    demo_pattern("Circular Looping", circular)
    
    # Pattern 3: Erratic zigzag (Potentially Hostile)
    zigzag = []
    x, y = 200, 200
    for i in range(30):
        x += np.random.randint(-20, 20)
        y += np.random.randint(-20, 20)
        zigzag.append((x, y))
    demo_pattern("Erratic Zigzag", zigzag)
    
    # Pattern 4: Slow convergence
    convergence = [(300 - i*5, 200 - i*3) for i in range(30)]
    demo_pattern("Linear Convergence", convergence)
    
    print("\n" + "="*70)
    print("DEMONSTRATION COMPLETE")
    print("="*70)
    print("\n💡 Key Takeaways:")
    print("   • Trajectory LSTM predicts future positions based on movement history")
    print("   • Threat LSTM classifies patterns into Normal/Suspicious/Hostile")
    print("   • Both models work in real-time during video processing")
    print("   • Predictions appear as dashed lines on the map interface")
    print("   • Alerts are generated automatically for suspicious behavior")
    print("\n🎓 For production use, train models on labeled surveillance data")
    print("   to get accurate threat classifications!")
    print("\n🚀 Ready to process videos with AI-powered intelligence!\n")

if __name__ == "__main__":
    main()
