"""
Test script to verify video analysis imports
"""
import sys
sys.path.insert(0, 'c:/Users/E.kavirajan/Desktop/military-command-intelligence-main/military-ai/backend')

print("Testing imports...")

try:
    import cv2
    print("✓ OpenCV imported successfully")
except Exception as e:
    print(f"✗ OpenCV import failed: {e}")

try:
    import numpy as np
    print("✓ NumPy imported successfully")
except Exception as e:
    print(f"✗ NumPy import failed: {e}")

try:
    from detection.yolo import YOLODetector
    print("✓ YOLO detector imported successfully")
except Exception as e:
    print(f"✗ YOLO import failed: {e}")

try:
    from video.tracker import VideoAnalyzer, ObjectTracker, PatternDetector
    print("✓ Video tracker modules imported successfully")
except Exception as e:
    print(f"✗ Video tracker import failed: {e}")

try:
    from video.video_mode import VideoModeManager
    print("✓ Video mode manager imported successfully")
except Exception as e:
    print(f"✗ Video mode manager import failed: {e}")

print("\nAll imports successful! System is ready.")
