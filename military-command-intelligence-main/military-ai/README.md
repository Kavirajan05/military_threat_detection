# Military Threat Pattern Detection Platform

## Overview
This is an enterprise-grade, real-time Military Command Intelligence Platform. It integrates live video intelligence, temporal graph analytics, explainable threat detection, geospatial awareness, and voice-based commander commands.

## Features
- **Real-Time Video Intelligence**: Object detection using YOLOv8.
- **Temporal Graph Analytics**: Evolving relationship graphs using Neo4j.
- **Threat Detection Engine**: Detects anomalies like looping movement and coordination.
- **Geospatial Map**: Live tracking of units and high-risk zones.
- **Voice Control**: Commander commands via voice.
- **Real-Time Streaming**: WebSocket updates for alerts and graph data.

## Prerequisites
- Python 3.8+
- Node.js 16+
- PostgreSQL (running locally or Docker)
- Neo4j (running locally or Docker)
- Webcam (for live video feed)

## Setup

### Backend
1. Navigate to `backend/`:
   ```bash
   cd backend
   ```
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Create a `.env` file with your database credentials (optional, defaults provided in code).
4. Run the server:
   ```bash
   uvicorn main:app --reload
   ```

### Frontend
1. Navigate to `frontend/`:
   ```bash
   cd frontend
   ```
2. Install dependencies:
   ```bash
   npm install
   ```
3. Run the development server:
   ```bash
   npm run dev
   ```

## Usage
1. Open the frontend URL (usually `http://localhost:5173`).
2. The dashboard will show live stats, map, and graph.
3. Use voice commands like "Show high risk zones" or "Focus on unit alpha".
4. The video panel will show the live feed with detections.

## Architecture
- **Backend**: FastAPI, OpenCV, YOLOv8, Neo4j, PostgreSQL
- **Frontend**: React, Vite, Tailwind CSS, Cytoscape.js, Leaflet
