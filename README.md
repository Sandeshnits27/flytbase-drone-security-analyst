# FlytBase Drone Security Analyst

A working prototype for analyzing simulated drone telemetry and frame descriptions. It provides frame-by-frame SQLite indexing, event logs, rule-based alerts, a video summary, follow-up question answers, and a responsive dashboard.

## Run locally

```powershell
py -m pip install -r requirements.txt
py app.py
```

Open `http://localhost:5000`.

## Test

```powershell
py -m unittest discover -s tests -v
```

## API

- `GET /api/dashboard`
- `GET /api/query?q=truck&start=12:00&end=12:05`
- `POST /api/analyze`
- `POST /api/ask` with `{"question":"What objects were in the video?"}`
- `POST /api/alerts/<id>/acknowledge`
