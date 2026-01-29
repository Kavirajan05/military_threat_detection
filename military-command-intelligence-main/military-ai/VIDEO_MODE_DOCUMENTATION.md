# Video Analysis Mode - Complete Implementation

## ✅ What Was Built

### Backend Components:

1. **Object Tracker (`video/tracker.py`)**
   - Tracks objects across video frames with unique IDs
   - Assigns unit names like "Unit_Person_1", "Unit_Vehicle_2"
   - Maintains position history (last 100 positions per object)
   - Handles object disappearance and re-appearance

2. **Coordinate Converter**
   - Converts pixel coordinates (x, y) to fake GPS (lat, lon)
   - Maps video frame to ~500m x 500m area around Los Angeles
   - Base coordinates: 34.0522°N, -118.2437°W

3. **Pattern Detector**
   - **Looping Detection**: Detects if object revisits same area (within 20 pixels)
   - **Convergence Detection**: Detects if multiple objects move toward each other
   - Generates alerts with confidence scores

4. **Video Analyzer**
   - Main class that processes video frame by frame
   - Generates same data structure as simulator:
     - Units with GPS positions
     - Alerts (HIGH/CRITICAL)
     - Graph relationships
     - Timeline events
     - Heatmap
     - Random zones (3 zones per video)

5. **Video Mode Manager (`video/video_mode.py`)**
   - Manages video analysis loop
   - Broadcasts data via WebSocket (same as simulator)
   - Processes at ~2 FPS for analysis

6. **Updated `main.py`**
   - Video upload endpoint: `/upload_video`
   - Mode switching: `/switch_mode/{mode}`
   - Current mode getter: `/current_mode`
   - Dual mode support (simulator + video)

### Frontend Components:

1. **VideoUploader Component**
   - File picker for video upload
   - Upload progress indicator
   - Mode toggle (Simulator ↔ Video)
   - Status messages
   - Located in top-right corner

---

## 🚀 How to Use

### 1. Start Backend
```bash
cd backend
python main.py
```

### 2. Start Frontend
```bash
cd frontend
npm run dev
```

### 3. Upload Video
1. Click on the **Video Upload** panel (top-right)
2. Click "Choose video file"
3. Select your video (MP4, AVI, MOV, etc.)
4. Click "Start Analysis"
5. System will:
   - Upload video
   - Stop simulator
   - Start analyzing video
   - Display detected units on map
   - Generate alerts when patterns detected

### 4. Switch Modes
- Click **SIMULATOR** button to return to simulation mode
- Click **VIDEO** button to resume video analysis

---

## 📊 Data Extraction from Video

### Units Generated:
```javascript
{
  "Unit_Person_0": {
    "lat": 34.0523,
    "lon": -118.2438,
    "type": "person",
    "status": "active",
    "object_id": 0,
    "zone": "Zone_Alpha"  // if in zone
  },
  "Unit_Vehicle_1": {
    "lat": 34.0520,
    "lon": -118.2440,
    "type": "car",
    "status": "active",
    "object_id": 1,
    "zone": null
  }
}
```

### Zones Generated (Random):
- Zone_Alpha, Zone_Bravo, Zone_Charlie
- Each has fake GPS coordinates mapped from video pixels

### Alerts Generated:

**Looping Alert** (when object revisits same area):
```javascript
{
  "level": "HIGH",
  "type": "Looping Movement",
  "confidence": 0.85,
  "pattern": "Looping",
  "entities": ["Unit_Person_0"],
  "recommendations": ["Monitor unit closely", "Check historical path"]
}
```

**Convergence Alert** (when objects move toward each other):
```javascript
{
  "level": "CRITICAL",
  "type": "Convergence",
  "confidence": 0.92,
  "pattern": "Convergence",
  "entities": ["Unit_Person_0", "Unit_Person_1"],
  "recommendations": ["Deploy surveillance", "Alert nearby units"]
}
```

### Timeline Events:
```javascript
[
  {"time": "00:05", "unit": "Unit_Person_0", "zone": "Zone_Alpha", "event": "ENTERED"},
  {"time": "00:12", "unit": "Unit_Vehicle_1", "zone": "Zone_Bravo", "event": "ENTERED"}
]
```

