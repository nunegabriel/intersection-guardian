"""
Safety Event Logger for Intersection Guardian.

Centralized logging of all safety-related events including violations,
pedestrian incidents, and system alerts.
"""

from typing import Dict, List, Optional, Callable
from collections import defaultdict
import json
import logging
from datetime import datetime
import os

logger = logging.getLogger(__name__)

class SafetyEventLogger:
    """
    Centralized safety event logging and reporting.

    Collects all safety events from various modules, provides filtering,
    reporting, and export capabilities.
    """

    def __init__(self, log_file: Optional[str] = None,
                 alert_callbacks: Optional[List[Callable]] = None):
        """
        Initialize safety logger.

        Args:
            log_file: Optional file path to save events to
            alert_callbacks: List of functions to call for critical alerts
        """
        self.log_file = log_file
        self.alert_callbacks = alert_callbacks or []
        self.events: List[Dict] = []

        # Statistics
        self.event_counts = defaultdict(int)  # event_type -> count
        self.severity_counts = defaultdict(int)  # severity -> count

        # Create log file directory if needed
        if log_file:
            os.makedirs(os.path.dirname(log_file), exist_ok=True)

    def log_event(self, event: Dict):
        """
        Log a safety event.

        Args:
            event: Event dictionary with at least 'type' and 'time' keys
        """
        # Add timestamp if not present
        if 'timestamp' not in event:
            event['timestamp'] = datetime.now().isoformat()

        # Validate required fields
        required_fields = ['type', 'time']
        if not all(field in event for field in required_fields):
            logger.warning(f"Event missing required fields: {required_fields}")
            return

        self.events.append(event)
        self.event_counts[event['type']] += 1

        severity = event.get('severity', 'low')
        self.severity_counts[severity] += 1

        # Trigger alerts for high severity events
        if severity in ['high', 'critical']:
            self._trigger_alerts(event)

        # Save to file if configured
        if self.log_file:
            try:
                with open(self.log_file, 'a') as f:
                    json.dump(event, f)
                    f.write('\n')
            except Exception as e:
                logger.error(f"Failed to write event to log file: {e}")

        logger.info(f"Logged safety event: {event['type']} (severity: {severity})")

    def _trigger_alerts(self, event: Dict):
        """Trigger alert callbacks for critical events."""
        for callback in self.alert_callbacks:
            try:
                callback(event)
            except Exception as e:
                logger.error(f"Error in alert callback: {e}")

    def log_traffic_violation(self, violation: Dict):
        """Log a traffic violation event."""
        violation['event_category'] = 'traffic_violation'
        violation['type'] = 'speed_violation'
        violation['severity'] = self._determine_violation_severity(violation)
        self.log_event(violation)

    def log_pedestrian_event(self, event: Dict):
        """Log a pedestrian-related safety event."""
        event['event_category'] = 'pedestrian_safety'
        event['severity'] = event.get('severity', 'medium')
        self.log_event(event)

    def log_system_event(self, event_type: str, details: Dict,
                        severity: str = 'low'):
        """Log a system-related event."""
        event = {
            'type': event_type,
            'event_category': 'system',
            'severity': severity,
            'details': details,
            'time': details.get('time', 0)
        }
        self.log_event(event)

    def _determine_violation_severity(self, violation: Dict) -> str:
        """Determine severity level for a traffic violation."""
        overspeed = violation.get('overspeed_kmh', 0)

        if overspeed > 50:
            return 'critical'
        elif overspeed > 20:
            return 'high'
        elif overspeed > 10:
            return 'medium'
        else:
            return 'low'

    def get_events(self, event_type: Optional[str] = None,
                  severity: Optional[str] = None,
                  time_range: Optional[tuple] = None,
                  category: Optional[str] = None) -> List[Dict]:
        """
        Get events with optional filtering.

        Args:
            event_type: Filter by event type
            severity: Filter by severity level
            time_range: Tuple (start_time, end_time)
            category: Filter by event category

        Returns:
            List of matching events
        """
        events = list(self.events)

        if event_type:
            events = [e for e in events if e.get('type') == event_type]

        if severity:
            events = [e for e in events if e.get('severity') == severity]

        if category:
            events = [e for e in events if e.get('event_category') == category]

        if time_range:
            start_time, end_time = time_range
            events = [e for e in events if start_time <= e.get('time', 0) <= end_time]

        return events

    def get_statistics(self) -> Dict:
        """
        Get comprehensive safety statistics.

        Returns:
            Statistics dictionary
        """
        total_events = len(self.events)

        if total_events == 0:
            return {
                "total_events": 0,
                "event_types": {},
                "severity_breakdown": {},
                "most_common_event": None
            }

        # Find most common event type
        most_common = max(self.event_counts.items(), key=lambda x: x[1])

        return {
            "total_events": total_events,
            "event_types": dict(self.event_counts),
            "severity_breakdown": dict(self.severity_counts),
            "most_common_event": most_common
        }

    def export_events(self, filename: str,
                     event_filter: Optional[callable] = None) -> bool:
        """
        Export events to JSON file.

        Args:
            filename: Output filename
            event_filter: Optional filter function

        Returns:
            True if export successful
        """
        try:
            events_to_export = self.events
            if event_filter:
                events_to_export = [e for e in events_to_export if event_filter(e)]

            with open(filename, 'w') as f:
                json.dump({
                    'export_timestamp': datetime.now().isoformat(),
                    'statistics': self.get_statistics(),
                    'events': events_to_export
                }, f, indent=2)

            logger.info(f"Exported {len(events_to_export)} events to {filename}")
            return True

        except Exception as e:
            logger.error(f"Failed to export events: {e}")
            return False

    def clear_events(self):
        """Clear all logged events."""
        self.events.clear()
        self.event_counts.clear()
        self.severity_counts.clear()
        logger.info("Cleared all safety events")
