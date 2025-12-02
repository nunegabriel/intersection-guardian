"""
Pedestrian Crossing Monitor for Intersection Guardian.

Detects and monitors pedestrian activities at intersections, tracks crossings,
waiting times, and potential safety issues using TraCI data.
"""

from typing import Dict, List, Optional, Tuple, Set
from collections import defaultdict
import logging

logger = logging.getLogger(__name__)

class PedestrianCrossingMonitor:
    """
    Enhanced pedestrian monitoring with TraCI integration.

    Tracks pedestrian crossings, waiting times, and detects potential
    safety situations at intersections and crossings.
    """

    def __init__(self, safety_zones: Optional[Dict[str, Dict]] = None,
                 alert_callback: Optional[callable] = None):
        """
        Initialize pedestrian crossing monitor.

        Args:
            safety_zones: Dict of zone_id -> {'junction': junction_id, 'radius': meters}
            alert_callback: Function to call for safety alerts
        """
        self.safety_zones = safety_zones or {}
        self.alert_callback = alert_callback

        # Track crossing events
        self.crossing_events: List[Dict] = []
        self.active_crossings: Set[str] = set()  # person_ids currently crossing

        # Statistics
        self.total_crossings = 0
        self.junction_crossings = defaultdict(int)  # junction -> count
        self.waiting_times = defaultdict(list)  # person_id -> list of waiting times

        # Track pedestrian positions for safety monitoring
        self.previous_positions = {}  # person_id -> (x, y)

    def add_safety_zone(self, zone_id: str, junction_id: str, radius: float):
        """Add a safety zone around a junction."""
        self.safety_zones[zone_id] = {'junction': junction_id, 'radius': radius}

    def monitor_pedestrians(self, pedestrian_data: Dict[str, Dict],
                           junction_positions: Dict[str, Tuple[float, float]],
                           time: float) -> List[Dict]:
        """
        Monitor pedestrian activities and detect crossings.

        Args:
            pedestrian_data: Dict from TraCIConnector.get_pedestrian_data()
            junction_positions: Dict from TraCIConnector.get_junctions()
            time: Current simulation time

        Returns:
            List of safety events detected
        """
        safety_events = []

        for person_id, data in pedestrian_data.items():
            # Detect crossings
            crossing_event = self._detect_crossing(person_id, data, time)
            if crossing_event:
                self.crossing_events.append(crossing_event)
                self.total_crossings += 1
                self.active_crossings.add(person_id)

            # Monitor safety situations
            safety_alert = self._monitor_safety(person_id, data, junction_positions, time)
            if safety_alert:
                safety_events.append(safety_alert)
                if self.alert_callback:
                    try:
                        self.alert_callback(safety_alert)
                    except Exception as e:
                        logger.error(f"Error in safety alert callback: {e}")

            # Track finished crossings
            self._track_completed_crossing(person_id, data, time)

        # Store positions for next step
        self.previous_positions = {pid: data['position'] for pid, data in pedestrian_data.items()}

        return safety_events

    def _detect_crossing(self, person_id: str, data: Dict, time: float) -> Optional[Dict]:
        """
        Detect if pedestrian is crossing.

        Crossing detection based on stage and edge changes.
        """
        # TraCI stage types: 2 (walking/stage), others are waiting/driving
        if data.get('stage', {}).get('type') == 2:  # pedestrian walking stage
            edge = data.get('edge', '')
            lane = data.get('lane', '')

            # Only record if crossing detected (on pedestrian crossing lanes)
            if 'cross' in edge or 'walk' in lane:
                event = {
                    "time": time,
                    "person_id": person_id,
                    "edge": edge,
                    "lane": lane,
                    "position": data.get('position'),
                    "speed": data.get('speed', 0)
                }
                logger.debug(f"Pedestrian crossing detected: {person_id} on {edge}")
                return event

        return None

    def _monitor_safety(self, person_id: str, data: Dict,
                       junction_positions: Dict[str, Tuple[float, float]],
                       time: float) -> Optional[Dict]:
        """
        Monitor for safety situations.

        Checks for pedestrians in risky areas or with unusual waiting times.
        """
        position = data.get('position')
        waiting_time = data.get('waiting_time', 0)

        # Check if in safety zone
        in_dangerous_area = False
        for zone_id, zone_info in self.safety_zones.items():
            junction_pos = junction_positions.get(zone_info['junction'])
            if junction_pos and self._distance(position, junction_pos) <= zone_info['radius']:
                in_dangerous_area = True
                break

        # Track excessive waiting
        if waiting_time > 60:  # Waited over 60 seconds
            self.waiting_times[person_id].append(waiting_time)
            return {
                "type": "excessive_waiting",
                "time": time,
                "person_id": person_id,
                "waiting_time": waiting_time,
                "position": position,
                "severity": "medium"
            }

        # Pedestrians moving too slowly in dangerous areas (might be confused)
        if in_dangerous_area and data.get('speed', 0) < 0.1 and waiting_time > 30:
            return {
                "type": "pedestrian_confusion",
                "time": time,
                "person_id": person_id,
                "waiting_time": waiting_time,
                "position": position,
                "severity": "high"
            }

        return None

    def _track_completed_crossing(self, person_id: str, data: Dict, time: float):
        """Mark crossing as completed when pedestrian exits crossing area."""
        if person_id in self.active_crossings:
            edge = data.get('edge', '')
            lane = data.get('lane', '')

            # If no longer on crossing lanes
            if 'cross' not in edge and 'walk' not in lane:
                self.active_crossings.remove(person_id)
                self.junction_crossings[self._detect_junction_from_edge(edge)] += 1

    def _detect_junction_from_edge(self, edge: str) -> str:
        """Extract junction ID from edge ID (assumes edge naming convention)."""
        # This is a simplified version - in real scenarios, you'd have mapping
        parts = edge.split('_')
        return parts[0] if parts else 'unknown'

    def _distance(self, pos1: Tuple[float, float], pos2: Tuple[float, float]) -> float:
        """Calculate Euclidean distance between two positions."""
        dx = pos1[0] - pos2[0]
        dy = pos1[1] - pos2[1]
        return (dx*dx + dy*dy)**0.5

    def get_crossing_events(self, person_id: Optional[str] = None,
                           time_range: Optional[Tuple[float, float]] = None) -> List[Dict]:
        """
        Get crossing events with optional filtering.

        Args:
            person_id: Filter by person ID
            time_range: Tuple (start_time, end_time)

        Returns:
            List of crossing events
        """
        events = list(self.crossing_events)

        if person_id:
            events = [e for e in events if e['person_id'] == person_id]

        if time_range:
            start, end = time_range
            events = [e for e in events if start <= e['time'] <= end]

        return events

    def get_crossing_statistics(self) -> Dict:
        """
        Get crossing and pedestrian statistics.

        Returns:
            Statistics dictionary
        """
        return {
            "total_crossings": self.total_crossings,
            "active_crossings": len(self.active_crossings),
            "junction_crossings": dict(self.junction_crossings),
            "safety_zones": len(self.safety_zones)
        }

    def reset(self):
        """Reset all monitoring data."""
        self.crossing_events.clear()
        self.active_crossings.clear()
        self.total_crossings = 0
        self.junction_crossings.clear()
        self.waiting_times.clear()
        self.previous_positions.clear()

    def get_count(self) -> int:
        """Legacy method for backward compatibility."""
        return self.total_crossings

    def get_events(self) -> List[Dict]:
        """Legacy method for backward compatibility."""
        return list(self.crossing_events)
