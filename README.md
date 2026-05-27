# AgroSense AI

AI-powered precision agriculture and crop intelligence system.

## Features
- Live sensor monitoring
- AI irrigation prediction
- Automatic pump control
- Historical analytics dashboard
- Render deployment with SQLite persistence

## Local setup
1. Create and activate a virtual environment.
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Run the app:
   ```bash
   python agrosense_app.py
   ```

## ESP32 endpoint
Send sensor data to:
`/api/sensor-data`

## Render deployment
- Build command: `pip install -r requirements.txt`
- Start command: `gunicorn agrosense_app:app`
- Mount persistent disk at `/var/data`
- Set environment variable:
  `AGROSENSE_DB_DIR=/var/data`

## API endpoints
- `GET /`
- `POST /api/sensor-data`
- `GET /api/latest`
- `GET /api/history`