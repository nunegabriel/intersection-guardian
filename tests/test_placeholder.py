"""
Unit tests for Intersection Guardian modules.

Run with: pytest tests/
"""

import pytest
from unittest.mock import Mock, patch
import tempfile
import os
from pathlib import Path

from src.intersection_guardian.modules.speed_enforcement import SpeedEnforcement
from src.intersection_guardian.modules.pedestrian_crossing import PedestrianCrossingMonitor
from src.intersection_guardian.modules.safety_logger import SafetyEventLogger


class TestSpeedEnforcement:
    """Test speed enforcement module."""

    def test_initialization(self):
        """Test basic initialization."""
        se = SpeedEnforcement(speed_limit_kmh=60.0)
        assert se.speed_limit_kmh == 60.0
        assert se.tolerance_kmh == 0.5
        assert len(se.violations) == 0

    def test_speed_check_no_violation(self):
        """Test speed check with no violation."""
        se = SpeedEnforcement(speed_limit_kmh=50.0)
        violation = se.check_speed("veh1", 13.88, "edge1", 10.0)  # 50 km/h
        assert violation is None
        assert len(se.violations) == 0

    def test_speed_check_violation(self):
        """Test speed check with violation."""
        se = SpeedEnforcement(speed_limit_kmh=50.0)
        violation = se.check_speed("veh1", 16.67, "edge1", 10.0)  # 60 km/h
        assert violation is not None
        assert violation['veh_id'] == "veh1"
        assert violation['speed_kmh'] == 60.0
        assert violation['limit_kmh'] == 50.0
        assert violation['overspeed_kmh'] == 10.0
        assert len(se.violations) == 1

    def test_edge_specific_limits(self):
        """Test edge-specific speed limits."""
        se = SpeedEnforcement(speed_limit_kmh=50.0)
        se.set_edge_speed_limit("highway", 80.0)

        # Normal edge should use default limit
        violation1 = se.check_speed("veh1", 16.67, "normal_edge", 10.0)  # 60 km/h > 50
        assert violation1 is not None

        # Highway should use higher limit
        violation2 = se.check_speed("veh2", 16.67, "highway", 10.0)  # 60 km/h < 80
        assert violation2 is None

    def test_violation_statistics(self):
        """Test violation statistics."""
        se = SpeedEnforcement(speed_limit_kmh=50.0)
        se.check_speed("veh1", 16.67, "edge1", 10.0)  # Violation
        se.check_speed("veh1", 20.83, "edge1", 20.0)  # Another violation same vehicle
        se.check_speed("veh2", 13.88, "edge1", 30.0)  # No violation

        stats = se.get_violation_statistics()
        assert stats['total_violations'] == 2
        assert stats['unique_vehicles'] == 2  # veh1 has 2 violations

    def test_callbacks(self):
        """Test alert callbacks."""
        callback_called = []

        def mock_callback(violation):
            callback_called.append(violation)

        se = SpeedEnforcement(speed_limit_kmh=50.0, alert_callback=mock_callback)
        se.check_speed("veh1", 16.67, "edge1", 10.0)  # Violation

        assert len(callback_called) == 1
        assert callback_called[0]['veh_id'] == "veh1"


class TestPedestrianCrossingMonitor:
    """Test pedestrian crossing monitor."""

    def test_initialization(self):
        """Test basic initialization."""
        pcm = PedestrianCrossingMonitor()
        assert pcm.total_crossings == 0
        assert len(pcm.crossing_events) == 0

    def test_crossing_detection(self):
        """Test pedestrian crossing detection."""
        pcm = PedestrianCrossingMonitor()

        # Mock pedestrian data with crossing
        pedestrian_data = {
            "ped1": {
                "position": (100, 200),
                "speed": 1.0,
                "edge": "cross_e2w",
                "lane": "walk_e2w",
                "stage": {"type": 2, "description": "walking"}
            }
        }

        junction_positions = {"J1": (100, 200)}
        events = pcm.monitor_pedestrians(pedestrian_data, junction_positions, 10.0)

        assert pcm.total_crossings == 1
        assert len(pcm.crossing_events) == 1
        assert pcm.crossing_events[0]['person_id'] == "ped1"
        assert pcm.crossing_events[0]['time'] == 10.0

    def test_safety_alerts(self):
        """Test safety alert generation."""
        alerts_received = []

        def alert_callback(event):
            alerts_received.append(event)

        pcm = PedestrianCrossingMonitor(alert_callback=alert_callback)

        # Add safety zone
        pcm.add_safety_zone("zone1", "J1", 50.0)

        # Pedestrian with excessive waiting
        pedestrian_data = {
            "ped1": {
                "position": (100, 200),
                "speed": 0.5,
                "waiting_time": 70,  # Exceeds 60s threshold
                "stage": {"type": 0, "description": "waiting"}
            }
        }

        junction_positions = {"J1": (100, 200)}
        events = pcm.monitor_pedestrians(pedestrian_data, junction_positions, 10.0)

        assert len(alerts_received) >= 1
        assert alerts_received[0]['type'] == 'excessive_waiting'
        assert alerts_received[0]['person_id'] == 'ped1'

    def test_statistics(self):
        """Test crossing statistics."""
        pcm = PedestrianCrossingMonitor()

        # Simulate crossings
        pcm.record_pedestrian("ped1", "edge1", 10.0)
        pcm.record_pedestrian("ped2", "edge2", 20.0)

        stats = pcm.get_crossing_statistics()
        assert stats['total_crossings'] == 2
        assert stats['active_crossings'] == 2  # Both active since not completed


