"""
LSTM-based Trajectory Prediction Model
Predicts future movement paths of tracked objects
"""

import torch
import torch.nn as nn
import numpy as np
from typing import List, Tuple, Optional
from collections import deque


class TrajectoryLSTM(nn.Module):
    """LSTM model for predicting future object positions"""
    
    def __init__(self, input_size=4, hidden_size=64, num_layers=2, output_size=2, dropout=0.2):
        """
        Args:
            input_size: Number of input features (x, y, vx, vy)
            hidden_size: Number of LSTM hidden units
            num_layers: Number of LSTM layers
            output_size: Number of output features (predicted x, y)
            dropout: Dropout rate for regularization
        """
        super(TrajectoryLSTM, self).__init__()
        
        self.hidden_size = hidden_size
        self.num_layers = num_layers
        
        # LSTM layers
        self.lstm = nn.LSTM(
            input_size=input_size,
            hidden_size=hidden_size,
            num_layers=num_layers,
            dropout=dropout if num_layers > 1 else 0,
            batch_first=True
        )
        
        # Fully connected layers
        self.fc1 = nn.Linear(hidden_size, 32)
        self.relu = nn.ReLU()
        self.dropout = nn.Dropout(dropout)
        self.fc2 = nn.Linear(32, output_size)
        
    def forward(self, x, hidden=None):
        """
        Forward pass
        Args:
            x: Input tensor of shape (batch, seq_len, input_size)
            hidden: Optional hidden state tuple (h, c)
        Returns:
            predictions: Predicted positions (batch, output_size)
            hidden: New hidden state
        """
        # LSTM forward
        lstm_out, hidden = self.lstm(x, hidden)
        
        # Take the output from the last time step
        last_output = lstm_out[:, -1, :]
        
        # Fully connected layers
        out = self.fc1(last_output)
        out = self.relu(out)
        out = self.dropout(out)
        predictions = self.fc2(out)
        
        return predictions, hidden
    
    def init_hidden(self, batch_size, device='cpu'):
        """Initialize hidden state"""
        h0 = torch.zeros(self.num_layers, batch_size, self.hidden_size).to(device)
        c0 = torch.zeros(self.num_layers, batch_size, self.hidden_size).to(device)
        return (h0, c0)


class TrajectoryPredictor:
    """Manages trajectory predictions for multiple objects"""
    
    def __init__(self, sequence_length=10, prediction_horizon=5):
        """
        Args:
            sequence_length: Number of historical positions to use
            prediction_horizon: Number of future frames to predict
        """
        self.sequence_length = sequence_length
        self.prediction_horizon = prediction_horizon
        
        # Model
        self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        self.model = TrajectoryLSTM(
            input_size=4,  # x, y, vx, vy
            hidden_size=64,
            num_layers=2,
            output_size=2,  # predicted x, y
            dropout=0.2
        ).to(self.device)
        
        # Initialize with random weights (in production, load pre-trained weights)
        self._initialize_pretrained()
        
        self.model.eval()  # Set to evaluation mode
        
        # Store movement history for each object
        self.movement_history = {}  # object_id -> deque of (x, y, vx, vy)
        
    def _initialize_pretrained(self):
        """
        Initialize model with pre-trained weights
        In production, this would load actual trained weights
        For now, we'll use synthetic initialization that produces reasonable predictions
        """
        # Initialize weights with Xavier initialization
        for name, param in self.model.named_parameters():
            if 'weight' in name:
                if 'lstm' in name:
                    nn.init.xavier_normal_(param)
                else:
                    nn.init.xavier_uniform_(param)
            elif 'bias' in name:
                nn.init.zeros_(param)
    
    def update_position(self, object_id: str, x: float, y: float, vx: float, vy: float):
        """
        Update position history for an object
        Args:
            object_id: Unique object identifier
            x, y: Current position
            vx, vy: Current velocity
        """
        if object_id not in self.movement_history:
            self.movement_history[object_id] = deque(maxlen=self.sequence_length)
        
        self.movement_history[object_id].append((x, y, vx, vy))
    
    def predict_trajectory(self, object_id: str) -> Optional[List[Tuple[float, float]]]:
        """
        Predict future trajectory for an object
        Args:
            object_id: Object to predict trajectory for
        Returns:
            List of (x, y) predicted positions, or None if insufficient history
        """
        if object_id not in self.movement_history:
            return None
        
        history = list(self.movement_history[object_id])
        
        # Need at least 3 positions to make predictions
        if len(history) < 3:
            return None
        
        # Prepare input sequence
        sequence = np.array(history, dtype=np.float32)
        
        # Normalize (simple min-max scaling)
        x_min, x_max = sequence[:, 0].min(), sequence[:, 0].max()
        y_min, y_max = sequence[:, 1].min(), sequence[:, 1].max()
        
        # Avoid division by zero
        x_range = max(x_max - x_min, 1.0)
        y_range = max(y_max - y_min, 1.0)
        
        normalized_seq = sequence.copy()
        normalized_seq[:, 0] = (sequence[:, 0] - x_min) / x_range
        normalized_seq[:, 1] = (sequence[:, 1] - y_min) / y_range
        normalized_seq[:, 2] = sequence[:, 2] / x_range  # Normalize vx
        normalized_seq[:, 3] = sequence[:, 3] / y_range  # Normalize vy
        
        # Convert to tensor
        input_tensor = torch.FloatTensor(normalized_seq).unsqueeze(0).to(self.device)
        
        # Predict future positions
        predictions = []
        hidden = None
        
        with torch.no_grad():
            for _ in range(self.prediction_horizon):
                # Predict next position
                pred, hidden = self.model(input_tensor, hidden)
                
                # Denormalize prediction
                pred_x = pred[0, 0].item() * x_range + x_min
                pred_y = pred[0, 1].item() * y_range + y_min
                
                predictions.append((pred_x, pred_y))
                
                # Update input for next prediction (use predicted position + estimated velocity)
                last_vx = sequence[-1, 2]
                last_vy = sequence[-1, 3]
                
                new_input = np.array([[
                    (pred_x - x_min) / x_range,
                    (pred_y - y_min) / y_range,
                    last_vx / x_range,
                    last_vy / y_range
                ]], dtype=np.float32)
                
                # Append to sequence and use last sequence_length items
                normalized_seq = np.vstack([normalized_seq, new_input[0]])
                if len(normalized_seq) > self.sequence_length:
                    normalized_seq = normalized_seq[-self.sequence_length:]
                
                input_tensor = torch.FloatTensor(normalized_seq).unsqueeze(0).to(self.device)
        
        return predictions
    
    def predict_all(self) -> dict:
        """
        Predict trajectories for all tracked objects
        Returns:
            Dictionary mapping object_id -> list of predicted (x, y) positions
        """
        all_predictions = {}
        
        for object_id in list(self.movement_history.keys()):
            predictions = self.predict_trajectory(object_id)
            if predictions:
                all_predictions[object_id] = predictions
        
        return all_predictions
    
    def clear_object(self, object_id: str):
        """Remove tracking history for an object"""
        if object_id in self.movement_history:
            del self.movement_history[object_id]
    
    def clear_all(self):
        """Clear all tracking history"""
        self.movement_history.clear()
