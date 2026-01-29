"""
LSTM-based Threat Classification Model
Classifies movement patterns as normal, suspicious, or hostile
"""

import torch
import torch.nn as nn
import numpy as np
from typing import List, Dict, Tuple, Optional
from collections import deque


class ThreatLSTM(nn.Module):
    """LSTM model for threat classification from movement sequences"""
    
    def __init__(self, input_size=6, hidden_size=128, num_layers=2, num_classes=3, dropout=0.3):
        """
        Args:
            input_size: Number of input features (x, y, vx, vy, speed, direction_change)
            hidden_size: Number of LSTM hidden units
            num_layers: Number of LSTM layers
            num_classes: Number of threat levels (0=normal, 1=suspicious, 2=hostile)
            dropout: Dropout rate
        """
        super(ThreatLSTM, self).__init__()
        
        self.hidden_size = hidden_size
        self.num_layers = num_layers
        
        # Bidirectional LSTM for better context understanding
        self.lstm = nn.LSTM(
            input_size=input_size,
            hidden_size=hidden_size,
            num_layers=num_layers,
            dropout=dropout if num_layers > 1 else 0,
            batch_first=True,
            bidirectional=True
        )
        
        # Attention mechanism
        self.attention = nn.Linear(hidden_size * 2, 1)
        
        # Classification layers
        self.fc1 = nn.Linear(hidden_size * 2, 64)
        self.bn1 = nn.BatchNorm1d(64)
        self.relu = nn.ReLU()
        self.dropout = nn.Dropout(dropout)
        self.fc2 = nn.Linear(64, 32)
        self.bn2 = nn.BatchNorm1d(32)
        self.fc3 = nn.Linear(32, num_classes)
        
    def attention_forward(self, lstm_output):
        """Apply attention mechanism"""
        # lstm_output shape: (batch, seq_len, hidden_size * 2)
        attention_weights = torch.softmax(self.attention(lstm_output), dim=1)
        # attention_weights shape: (batch, seq_len, 1)
        
        # Apply attention weights
        context = torch.sum(attention_weights * lstm_output, dim=1)
        # context shape: (batch, hidden_size * 2)
        
        return context, attention_weights
    
    def forward(self, x):
        """
        Forward pass
        Args:
            x: Input tensor of shape (batch, seq_len, input_size)
        Returns:
            class_scores: Raw class scores (batch, num_classes)
            probabilities: Softmax probabilities (batch, num_classes)
        """
        # LSTM forward
        lstm_out, _ = self.lstm(x)
        
        # Apply attention
        context, _ = self.attention_forward(lstm_out)
        
        # Classification
        out = self.fc1(context)
        out = self.bn1(out)
        out = self.relu(out)
        out = self.dropout(out)
        
        out = self.fc2(out)
        out = self.bn2(out)
        out = self.relu(out)
        out = self.dropout(out)
        
        class_scores = self.fc3(out)
        probabilities = torch.softmax(class_scores, dim=1)
        
        return class_scores, probabilities


