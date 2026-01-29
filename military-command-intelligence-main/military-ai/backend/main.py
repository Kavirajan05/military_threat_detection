from fastapi import FastAPI, WebSocket, WebSocketDisconnect, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, JSONResponse
import uvicorn
import asyncio
import json
import os
import shutil
from pathlib import Path
from dotenv import load_dotenv

from video.processor import VideoProcessor
from video.video_mode import VideoModeManager
from graph.neo4j import GraphManager
from threat.scoring import ThreatEngine
from threat.analyst import AnalystEngine
from database.postgres import DatabaseManager
from websocket.manager import manager
from simulator import ScenarioSimulator

load_dotenv()

app = FastAPI(title="Military Threat Pattern Detection API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize modules
pg_manager = None # Initialize with real credentials in production
threat_engine = ThreatEngine()
analyst_engine = AnalystEngine(pg_manager)
video_processor = VideoProcessor()
simulator = ScenarioSimulator(manager)
video_mode = None  # Will be initialized when video is uploaded
current_mode = "simulator"  # "simulator" or "video"

# Create uploads directory
UPLOADS_DIR = Path("uploads")
UPLOADS_DIR.mkdir(exist_ok=True)

@app.on_event("startup")
async def startup_event():
    print("System modules initialized")
    # Start simulation automatically for demo purposes
    await simulator.start()

@app.on_event("shutdown")
async def shutdown_event():
    global video_mode
    await simulator.stop()
    if video_mode:
        await video_mode.stop()

@app.get("/")
async def root():
    return {"message": "Military Threat Pattern Detection API is running"}

@app.get("/video_feed")
async def video_feed():
    """Stream video feed - either webcam or processed video"""
    global video_mode, current_mode
    
    if current_mode == "video" and video_mode and video_mode.current_frame is not None:
        # Stream processed video frames
        async def generate_video_frames():
            import cv2
            while video_mode and video_mode.active:
                frame = video_mode.current_frame
                if frame is not None:
                    ret, buffer = cv2.imencode('.jpg', frame)
                    if ret:
                        frame_bytes = buffer.tobytes()
                        yield (b'--frame\r\n'
                               b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
                await asyncio.sleep(0.5)  # Match processing rate
        
        return StreamingResponse(generate_video_frames(), media_type="multipart/x-mixed-replace; boundary=frame")
    else:
        # Stream webcam
        return StreamingResponse(video_processor.generate_frames(), media_type="multipart/x-mixed-replace; boundary=frame")

@app.post("/upload_video")
async def upload_video(file: UploadFile = File(...)):
    """Upload video file and switch to video analysis mode"""
    global video_mode, current_mode
    
    try:
        print(f"\n=== VIDEO UPLOAD STARTED ===")
        print(f"File: {file.filename}")
        print(f"Content Type: {file.content_type}")
        
        # Save uploaded file
        file_path = UPLOADS_DIR / file.filename
        print(f"Saving to: {file_path}")
        
        with file_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        file_size = file_path.stat().st_size
        print(f"File saved successfully: {file_size} bytes")
        
        # Stop simulator
        print("Stopping simulator...")
        await simulator.stop()
        
        # Stop existing video mode if any
        if video_mode:
            print("Stopping existing video mode...")
            await video_mode.stop()
        
        # Start video analysis mode
        print(f"Starting video analysis: {file_path}")
        video_mode = VideoModeManager(manager, str(file_path))
        await video_mode.start()
        current_mode = "video"
        
        print(f"=== VIDEO ANALYSIS STARTED SUCCESSFULLY ===\n")
        
        return JSONResponse({
            "status": "success",
            "message": f"Video uploaded and analysis started: {file.filename}",
            "mode": "video",
            "file_size": file_size
        })
    
    except Exception as e:
        print(f"!!! ERROR IN VIDEO UPLOAD !!!")
        print(f"Error type: {type(e).__name__}")
        print(f"Error message: {str(e)}")
        import traceback
        traceback.print_exc()
        
        return JSONResponse(
            status_code=500,
            content={"status": "error", "message": str(e)}
        )

@app.post("/switch_mode/{mode}")
async def switch_mode(mode: str):
    """Switch between simulator and video mode"""
    global video_mode, current_mode
    
    if mode == "simulator":
        # Stop video mode
        if video_mode:
            await video_mode.stop()
        # Start simulator
        await simulator.start()
        current_mode = "simulator"
        return {"status": "success", "mode": "simulator"}
    
    elif mode == "video":
        if not video_mode:
            return JSONResponse(
                status_code=400,
                content={"status": "error", "message": "No video uploaded yet"}
            )
        # Stop simulator
        await simulator.stop()
        # Start video mode
        await video_mode.start()
        current_mode = "video"
        return {"status": "success", "mode": "video"}
    
    else:
        return JSONResponse(
            status_code=400,
            content={"status": "error", "message": "Invalid mode"}
        )

@app.get("/current_mode")
async def get_current_mode():
    """Get current mode"""
    return {"mode": current_mode}

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            print(f"Command received: {data}")
            
            # Handle Analyst Actions
            command = json.loads(data)
            cmd_type = command.get('type')
            
            if cmd_type == "ANALYST_REQUEST_EVIDENCE":
                alert_id = command.get('alert_id')
                evidence = analyst_engine.correlate_evidence({"id": alert_id})
                await websocket.send_text(json.dumps({
                    "type": "ANALYST_EVIDENCE",
                    "alert_id": alert_id,
                    "evidence": evidence
                }))
            
            elif cmd_type == "ANALYST_ADD_NOTE":
                alert_id = command.get('alert_id')
                note = command.get('note')
                analyst_engine.add_note(alert_id, note)
                await websocket.send_text(json.dumps({
                    "type": "ANALYST_NOTE_ACK",
                    "alert_id": alert_id
                }))

            # Handle Voice Commands (Existing)
            elif "investigate" in data.lower():
                await manager.broadcast(json.dumps({
                    "type": "COMMAND_ACK",
                    "message": "Investigating Zone. Deploying drone surveillance."
                }))
            elif "dismiss" in data.lower():
                await manager.broadcast(json.dumps({
                    "type": "COMMAND_ACK",
                    "message": "Alert dismissed."
                }))
            elif "check zone" in data.lower():
                 await manager.broadcast(json.dumps({
                    "type": "SOLDIER_ACK",
                    "message": "Unit Bravo: Copy that Commander. Moving to check Zone 1."
                }))
            
    except WebSocketDisconnect:
        manager.disconnect(websocket)

# Mock endpoint to trigger an alert for demo
@app.post("/trigger_alert")
async def trigger_alert():
    alert = {
        "type": "ALERT",
        "level": "HIGH",
        "message": "Simulated threat detected: Coordinated movement in Sector 7",
        "timestamp": "Just now"
    }
    await manager.broadcast(json.dumps(alert))
    return {"status": "Alert broadcasted"}

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
