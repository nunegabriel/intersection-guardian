"""
Speed Enforcement Module for Intersection Guardian.

Monitors vehicle speeds and detects violations using data from SUMO/TraCI.
Provides configurable speed limits, violation thresholds, and safety alerts.
"""

from typing import Dict, List, Optional, Callable
from collections import defaultdict
import logging

logger = logging.getLogger(__name__)

class SpeedEnforcement:
    """
    Enhanced speed enforcement with TraCI integration.

    Monitors vehicle speeds in real-time, detects violations, and provides
    safety alerts for speed-related incidents.
    """

    def __init__(self, speed_limit_kmh: float = 50.0, tolerance_kmh: float = 0.5,
                 alert_callback: Optional[Callable] = None):
        """
        Initialize speed enforcement.

        Args:
            speed_limit_kmh: Default speed limit in km/h
            tolerance_kmh: Tolerance for speed limit violations
            alert_callback: Function to call when violations occur
        """
        self.speed_limit_kmh = speed_limit_kmh
        self.tolerance_kmh = tolerance_kmh
        self.alert_callback = alert_callback
        self.violations: List[Dict] = []

        # Track violation statistics
        self.violation_counts = defaultdict(int)  # veh_id -> count
        self.edge_limits = {}  # edge_id -> speed_limit_kmh (optional edge-specific limits)

    def set_speed_limit(self, limit_kmh: float):
        """Set default speed limit."""
        self.speed_limit_kmh = limit_kmh

    def set_edge_speed_limit(self, edge_id: str, limit_kmh: float):
        """Set speed limit for specific edge."""
        self.edge_limits[edge_id] = limit_kmh

    def check_vehicles(self, vehicle_data: Dict[str, Dict], time: float) -> List[Dict]:
        """
        Check speeds for all vehicles in data and record violations.

        Args:
            vehicle_data: Dict from TraCIConnector.get_vehicle_data()
            time: Current simulation time

        Returns:
            List of new violations detected
        """
        new_violations = []

        for veh_id, data in vehicle_data.items():
            violation = self.check_speed(veh_id, data['speed'],
                                       data['edge'], time)
            if violation:
                new_violations.append(violation)
                if self.alert_callback:
                    try:
                        self.alert_callback(violation)
                    except Exception as e:
                        logger.error(f"Error in alert callback: {e}")

        return new_violations

    def check_speed(self, veh_id: str, speed_m_s: float, edge: str, time: float) -> Optional[Dict]:
        """
        Check speed and record violation if above limit.

        Args:
            veh_id: vehicle id
            speed_m_s: speed in meters/second
            edge: current edge ID
            time: simulation timestamp (float)

        Returns:
            Violation dict if violation occurred, None otherwise
        """
        speed_kmh = speed_m_s * 3.6

        # Use edge-specific limit if available, otherwise default
        speed_limit = self.edge_limits.get(edge, self.speed_limit_kmh)

        if speed_kmh > speed_limit + self.tolerance_kmh:
            violation = {
                "time": time,
                "veh_id": veh_id,
                "speed_kmh": round(speed_kmh, 2),
                "limit_kmh": speed_limit,
                "edge": edge,
                "overspeed_kmh": round(speed_kmh - speed_limit, 2)
            }
            self.violations.append(violation)
            self.violation_counts[veh_id] += 1
            logger.info(f"Speed violation: {veh_id} at {speed_kmh:.1f} km/h "
                       f"(limit {speed_limit:.1f}) on {edge}")
            return violation
        return None

    def get_violations(self, veh_id: Optional[str] = None,
                      time_range: Optional[tuple] = None) -> List[Dict]:
        """
        Get violations with optional filtering.

        Args:
            veh_id: Filter by vehicle ID
            time_range: Tuple (start_time, end_time) to filter

        Returns:
            List of violation dictionaries
        """
        violations = list(self.violations)

        if veh_id:
            violations = [v for v in violations if v['veh_id'] == veh_id]

        if time_range:
            start_time, end_time = time_range
            violations = [v for v in violations if start_time <= v['time'] <= end_time]

        return violations

    def get_violation_statistics(self) -> Dict:
        """
        Get violation statistics.

        Returns:
            Dict with violation stats
        """
        if not self.violations:
            return {"total_violations": 0, "unique_vehicles": 0, "most_violations": None}

        return {
            "total_violations": len(self.violations),
            "unique_vehicles": len(self.violation_counts),
            "most_violations": max(self.violation_counts.items(), key=lambda x: x[1])
        }

    def reset(self):
        """Reset all violation data."""
        self.violations.clear()
        self.violation_counts.clear()

    def get_current_speed_limit(self, edge: Optional[str] = None) -> float:
        """Get current speed limit for edge or default."""
        return self.edge_limits.get(edge, self.speed_limit_kmh) if edge else self.speed_limit_kmh
