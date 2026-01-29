from ultralytics import YOLO
import cv2
import numpy as np
import os

# Disable tensorboard to avoid numpy compatibility issues
os.environ['YOLO_TENSORBOARD'] = '0'

class YOLODetector:
    def __init__(self, model_path='yolov8n.pt'):
        # Initialize YOLO with tensorboard explicitly disabled
        self.model = YOLO(model_path)
        self.model.add_callback('on_train_start', lambda _: None)  # Disable callbacks
        self.classes = self.model.names

    def detect(self, frame):
        # Run inference without verbose output and tensorboard
        results = self.model(frame, verbose=False)
        annotated_frame = results[0].plot()
        
        detections = []
        for r in results:
            boxes = r.boxes
            for box in boxes:
                x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
                conf = box.conf[0].cpu().numpy()
                cls = int(box.cls[0].cpu().numpy())
                
                detections.append({
                    'class': self.classes[cls],
                    'confidence': float(conf),
                    'bbox': [float(x1), float(y1), float(x2), float(y2)]
                })
        
        return detections, annotated_frame
