# LSTM Integration Documentation

## Overview

The military command intelligence system now includes **two LSTM (Long Short-Term Memory) neural networks** for advanced AI-powered analysis:

1. **Trajectory Prediction LSTM** - Predicts future movement paths
2. **Threat Classification LSTM** - Classifies behavior as Normal/Suspicious/Hostile

---

## Features

### 1. Trajectory Prediction LSTM
- **Model Architecture**: 2-layer bidirectional LSTM with 64 hidden units
- **Input Features**: Position (x, y) and velocity (vx, vy) over last 10 frames
- **Output**: Predicted positions for next 5 frames (~2.5 seconds)
- **Visualization**: Dashed lines on map showing predicted future path
- **Color Coding**:
  - 🔵 Blue: Normal behavior prediction
  - 🟡 Yellow: Suspicious behavior prediction
  - 🔴 Red: Hostile behavior prediction

### 2. Threat Classification LSTM
- **Model Architecture**: 2-layer bidirectional LSTM with 128 hidden units + attention mechanism
- **Input Features**: Position, velocity, speed, direction changes over last 20 frames
- **Output Classes**:
  - **NORMAL** (Green): Standard movement patterns
  - **SUSPICIOUS** (Yellow): Anomalous but not immediately threatening
  - **HOSTILE** (Red): Highly threatening behavior detected
- **Confidence Scores**: Probability distribution across all three classes
- **Alert Generation**: Automatic alerts for SUSPICIOUS (HIGH) and HOSTILE (CRITICAL) classifications

---

## Technical Details

### File Structure
```
backend/
├── ml/
│   ├── __init__.py
│   ├── trajectory_lstm.py    # Trajectory prediction model
│   └── threat_lstm.py         # Threat classification model
├── video/
│   └── tracker.py             # Integration with video analyzer
└── requirements.txt           # Added: torch
```

### Model Components

#### TrajectoryLSTM (trajectory_lstm.py)
```python
Input: (batch, seq_len=10, features=4)  # x, y, vx, vy
LSTM: 2 layers × 64 hidden units
FC Layers: 64 → 32 → 2 (x, y predictions)
Output: 5 future positions
```

#### ThreatLSTM (threat_lstm.py)
```python
Input: (batch, seq_len=20, features=6)  # x, y, vx, vy, speed, direction_change
Bidirectional LSTM: 2 layers × 128 hidden units
Attention Mechanism: Weighted context aggregation
FC Layers: 256 → 64 → 32 → 3 (class scores)
Output: [P(normal), P(suspicious), P(hostile)]
```

### Integration Points

#### In VideoAnalyzer.process_frame():
1. **Position Update**: Feed current position + velocity to both models
2. **Trajectory Prediction**: Get predicted future positions (every frame)
3. **Threat Classification**: Classify movement pattern (minimum 5 frames history)
4. **Data Enrichment**: Add predictions to units data structure
5. **Alert Generation**: Create alerts for suspicious/hostile classifications (with 120-frame cooldown)

---

## Data Flow

```
Video Frame
    ↓
YOLOv8 Detection
    ↓
Object Tracking (centroid-based)
    ↓
Calculate Velocity (vx, vy)
    ↓
┌──────────────────────────────────┐
│  LSTM Models (Parallel)          │
│                                  │
│  TrajectoryPredictor             │  ThreatClassifier
│  - Input: last 10 positions      │  - Input: last 20 positions
│  - Output: 5 future positions    │  - Output: threat probabilities
└──────────────────────────────────┘
    ↓
Enrich Units Data
    ↓
WebSocket Broadcast
    ↓
Frontend Visualization
```

---

## Frontend Visualization

### Map Component (Map.jsx)
- **Current Position**: Standard marker
- **Predicted Trajectory**: Dashed polyline from current position to predicted endpoint
- **Endpoint Marker**: Small circle at final predicted position
- **Popup Info**: Shows LSTM threat level and confidence

### Alerts Component (Alerts.jsx)
- **LSTM Alerts**: Special alert type showing "LSTM: [THREAT_NAME] Behavior"
- **AI Analysis Panel**: Displays probability distribution:
  - Normal: X%
  - Suspicious: Y%
  - Hostile: Z%
- **Confidence**: Shows model confidence (0-100%)

---

## Model Initialization

### Pre-trained Weights
Currently using **synthetic initialization** with Xavier/He initialization patterns:
- Trajectory LSTM: Xavier normal initialization
- Threat LSTM: Orthogonal initialization for LSTM, Kaiming for FC layers

### Production Deployment
To use real trained models:
1. Train models on historical military tracking data
2. Save weights: `torch.save(model.state_dict(), 'trajectory_lstm_weights.pth')`
3. Load in `_initialize_pretrained()`: `self.model.load_state_dict(torch.load('weights.pth'))`

---

## Alert System

### LSTM Threat Alerts
```python
Alert {
    id: 'alert-lstm-{unit_name}-{frame}',
    level: 'CRITICAL' | 'HIGH',  # Based on threat level
    type: 'LSTM: SUSPICIOUS Behavior' | 'LSTM: HOSTILE Behavior',
    message: '{unit_name} classified as {threat} by AI model (confidence: X%)',
    confidence: 0.0 - 1.0,
    pattern: 'AI Classification',
    recommendations: [
        'Review movement history',
        'Increase surveillance priority',
        'Validate AI classification'
    ],
    lstm_probs: {
        normal: 0.05,
        suspicious: 0.35,
        hostile: 0.60
    }
}
```

