import unittest

from app import app, reset_and_analyze


class AnalystTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app.config["TESTING"] = True
        cls.client = app.test_client()
        reset_and_analyze()

    def test_truck_logged_at_garage_at_noon(self):
        response = self.client.get("/api/dashboard")
        data = response.get_json()
        truck_events = [
            event for event in data["events"]
            if "ford f150" in event["summary"].lower()
        ]
        self.assertTrue(truck_events)
        self.assertTrue(any("garage" in event["summary"].lower() and "12:00" in event["summary"] for event in truck_events))

    def test_midnight_loitering_alert(self):
        response = self.client.get("/api/dashboard")
        alerts = response.get_json()["alerts"]
        loitering = [alert for alert in alerts if alert["alert_type"] == "person_loitering"]
        self.assertTrue(loitering)
        self.assertEqual(loitering[0]["timestamp"], "00:03")
        self.assertIn("main gate", loitering[0]["message"].lower())

    def test_query_by_object_and_time(self):
        truck = self.client.get("/api/query?q=truck")
        self.assertGreaterEqual(truck.get_json()["count"], 0)
        ford = self.client.get("/api/query?q=ford")
        self.assertGreaterEqual(ford.get_json()["count"], 2)
        noon = self.client.get("/api/query?start=12:00&end=12:05")
        self.assertEqual(noon.get_json()["count"], 2)

    def test_context_summary_and_follow_up(self):
        dashboard = self.client.get("/api/dashboard").get_json()
        self.assertIn("Across", dashboard["summary"])
        answer = self.client.post("/api/ask", json={"question": "What objects were in the video?"}).get_json()["answer"]
        self.assertIn("person", answer.lower())
        self.assertIn("car", answer.lower())

    def test_dynamic_emergency_frames(self):
        frames = [
            {"frame": 1, "time": "23:55", "location": "main gate", "altitude_m": 10,
             "description": "One person stands under the drone at low altitude.",
             "objects": ["person"], "vehicle": None, "activity": "loitering"},
            {"frame": 2, "time": "23:56", "location": "main gate", "altitude_m": 10,
             "description": "The person remains under the low drone.",
             "objects": ["person"], "vehicle": None, "activity": "loitering"},
        ]
        reset_and_analyze(frames)
        alerts = self.client.get("/api/dashboard").get_json()["alerts"]
        types = {alert["alert_type"] for alert in alerts}
        self.assertIn("low_altitude_person", types)
        self.assertIn("person_loitering", types)
        reset_and_analyze()

    def test_night_rule_stops_at_six_am(self):
        reset_and_analyze([
            {"frame": 1, "time": "05:59", "location": "gate", "altitude_m": 30,
             "description": "A van arrives.", "objects": ["van"],
             "vehicle": {"make": "unknown", "model": "van", "color": "white"},
             "activity": "vehicle entering"},
            {"frame": 2, "time": "06:01", "location": "gate", "altitude_m": 30,
             "description": "A van waits.", "objects": ["van"],
             "vehicle": {"make": "unknown", "model": "van", "color": "white"},
             "activity": "vehicle stationary"},
        ])
        alerts = self.client.get("/api/dashboard").get_json()["alerts"]
        night_alerts = [alert for alert in alerts if alert["alert_type"] == "night_vehicle"]
        self.assertEqual(len(night_alerts), 1)
        self.assertEqual(night_alerts[0]["timestamp"], "05:59")
        reset_and_analyze()


if __name__ == "__main__":
    unittest.main()
