import cv2
import asyncio
from detection.yolo import YOLODetector

class VideoProcessor:
    def __init__(self, source=0):
        self.source = source
        self.detector = YOLODetector()
        self.cap = None

    def start_stream(self):
        self.cap = cv2.VideoCapture(self.source)
        if not self.cap.isOpened():
            print(f"Error: Could not open video source {self.source}")
            return

    def stop_stream(self):
        if self.cap:
            self.cap.release()

    async def generate_frames(self):
        if not self.cap:
            self.start_stream()

        while True:
            success, frame = self.cap.read()
            if not success:
                break

            # Perform detection
            detections, annotated_frame = self.detector.detect(frame)

            # Encode frame to JPEG
            ret, buffer = cv2.imencode('.jpg', annotated_frame)
            frame_bytes = buffer.tobytes()

            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
            
            # Simulate processing delay
            await asyncio.sleep(0.03)
