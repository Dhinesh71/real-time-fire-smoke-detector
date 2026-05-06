# AI Fire Defense System

This project runs three local services:

- Backend API: receives detection alerts and stores recent alert history.
- Frontend dashboard: shows the detection timeline and alarm state.
- Edge-AI detector: reads your webcam, runs YOLO, streams video, and posts alerts.

## Prerequisites

- Windows
- Node.js LTS with npm
- Python 3.12 recommended
- A working webcam
- The YOLO model at `edge-ai\optimized150.pt`

This copy already includes `edge-ai\optimized150.pt`. If you move or replace the model, keep that filename unless you also update the Python script.

## Setup

Run this once from the project root:

```bat
setup.bat
```

The setup script creates `.venv`, installs Python dependencies from `edge-ai\requirements.txt`, and runs `npm install` in both `backend` and `frontend`.

## Run

After setup, start the full local system:

```bat
start.bat
```

That opens three service windows and then opens the dashboard.

Useful local URLs:

- Dashboard: `http://localhost:5173`
- Backend health: `http://localhost:5000/health`
- Backend alerts: `http://localhost:5000/alerts`
- Edge camera stream: `http://localhost:8000/video_feed`

Keep the `BACKEND`, `FRONTEND`, and `EDGE-AI` windows open while using the app. Close those windows to stop the system.

## Manual Run

If you prefer to start each part yourself, open three terminals:

```bat
cd backend
npm start
```

```bat
cd frontend
npm run dev
```

```bat
cd edge-ai
..\.venv\Scripts\python.exe YOLOv8LiveCam.py
```

## Configuration

Local defaults live in ignored `.env` files. Matching templates are included:

- `backend\.env.example`
- `frontend\.env.example`
- `edge-ai\.env.example`

Common camera fix: if Edge-AI says it cannot open camera index `0`, edit `edge-ai\.env` and try:

```env
CAMERA_INDEX=1
```

If the webcam stream feels laggy, keep the stream responsive by lowering AI work in `edge-ai\.env`:

```env
AI_FPS=4
INFERENCE_SIZE=256
STREAM_FPS=20
JPEG_QUALITY=70
CAMERA_WIDTH=640
CAMERA_HEIGHT=480
```

Higher `AI_FPS` or `INFERENCE_SIZE` improves detection detail but uses more CPU and can make live video feel delayed.

If Python package installation fails on Python 3.13 or 3.14, install Python 3.12 and rerun `setup.bat`.