### Cooldown System
- **Duration**: 120 frames (~60 seconds at 2 FPS)
- **Per-Unit**: Separate cooldown for each tracked object
- **Purpose**: Prevent alert spam for persistent threats

---

## Performance Considerations

### CPU vs GPU
- **Automatic Device Selection**: Uses CUDA if available, CPU otherwise
- **CPU Performance**: ~5-10ms per inference (acceptable for 2 FPS processing)
- **GPU Performance**: ~1-2ms per inference (enables higher FPS processing)

### Memory Usage
- **Trajectory Model**: ~500KB parameters
- **Threat Model**: ~2MB parameters
- **History Storage**: O(n) per tracked object (max 20 positions × 6 features)

### Optimization Tips
- **Batch Processing**: Process multiple units simultaneously
- **Model Quantization**: Convert to INT8 for faster inference
- **ONNX Export**: Use ONNX Runtime for production deployment

---

## Usage Example

### Backend (Automatic)
```python
# In VideoAnalyzer.__init__():
self.trajectory_predictor = TrajectoryPredictor(sequence_length=10, prediction_horizon=5)
self.threat_classifier = ThreatClassifier(sequence_length=20)

# In process_frame():
# 1. Update models
self.trajectory_predictor.update_position(unit_name, x, y, vx, vy)
self.threat_classifier.update_sequence(unit_name, x, y, vx, vy)

# 2. Get predictions
trajectory_predictions = self.trajectory_predictor.predict_all()
threat_classifications = self.threat_classifier.classify_all()

# 3. Enrich data
units_data[unit_name]['predicted_path'] = predicted_gps
units_data[unit_name]['threat_level'] = 'SUSPICIOUS'
units_data[unit_name]['threat_confidence'] = 0.87
```

### Frontend (Automatic)
```jsx
// Map shows predicted trajectory
{unit.predicted_path && (
    <Polyline 
        positions={unit.predicted_path} 
        pathOptions={{ dashArray: '5, 10', color: threatColor }}
    />
)}

// Alert shows LSTM probabilities
{alert.lstm_probs && (
    <div>
        Normal: {alert.lstm_probs.normal * 100}%
        Suspicious: {alert.lstm_probs.suspicious * 100}%
        Hostile: {alert.lstm_probs.hostile * 100}%
    </div>
)}
```

---

## Installation

### Install PyTorch
```bash
cd backend
pip install -r requirements.txt

# OR manually:
pip install torch
```

### Verify Installation
```bash
python -c "import torch; print(torch.__version__); print('CUDA:', torch.cuda.is_available())"
```

---

## Training Your Own Models

### Trajectory LSTM Training
```python
from ml.trajectory_lstm import TrajectoryLSTM
import torch.nn as nn
import torch.optim as optim

model = TrajectoryLSTM()
criterion = nn.MSELoss()
optimizer = optim.Adam(model.parameters(), lr=0.001)

# Training loop
for epoch in range(100):
    for batch in train_loader:
        inputs, targets = batch  # (batch, seq_len, 4), (batch, 2)
        predictions, _ = model(inputs)
        loss = criterion(predictions, targets)
        
        optimizer.zero_grad()
        loss.backward()
        optimizer.step()

# Save weights
torch.save(model.state_dict(), 'trajectory_lstm_weights.pth')
```

### Threat LSTM Training
```python
from ml.threat_lstm import ThreatLSTM
import torch.nn as nn
import torch.optim as optim

model = ThreatLSTM()
criterion = nn.CrossEntropyLoss()
optimizer = optim.Adam(model.parameters(), lr=0.001)

# Training loop
for epoch in range(100):
    for batch in train_loader:
        inputs, labels = batch  # (batch, seq_len, 6), (batch,)
        scores, probs = model(inputs)
        loss = criterion(scores, labels)
        
        optimizer.zero_grad()
        loss.backward()
        optimizer.step()

# Save weights
torch.save(model.state_dict(), 'threat_lstm_weights.pth')
```

---

## Troubleshooting

### Issue: No predictions showing
**Solution**: Ensure units have sufficient history (3+ frames for trajectory, 5+ for threat)

### Issue: All threats classified as NORMAL
**Solution**: Models need training on real data. Current weights are random initialization.

### Issue: High memory usage
**Solution**: Reduce `sequence_length` or clear old objects: `predictor.clear_object(unit_name)`

### Issue: Slow inference
**Solution**: 
- Use GPU: Install CUDA + `pip install torch --index-url https://download.pytorch.org/whl/cu118`
- Reduce model size: Set `hidden_size=32` instead of 64/128

---

## Future Enhancements

1. **Model Training**: Train on real military surveillance data
2. **Additional Features**: Add terrain, weather, time-of-day features
3. **Multi-Object Interaction**: Model group behaviors and coordinated movements
4. **Uncertainty Quantification**: Monte Carlo dropout for prediction uncertainty
5. **Online Learning**: Continuous model updates from operator feedback
6. **Attention Visualization**: Show which time steps influenced classification
7. **Explainability**: SHAP values for feature importance

---

## References

- PyTorch LSTM: https://pytorch.org/docs/stable/generated/torch.nn.LSTM.html
- Attention Mechanisms: https://arxiv.org/abs/1409.0473
- Trajectory Prediction: https://arxiv.org/abs/1803.10892
- Threat Assessment: https://arxiv.org/abs/2008.11111

---

## License

This LSTM integration is part of the Military Command Intelligence System.
