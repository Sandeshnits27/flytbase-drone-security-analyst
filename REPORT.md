# Drone Security Analyst: Engineering Report

## Approach
I first separated the problem into ingestion, analysis, rule evaluation, indexing, and presentation. Because no real footage or API credentials were supplied, I used text-described frames as the assignment permits, while preserving the shape of real telemetry and frame records.

## Tool choices
- **Python/Flask:** small, explicit, fast for a prototype and easy to host.
- **SQLite:** provides persistent frame-by-frame indexing with simple time/object queries.
- **Vanilla HTML/CSS/JavaScript:** avoids framework complexity and keeps deployment self-contained.
- **Deterministic analyzer:** transparent and testable for the prototype. In production, a vision model would fill the same object/activity fields.

## What AI tools contributed
- I used AI-assisted engineering to identify the prototype structure and draft the initial rule and UI patterns.
- I reviewed every generated behavior rather than accepting it automatically: deduplication, alert thresholds, timestamp handling, schema constraints, and the dashboard contracts are explicitly implemented and tested.

## Rules and assumptions
- "Loitering" means a person is observed repeatedly at the same location, at least two frames, with loitering activity.
- Night activity is 22:00–06:00 inclusive.
- Low-altitude/person proximity is below 15 m.
- Frame descriptions are stand-ins for detection model outputs.

## Results
The prototype logs the blue Ford F150 at garage at 12:00, raises a person-loitering alert for the midnight sequence, exposes frame filtering, provides a whole-video summary, and answers basic follow-up questions.

## Testing
The test suite verifies truck logging, midnight loitering, object/time queries, context summary/follow-up responses, and dynamic emergency input. Run:

```powershell
py -m unittest discover -s tests -v
```

## Scaling and production hardening
A production system would use a queue (for example Kafka), stateless workers, object storage for video, and a database optimized for metadata and vector search. Vision detections would include confidence scores and provenance. Alerts would use debounce/deduplicate windows and acknowledgment state. Playback navigation and geographic zone geometry could be added. Privacy controls, audit trails, retention policies, and secure signed telemetry should be mandatory.