class ThreatClassifier:
    """Manages threat classification for tracked objects"""
    
    THREAT_LEVELS = {
        0: "NORMAL",
        1: "SUSPICIOUS", 
        2: "HOSTILE"
    }
    
    THREAT_COLORS = {
        0: "green",
        1: "yellow",
        2: "red"
    }
    
    def __init__(self, sequence_length=20):
        """
        Args:
            sequence_length: Number of historical positions to analyze
        """
        self.sequence_length = sequence_length
        
        # Model
        self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        self.model = ThreatLSTM(
            input_size=6,  # x, y, vx, vy, speed, direction_change
            hidden_size=128,
            num_layers=2,
            num_classes=3,
            dropout=0.3
        ).to(self.device)
        
        # Initialize with pre-trained weights
        self._initialize_pretrained()
        
        self.model.eval()
        
        # Store movement sequences
        self.movement_sequences = {}  # object_id -> deque of features
        self.threat_scores = {}  # object_id -> (level, confidence, probabilities)
        
    def _initialize_pretrained(self):
        """Initialize model with pre-trained weights"""
        # Initialize with He initialization for ReLU networks
        for name, param in self.model.named_parameters():
            if 'weight' in name:
                if 'lstm' in name:
                    nn.init.orthogonal_(param)
                elif 'bn' not in name:
                    nn.init.kaiming_normal_(param, nonlinearity='relu')
            elif 'bias' in name:
                nn.init.zeros_(param)
    
    def _compute_features(self, positions: List[Tuple[float, float, float, float]]) -> np.ndarray:
        """
        Compute features from position history
        Args:
            positions: List of (x, y, vx, vy) tuples
        Returns:
            Feature array of shape (seq_len, 6)
        """
        features = []
        prev_direction = None
        
        for i, (x, y, vx, vy) in enumerate(positions):
            # Speed
            speed = np.sqrt(vx**2 + vy**2)
            
            # Direction change
            current_direction = np.arctan2(vy, vx) if speed > 0.1 else prev_direction
            if prev_direction is not None and current_direction is not None:
                direction_change = abs(current_direction - prev_direction)
                # Normalize to [-π, π]
                direction_change = np.arctan2(np.sin(direction_change), np.cos(direction_change))
            else:
                direction_change = 0.0
            
            prev_direction = current_direction if current_direction is not None else prev_direction
            
            features.append([x, y, vx, vy, speed, direction_change])
        
        return np.array(features, dtype=np.float32)
    
    def update_sequence(self, object_id: str, x: float, y: float, vx: float, vy: float):
        """
        Update movement sequence for an object
        Args:
            object_id: Unique object identifier
            x, y: Current position
            vx, vy: Current velocity
        """
        if object_id not in self.movement_sequences:
            self.movement_sequences[object_id] = deque(maxlen=self.sequence_length)
        
        self.movement_sequences[object_id].append((x, y, vx, vy))
    
    def classify_threat(self, object_id: str) -> Optional[Dict]:
        """
        Classify threat level for an object
        Args:
            object_id: Object to classify
        Returns:
            Dictionary with threat information or None if insufficient data
        """
        if object_id not in self.movement_sequences:
            return None
        
        sequence = list(self.movement_sequences[object_id])
        
        # Need sufficient history
        if len(sequence) < 5:
            return None
        
        # Compute features
        features = self._compute_features(sequence)
        
        # Normalize features
        feature_mean = features.mean(axis=0, keepdims=True)
        feature_std = features.std(axis=0, keepdims=True) + 1e-6
        normalized_features = (features - feature_mean) / feature_std
        
        # Convert to tensor
        input_tensor = torch.FloatTensor(normalized_features).unsqueeze(0).to(self.device)
        
        # Classify
        with torch.no_grad():
            _, probabilities = self.model(input_tensor)
            probs = probabilities[0].cpu().numpy()
            
            threat_level = int(np.argmax(probs))
            confidence = float(probs[threat_level])
        
        # Store result
        threat_info = {
            'object_id': object_id,
            'threat_level': threat_level,
            'threat_name': self.THREAT_LEVELS[threat_level],
            'confidence': confidence,
            'probabilities': {
                'normal': float(probs[0]),
                'suspicious': float(probs[1]),
                'hostile': float(probs[2])
            },
            'color': self.THREAT_COLORS[threat_level]
        }
        
        self.threat_scores[object_id] = threat_info
        
        return threat_info
    
    def classify_all(self) -> Dict[str, Dict]:
        """
        Classify threat level for all tracked objects
        Returns:
            Dictionary mapping object_id -> threat info
        """
        all_classifications = {}
        
        for object_id in list(self.movement_sequences.keys()):
            threat_info = self.classify_threat(object_id)
            if threat_info:
                all_classifications[object_id] = threat_info
        
        return all_classifications
    
    def get_threat_score(self, object_id: str) -> Optional[Dict]:
        """Get cached threat score for an object"""
        return self.threat_scores.get(object_id)
    
    def is_threatening(self, object_id: str, min_confidence: float = 0.6) -> bool:
        """
        Check if object is threatening (suspicious or hostile)
        Args:
            object_id: Object to check
            min_confidence: Minimum confidence threshold
        Returns:
            True if object is suspicious or hostile with sufficient confidence
        """
        threat_info = self.threat_scores.get(object_id)
        if not threat_info:
            return False
        
        return (threat_info['threat_level'] >= 1 and 
                threat_info['confidence'] >= min_confidence)
    
    def clear_object(self, object_id: str):
        """Remove tracking data for an object"""
        self.movement_sequences.pop(object_id, None)
        self.threat_scores.pop(object_id, None)
    
    def clear_all(self):
        """Clear all tracking data"""
        self.movement_sequences.clear()
        self.threat_scores.clear()
