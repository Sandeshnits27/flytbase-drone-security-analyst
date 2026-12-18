# Feature Spec: Drone Security Analyst

## Value
Property owners need continuous, searchable awareness of their property without manually reviewing hours of drone video. The agent correlates frame descriptions with drone telemetry, preserves evidence, and escalates unusual activity promptly.

## Key requirements
1. **Frame analysis and logging:** Ingest telemetry and text frame descriptions, identify objects and vehicles, and record timestamps and locations.
2. **Rule-based security alerts:** Generate loitering, night-activity, and low-altitude/person proximity alerts from transparent rules.
3. **Searchable event index:** Store every frame in SQLite and query it by text, object, location, or timestamp range.

## Success criteria
- A blue Ford F150 is logged at garage at 12:00.
- A person remaining at the main gate across consecutive frames raises a loitering alert.
- A query for "truck" or "ford" returns matching indexed frames.
- Dynamic input can trigger low-altitude and loitering emergency alerts.
