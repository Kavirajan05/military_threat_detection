import asyncio
import json
import random
import time
from datetime import datetime

class ScenarioSimulator:
    def __init__(self, manager):
        self.manager = manager
        self.active = False
        self.phase = "PATROL"
        self.units = {
            "Unit_Alpha": {"lat": 34.0522, "lon": -118.2437, "type": "person", "status": "patrol"},
            "Unit_Bravo": {"lat": 34.0530, "lon": -118.2420, "type": "vehicle", "status": "patrol"},
            "Unit_Charlie": {"lat": 34.0510, "lon": -118.2450, "type": "person", "status": "patrol"}
        }
        self.zones = {
            "Zone_B": {"lat": 34.0522, "lon": -118.2437, "radius": 0.0005}
        }
        self.history = []

    async def start(self):
        self.active = True
        print("Simulation Started")
        asyncio.create_task(self.run_loop())

    async def stop(self):
        self.active = False
        print("Simulation Stopped")

    async def run_loop(self):
        step = 0
        while self.active:
            step += 1
            await asyncio.sleep(1)  # 1 second per step
            
            # Update Unit Positions based on Phase
            self.update_positions(step)
            
            # Generate Graph Updates
            graph_update = self.generate_graph_update()
            
            # Check Threats
            alerts = self.check_threats(step)
            
            # Broadcast State
            state = {
                "type": "STATE_UPDATE",
                "timestamp": datetime.now().isoformat(),
                "units": self.units,
                "graph": graph_update,
                "alerts": alerts,
                "timeline": self.generate_timeline(step),
                "heatmap": self.generate_heatmap()
            }
            
            await self.manager.broadcast(json.dumps(state))

            # Voice Alert Trigger (Simulated)
            if step == 20: # Trigger loop alert
                await self.manager.broadcast(json.dumps({
                    "type": "VOICE_ALERT",
                    "message": "Commander, unusual activity detected in Zone B. Unit Alpha is looping."
                }))

    def update_positions(self, step):
        # Phase 1: Normal Patrol (Steps 0-15)
        # Phase 2: Looping (Steps 15-30)
        # Phase 3: Convergence (Steps 30+)
        
        if step < 15:
            self.phase = "PATROL"
            # Random small movements
            for unit in self.units.values():
                unit["lat"] += random.uniform(-0.0001, 0.0001)
                unit["lon"] += random.uniform(-0.0001, 0.0001)
        
        elif step < 30:
            self.phase = "LOOP"
            # Unit Alpha loops around Zone B
            import math
            angle = (step - 15) * 0.5
            self.units["Unit_Alpha"]["lat"] = self.zones["Zone_B"]["lat"] + 0.0003 * math.sin(angle)
            self.units["Unit_Alpha"]["lon"] = self.zones["Zone_B"]["lon"] + 0.0003 * math.cos(angle)
            
        else:
            self.phase = "CONVERGE"
            # Bravo and Charlie move towards Alpha
            target = self.units["Unit_Alpha"]
            for name in ["Unit_Bravo", "Unit_Charlie"]:
                u = self.units[name]
                u["lat"] += (target["lat"] - u["lat"]) * 0.1
                u["lon"] += (target["lon"] - u["lon"]) * 0.1

    def generate_graph_update(self):
        # Create edges based on proximity
        edges = []
        # Mock edges for demo
        edges.append({"source": "Unit_Alpha", "target": "Zone_B", "label": "OBSERVED_AT"})
        if self.phase == "CONVERGE":
            edges.append({"source": "Unit_Bravo", "target": "Unit_Alpha", "label": "CO_OCCURRED"})
            edges.append({"source": "Unit_Charlie", "target": "Unit_Alpha", "label": "CO_OCCURRED"})
        return edges

    def check_threats(self, step):
        alerts = []
        if self.phase == "LOOP":
            alerts.append({
                "id": f"alert-{step}",
                "level": "HIGH",
                "type": "Looping Movement",
                "message": "Unit Alpha detected in repetitive loop pattern near Zone B.",
                "confidence": 0.85,
                "pattern": "Looping",
                "entities": ["Unit_Alpha"],
                "zone": "Zone_B",
                "deviation": 42,
                "time": "Just now",
                "recommendations": ["Monitor Unit Alpha", "Check historical logs"]
            })
        if self.phase == "CONVERGE":
            alerts.append({
                "id": f"alert-{step}",
                "level": "CRITICAL",
                "type": "Convergence",
                "message": "Multiple units converging on Unit Alpha. Potential coordinated action.",
                "confidence": 0.95,
                "pattern": "Convergence",
                "entities": ["Unit_Alpha", "Unit_Bravo", "Unit_Charlie"],
                "zone": "Zone_B",
                "deviation": 68,
                "time": "Just now",
                "recommendations": ["Deploy Drone", "Alert ground units"]
            })
        return alerts

    def generate_timeline(self, step):
        # Return recent events for the timeline panel
        events = []
        if step > 5:
            events.append({"time": "10:32", "unit": "Unit_Alpha", "zone": "Zone_B", "event": "ENTERED"})
        if step > 10:
            events.append({"time": "10:35", "unit": "Unit_Alpha", "zone": "Zone_B", "event": "EXITED"})
        if step > 15:
            events.append({"time": "10:38", "unit": "Unit_Alpha", "zone": "Zone_B", "event": "RE-ENTERED"})
        return events

    def generate_heatmap(self):
        # Dynamic heatmap based on unit positions
        # Simplified 5x5 grid
        grid = [[random.randint(1, 3) for _ in range(5)] for _ in range(5)]
        if self.phase == "LOOP" or self.phase == "CONVERGE":
            grid[2][2] = 9 # Center is high risk
            grid[2][3] = 7
            grid[3][2] = 7
        return grid
