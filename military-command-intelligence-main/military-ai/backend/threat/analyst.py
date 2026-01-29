import json
from datetime import datetime

class AnalystEngine:
    def __init__(self, db_manager):
        self.db = db_manager

    def generate_recommendations(self, alert):
        alert_id = alert.get('id')
        level = alert.get('level')
        details = alert.get('details', {})
        
        recommendations = []
        
        if level == "HIGH":
            recommendations.append("Deploy Drone for close-up surveillance")
            recommendations.append("Alert nearby ground units")
        elif level == "MEDIUM":
            recommendations.append("Monitor Unit behavior for next 10 minutes")
            recommendations.append("Check historical logs for similar patterns")
            
        if details.get('repetition', 0) > 0.5:
            recommendations.append("Investigate possible reconnaissance loop")
            
        # Save to DB
        for rec in recommendations:
            # self.db.insert_recommendation(alert_id, rec) # Assuming method exists
            pass
            
        return recommendations

    def correlate_evidence(self, alert):
        # In a real system, this would fetch snapshots, graph snippets, etc.
        return {
            "video_snapshot": f"snapshot_{alert.get('id')}.jpg",
            "graph_snippet": {
                "nodes": ["Unit_A", "Zone_B"],
                "edges": ["ENTERED"]
            },
            "map_focus": {
                "lat": alert.get('lat'),
                "lon": alert.get('lon'),
                "zoom": 15
            }
        }

    def add_note(self, alert_id, note):
        # self.db.insert_note(alert_id, note)
        return {"status": "success", "alert_id": alert_id}