class TestSafetyEventLogger:
    """Test safety event logger."""

    def test_initialization(self):
        """Test logger initialization."""
        logger = SafetyEventLogger()
        assert len(logger.events) == 0
        assert len(logger.event_counts) == 0

    def test_log_event(self):
        """Test event logging."""
        logger = SafetyEventLogger()

        event = {
            "type": "test_event",
            "time": 10.0,
            "details": {"key": "value"}
        }

        logger.log_event(event)

        assert len(logger.events) == 1
        assert logger.events[0]['type'] == "test_event"
        assert logger.event_counts['test_event'] == 1

    def test_severity_tracking(self):
        """Test severity level tracking."""
        logger = SafetyEventLogger()

        logger.log_event({"type": "low_event", "time": 1.0, "severity": "low"})
        logger.log_event({"type": "high_event", "time": 2.0, "severity": "high"})
        logger.log_event({"type": "high_event2", "time": 3.0, "severity": "high"})

        stats = logger.get_statistics()
        assert stats['severity_breakdown']['low'] == 1
        assert stats['severity_breakdown']['high'] == 2

    def test_file_logging(self):
        """Test logging to file."""
        with tempfile.NamedTemporaryFile(mode='w', delete=False) as tmp:
            tmp_path = tmp.name

        try:
            logger = SafetyEventLogger(log_file=tmp_path)

            event = {"type": "file_test", "time": 1.0, "severity": "medium"}
            logger.log_event(event)

            # Check file was written
            assert os.path.exists(tmp_path)

            with open(tmp_path, 'r') as f:
                lines = f.readlines()
                assert len(lines) == 1

                import json
                logged_event = json.loads(lines[0])
                assert logged_event['type'] == "file_test"

        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)

    def test_event_filtering(self):
        """Test event filtering and retrieval."""
        logger = SafetyEventLogger()

        logger.log_event({"type": "speed", "time": 1.0, "severity": "low"})
        logger.log_event({"type": "pedestrian", "time": 2.0, "severity": "high"})
        logger.log_event({"type": "speed", "time": 3.0, "severity": "medium"})

        # Filter by type
        speed_events = logger.get_events(event_type="speed")
        assert len(speed_events) == 2

        # Filter by severity
        high_events = logger.get_events(severity="high")
        assert len(high_events) == 1

        # Filter by time range
        mid_events = logger.get_events(time_range=(1.5, 3.5))
        assert len(mid_events) == 2


class TestIntegration:
    """Integration tests combining modules."""

    def test_speed_enforcement_with_logger(self):
        """Test speed enforcement integrated with safety logger."""
        alerts = []

        def alert_callback(event):
            alerts.append(event)

        # Create integrated system
        se = SpeedEnforcement(speed_limit_kmh=50.0, alert_callback=alert_callback)
        logger = SafetyEventLogger()

        # Simulate violations
        violation = se.check_speed("veh1", 16.67, "edge1", 10.0)  # 60 km/h violation

        # Log the violation
        if violation:
            logger.log_traffic_violation(violation)

        # Verify integration
        assert len(alerts) == 1
        assert len(logger.events) == 1
        assert logger.events[0]['type'] == 'speed_violation'
        assert logger.events[0]['veh_id'] == 'veh1'
