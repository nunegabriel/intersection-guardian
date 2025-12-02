"""
TraCI Connector for SUMO integration.

This module provides a clean interface to SUMO TraCI for retrieving
real-time simulation data about vehicles, pedestrians, and infrastructure.
"""

import traci
import subprocess
import time
from typing import Dict, List, Optional, Tuple
import logging
import	os

logger = logging.getLogger(__name__)

class TraCIConnector:
    """
    Manages connection to SUMO simulation via TraCI.

    Handles connection lifecycle, data retrieval, and simulation control.
    """

    def __init__(self, sumo_binary: str = "sumo", config_file: str = None, step_length: float = None):
        """
        Initialize TraCI connector.

        Args:
            sumo_binary: Path to SUMO binary ("sumo" or "sumo-gui")
            config_file: SUMO configuration file path (optional)
            step_length: Simulation step length in seconds
        """
        self.sumo_binary = sumo_binary
        self.config_file = config_file
        self.step_length = step_length
        self.connected = False

    def connect(self, config_file: str = None) -> bool:
        """
        Connect to SUMO simulation.

        Args:
            config_file: SUMO .sumocfg file path (overrides init value)

        Returns:
            True if connected successfully, False otherwise
        """
        if config_file:
            self.config_file = config_file

        if not self.config_file:
            logger.error("No SUMO configuration file specified")
            return False

        try:
            traci.start([self.sumo_binary, "-c", self.config_file,
                         "--step-length", str(self.step_length) if self.step_length else "1.0"])
            self.connected = True
            logger.info(f"Connected to SUMO simulation: {self.config_file}")
            return True
        except Exception as e:
            logger.error(f"Failed to connect to SUMO: {e}")
            self.connected = False
            return False

    def disconnect(self):
        """Close TraCI connection."""
        if self.connected:
            traci.close()
            self.connected = False
            logger.info("Disconnected from SUMO simulation")

    def is_connected(self) -> bool:
        """Check if connected to simulation."""
        return self.connected

    def step(self) -> float:
        """
        Advance simulation by one step.

        Returns:
            Current simulation time
        """
        if not self.connected:
            raise ConnectionError("Not connected to SUMO simulation")
        time = traci.simulation.getTime()
        traci.simulationStep()
        return time

    def get_vehicle_data(self, vehicle_ids: List[str] = None) -> Dict[str, Dict]:
        """
        Get data for vehicles.

        Args:
            vehicle_ids: Specific vehicle IDs to query (None for all)

        Returns:
            Dict of vehicle_id -> vehicle data
        """
        if not self.connected:
            return {}

        vehicles = vehicle_ids if vehicle_ids else traci.vehicle.getIDList()
        vehicle_data = {}

        for veh_id in vehicles:
            try:
                data = {
                    'speed': traci.vehicle.getSpeed(veh_id),  # m/s
                    'position': traci.vehicle.getPosition(veh_id),  # (x, y)
                    'lane': traci.vehicle.getLaneID(veh_id),
                    'edge': traci.vehicle.getRoadID(veh_id),
                    'route': traci.vehicle.getRoute(veh_id),
                    'type': traci.vehicle.getTypeID(veh_id)
                }
                vehicle_data[veh_id] = data
            except traci.TraCIException:
                logger.warning(f"Vehicle {veh_id} no longer exists")
                continue

        return vehicle_data

    def get_pedestrian_data(self, person_ids: List[str] = None) -> Dict[str, Dict]:
        """
        Get data for pedestrians.

        Args:
            person_ids: Specific person IDs to query (None for all)

        Returns:
            Dict of person_id -> pedestrian data
        """
        if not self.connected:
            return {}

        persons = person_ids if person_ids else traci.person.getIDList()
        pedestrian_data = {}

        for person_id in persons:
            try:
                data = {
                    'position': traci.person.getPosition(person_id),  # (x, y)
                    'angle': traci.person.getAngle(person_id),
                    'speed': traci.person.getSpeed(person_id),  # m/s
                    'edge': traci.person.getRoadID(person_id),
                    'lane': traci.person.getLaneID(person_id),
                    'waiting_time': traci.person.getWaitingTime(person_id),
                    'stage': traci.person.getStage(person_id)
                }
                pedestrian_data[person_id] = data
            except traci.TraCIException:
                logger.debug(f"Person {person_id} no longer exists")
                continue

        return pedestrian_data

    def get_junctions(self) -> Dict[str, Tuple[float, float]]:
        """
        Get all junction positions.

        Returns:
            Dict of junction_id -> (x, y) position
        """
        if not self.connected:
            return {}

        junctions = {}
        for junction_id in traci.junction.getIDList():
            position = traci.junction.getPosition(junction_id)
            junctions[junction_id] = position
        return junctions

    def get_lanes_in_radius(self, center: Tuple[float, float], radius: float) -> List[str]:
        """
        Get lane IDs within radius of a point.

        Args:
            center: (x, y) center point
            radius: Search radius in meters

        Returns:
            List of lane IDs
        """
        if not self.connected:
            return []

        lanes = []
        for lane_id in traci.lane.getIDList():
            shape = traci.lane.getShape(lane_id)
            if shape:
                # Check if lane midpoint is within radius
                x_coords, y_coords = zip(*shape)
                mid_x = (min(x_coords) + max(x_coords)) / 2
                mid_y = (min(y_coords) + max(y_coords)) / 2
                dx, dy = mid_x - center[0], mid_y - center[1]
                if (dx*dx + dy*dy) <= (radius*radius):
                    lanes.append(lane_id)
        return lanes

    def get_simulation_time(self) -> float:
        """Get current simulation time."""
        return traci.simulation.getTime() if self.connected else 0.0

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit - ensures disconnection."""
        self.disconnect()
