import asyncio
import json
from datetime import datetime
from video.tracker import VideoAnalyzer

class VideoModeManager:
    """Manages video analysis mode similar to simulator"""
    
    def __init__(self, manager, video_path):
        self.manager = manager
        self.video_path = video_path
        self.analyzer = VideoAnalyzer(video_path)
        self.active = False
        self.step = 0
        self.current_frame = None  # Store current annotated frame for streaming
        
    async def start(self):
        self.active = True
        print(f"\n>>> Video Analysis Started: {self.video_path}")
        print(f">>> Video Properties: {self.analyzer.frame_width}x{self.analyzer.frame_height} @ {self.analyzer.fps} FPS")
        print(f">>> Generated Zones: {list(self.analyzer.zones.keys())}")
        asyncio.create_task(self.run_loop())
    
    async def stop(self):
        self.active = False
        self.analyzer.release()
        print("Video Analysis Stopped")
    
    async def run_loop(self):
        """Process video frame by frame and broadcast data"""
        print(f">>> Starting video processing loop...")
        print(f">>> WebSocket clients connected: {len(self.manager.active_connections)}")
        
        while self.active:
            self.step += 1
            
            # Process next frame
            data, annotated_frame = self.analyzer.process_frame()
            
            if data is None:  # End of video
                print(f">>> Video processing complete (total frames: {self.step})")
                await self.manager.broadcast(json.dumps({
                    "type": "VIDEO_END",
                    "message": "Video analysis complete"
                }))
                self.active = False
                break
            
            # Store current frame for streaming
            self.current_frame = annotated_frame
            
            # Log progress every 30 frames
            if self.step % 30 == 0:
                print(f">>> Frame {self.step}: {len(data['units'])} units, {len(data['alerts'])} alerts")
                if data['alerts']:
                    print(f">>> ALERTS GENERATED: {[a['type'] for a in data['alerts']]}")
            
            # Broadcast state update (same format as simulator)
            state = {
                "type": "STATE_UPDATE",
                "timestamp": datetime.now().isoformat(),
                "units": data['units'],
                "graph": data['graph'],
                "alerts": data['alerts'],
                "timeline": data['timeline'],
                "heatmap": data['heatmap'],
                "zones": data['zones'],
                "mode": "video"
            }
            
            # Debug: Log first broadcast and any alerts
            if self.step == 1:
                print(f">>> BROADCASTING STATE: {len(data['units'])} units, {len(data['graph'])} edges")
                print(f">>> Sample unit: {list(data['units'].keys())[:1] if data['units'] else 'None'}")
                print(f">>> Connected clients: {len(self.manager.active_connections)}")
            
            # Log every frame to verify broadcasting
            if self.step % 10 == 0:
                print(f">>> Broadcasting to {len(self.manager.active_connections)} clients: {len(data['units'])} units, {len(data['graph'])} edges")
            
            if data['alerts']:
                print(f">>> BROADCASTING {len(data['alerts'])} ALERTS to {len(self.manager.active_connections)} clients")
                print(f">>> Alert details: {json.dumps(data['alerts'][0], indent=2)}")
            
            try:
                json_state = json.dumps(state)
                print(f"[DEBUG] Broadcasting state: units={len(data['units'])}, graph={len(data['graph'])}, alerts={len(data['alerts'])}")
                await self.manager.broadcast(json_state)
                
                # Verify broadcast success
                if self.step % 30 == 0:
                    print(f"[DEBUG] State broadcasted successfully to {len(self.manager.active_connections)} clients")
            except Exception as e:
                print(f">>> ERROR broadcasting state: {e}")
                import traceback
                traceback.print_exc()
            
            # Voice alerts for high priority
            if data['alerts']:
                for alert in data['alerts']:
                    if alert['level'] in ['HIGH', 'CRITICAL']:
                        await self.manager.broadcast(json.dumps({
                            "type": "VOICE_ALERT",
                            "message": f"Commander, {alert['message']}"
                        }))
                        break  # Only one voice alert per frame
            
            # Control frame rate (process at ~2 FPS for analysis)
            await asyncio.sleep(0.5)
    
    def get_current_frame(self):
        """Get current annotated frame for streaming"""
        return self.current_frame