### Graph Relationships:
```javascript
[
  {"source": "Unit_Person_0", "target": "Zone_Alpha", "label": "OBSERVED_AT"},
  {"source": "Unit_Person_0", "target": "Unit_Person_1", "label": "CO_OCCURRED"}
]
```

### Heatmap:
- 5x5 grid showing density of detected objects
- Higher values where more objects detected

---

## 🎯 Pattern Detection Logic

### Looping Detection:
1. Tracks last 100 positions per object
2. Compares recent 10 positions to older positions
3. If 50%+ of recent positions are within 20 pixels of old positions → **LOOPING**
4. Confidence = 0.6 + (loop_ratio × 0.4)

### Convergence Detection:
1. Calculates velocity (direction) for each moving object
2. For each pair of objects:
   - Calculate distance between them
   - Check if both are moving toward each other (dot product)
   - If distance < 200 pixels AND both velocities point toward each other → **CONVERGING**
3. Generates CRITICAL alert

---

## 📝 File Structure

```
backend/
├── main.py (updated with upload endpoint)
├── uploads/ (created automatically for videos)
├── video/
│   ├── processor.py (existing - for webcam)
│   ├── tracker.py (NEW - object tracking)
│   └── video_mode.py (NEW - video mode manager)

frontend/
└── src/
    └── components/
        └── VideoUploader.jsx (NEW - upload UI)
```

---

## 🔄 Data Flow

```
Video Upload → Backend Storage
     ↓
VideoAnalyzer starts
     ↓
Frame-by-frame processing:
  1. YOLOv8 Object Detection
  2. Object Tracking (assign IDs)
  3. Pixel → GPS Conversion
  4. Pattern Detection (loop/converge)
  5. Zone Entry Detection
  6. Data Generation (units/alerts/graph/timeline/heatmap)
     ↓
WebSocket Broadcast → Frontend
     ↓
Display on Dashboard (same as simulator)
```

---

## ⚙️ Configuration

### Adjust Detection Sensitivity:

In `video/tracker.py`:
```python
# Object tracking
self.max_distance = 50  # Max pixels to match objects (increase = more lenient)
self.max_disappeared = 30  # Frames before removing object

# Pattern detection
self.loop_threshold = 20  # Pixels to consider revisit (increase = detect larger loops)
self.min_loop_points = 3  # Minimum positions needed
```

### Adjust Processing Speed:

In `video/video_mode.py`:
```python
await asyncio.sleep(0.5)  # 0.5s = ~2 FPS (decrease for faster, increase for slower)
```

### Adjust Fake GPS Area:

In `video/tracker.py`:
```python
self.lat_scale = 0.0045 / frame_height  # Change 0.0045 for larger/smaller area
```

---

## 🎥 Recommended Video Format

- **Format**: MP4, AVI, MOV
- **Duration**: 30 seconds - 5 minutes (for demo)
- **Content**: Videos with moving people/vehicles work best
- **Resolution**: Any (automatically handled)

---

## 🐛 Troubleshooting

**Video not uploading:**
- Check file size (large videos may timeout)
- Ensure backend is running on port 8000

**No units detected:**
- Video may not have people/vehicles
- Try different video
- Check backend console for detection logs

**Alerts not generating:**
- Objects need to move in patterns
- Looping requires revisiting same area
- Convergence requires 2+ objects moving toward each other

**Frontend not updating:**
- Check WebSocket connection (browser console)
- Ensure backend is broadcasting (check terminal)

---

## ✨ Features

✅ Upload video files via drag & drop
✅ Real-time object detection (YOLOv8)
✅ Multi-object tracking with unique IDs
✅ Automatic unit naming (Unit_Person_0, Unit_Vehicle_1, etc.)
✅ Pixel → GPS coordinate conversion
✅ Random zone generation
✅ Looping pattern detection
✅ Convergence pattern detection
✅ Timeline event generation
✅ Graph relationship extraction
✅ Heatmap generation
✅ Dual mode support (Simulator ↔ Video)
✅ Same data structure as simulator
✅ WebSocket real-time updates

---

**You're all set! Upload a video and watch the AI extract military intelligence data in real-time!** 🚀
