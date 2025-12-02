"""
Intersection Guardian - Smart City Traffic Safety System

Main entry point for running the Intersection Guardian system with SUMO/TraCI integration.
Monitors vehicle speeds, detects pedestrian crossings, and logs safety events in real-time.
"""

import argparse
import logging
import time
import signal
import sys
from pathlib import Path
from typing import Dict
import yaml
import json

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent))

from intersection_guardian.modules.traci_connector import TraCIConnector
from intersection_guardian.modules.speed_enforcement import SpeedEnforcement
from intersection_guardian.modules.pedestrian_crossing import PedestrianCrossingMonitor
from intersection_guardian.modules.safety_logger import SafetyEventLogger

logger = logging.getLogger(__name__)

class IntersectionGuardian:
    """
    Main system orchestrator for Intersection Guardian.

    Integrates TraCI connection, modules monitoring, and safety logging.
    """

    def __init__(self, config_path: str):
        """
        Initialize the system.

        Args:
            config_path: Path to configuration YAML file
        """
        self.config = self._load_config(config_path)
        self.traci = None
        self.speed_enforcement = None
        self.pedestrian_monitor = None
        self.safety_logger = None
        self.running = False

        self._setup_system()

    def _load_config(self, config_path: str) -> Dict:
        """Load configuration from YAML file."""
        with open(config_path, 'r') as f:
            config = yaml.safe_load(f)

        # Set defaults
        config.setdefault('simulation', {})
        config['simulation'].setdefault('sumo_binary', 'sumo')
        config['simulation'].setdefault('step_length', 1.0)

        config.setdefault('logging', {})
        config['logging'].setdefault('level', 'INFO')

        config.setdefault('paths', {})
        config['paths'].setdefault('data_dir', 'data')
        config['paths'].setdefault('logs_dir', 'data/logs')

        return config

    def _setup_system(self):
        """Setup all system components."""
        # Setup logging
        log_level = getattr(logging, self.config['logging']['level'].upper(), logging.INFO)
        logging.basicConfig(
            level=log_level,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )

        # Create safety logger
        logs_dir = Path(self.config['paths']['logs_dir'])
        logs_dir.mkdir(parents=True, exist_ok=True)
        log_file = logs_dir / 'safety_events.jsonl'

        self.safety_logger = SafetyEventLogger(log_file=str(log_file))

        # Create TraCI connector
        self.traci = TraCIConnector(
            sumo_binary=self.config['simulation']['sumo_binary'],
            step_length=self.config['simulation']['step_length']
        )

        # Create monitoring modules with callbacks
        self.speed_enforcement = SpeedEnforcement(
            speed_limit_kmh=self.config.get('speed_limits', {}).get('default', 50.0),
            alert_callback=self._speed_violation_alert
        )

        # Load edge-specific speed limits if configured
        if ('speed_limits' in self.config and 'edges' in self.config['speed_limits'] and
            self.config['speed_limits']['edges'] is not None and
            isinstance(self.config['speed_limits']['edges'], dict)):
            for edge, limit in self.config['speed_limits']['edges'].items():
                self.speed_enforcement.set_edge_speed_limit(edge, limit)

        self.pedestrian_monitor = PedestrianCrossingMonitor(
            alert_callback=self._pedestrian_alert
        )

        # Load safety zones if configured
        if ('safety_zones' in self.config and self.config['safety_zones'] is not None and
            isinstance(self.config['safety_zones'], dict)):
            for zone_id, zone_info in self.config['safety_zones'].items():
                if (isinstance(zone_info, dict) and 'junction' in zone_info and 'radius' in zone_info):
                    self.pedestrian_monitor.add_safety_zone(
                        zone_id, zone_info['junction'], zone_info['radius']
                    )

        logger.info("Intersection Guardian system initialized")

    def _speed_violation_alert(self, violation):
        """Handle speed violation alerts."""
        logger.warning(f"Speed violation: {violation['veh_id']} at {violation['speed_kmh']:.1f} km/h "
                       f"over speed limit by {violation['overspeed_kmh']:.1f} km/h")
        self.safety_logger.log_traffic_violation(violation)

    def _pedestrian_alert(self, event):
        """Handle pedestrian safety alerts."""
        logger.warning(f"Pedestrian safety alert: {event['type']} - {event['person_id']}")
        self.safety_logger.log_pedestrian_event(event)

    def connect_simulation(self, sumocfg_path: str) -> bool:
        """
        Connect to SUMO simulation.

        Args:
            sumocfg_path: Path to SUMO configuration file

        Returns:
            True if connection successful
        """
        logger.info(f"Connecting to SUMO simulation: {sumocfg_path}")
        success = self.traci.connect(sumocfg_path)

        if success:
            # Get junction positions for safety zones
            # junction_positions = self.traci.get_junctions()
            # logger.info(f"Connected successfully. Found {len(junction_positions)} junctions.")
            logger.info("Connected successfully.")
        else:
            logger.error("Failed to connect to simulation")

        return success

    def run_monitoring(self, duration: float = None, max_steps: int = None):
        """
        Run real-time monitoring loop.

        Args:
            duration: Maximum simulation time to run (optional)
            max_steps: Maximum simulation steps (optional)
        """
        if not self.traci.is_connected():
            raise ConnectionError("Not connected to SUMO simulation")

        self.running = True
        step_count = 0
        start_time = time.time()

        logger.info("Starting real-time safety monitoring...")
        print("🚦 Intersection Guardian monitoring active")
        print("^C to stop monitoring")

        try:
            while self.running:
                # Check stop conditions
                if duration and self.traci.get_simulation_time() >= duration:
                    logger.info(f"Reached duration limit: {duration}s")
                    break
                if max_steps and step_count >= max_steps:
                    logger.info(f"Reached step limit: {max_steps}")
                    break

                # Advance simulation
                sim_time = self.traci.step()
                step_count += 1

                # Collect data and monitor safety
                self._monitor_step(sim_time)

                # Progress reporting
                if step_count % 100 == 0:
                    self._print_status(sim_time, step_count)

        except KeyboardInterrupt:
            logger.info("Monitoring interrupted by user")
        except Exception as e:
            logger.error(f"Error during monitoring: {e}")
        finally:
            self.running = False
            self._print_final_report()

    def _monitor_step(self, sim_time: float):
        """Perform monitoring for a single simulation step."""
        # Get vehicle data
        vehicle_data = self.traci.get_vehicle_data()

        # Monitor speed violations
        new_violations = self.speed_enforcement.check_vehicles(vehicle_data, sim_time)
        for violation in new_violations:
            # Already logged via callbacks
            pass

        # Get pedestrian data
        pedestrian_data = self.traci.get_pedestrian_data()
        junction_positions = self.traci.get_junctions()

        # Monitor pedestrian safety
        safety_events = self.pedestrian_monitor.monitor_pedestrians(
            pedestrian_data, junction_positions, sim_time
        )
        # Events already logged via callbacks

    def _print_status(self, sim_time: float, step_count: int):
        """Print current monitoring status."""
        stats = self.safety_logger.get_statistics()
        print(f"Sim time: {sim_time:.1f}s, Steps: {step_count}, Events: {stats['total_events']}")

    def _print_final_report(self):
        """Print final monitoring report."""
        print("\n" + "="*50)
        print("FINAL SAFETY REPORT")
        print("="*50)

        stats = self.safety_logger.get_statistics()
        print(f"Total Safety Events: {stats['total_events']}")

        if stats['event_types']:
            print("\nEvent Types:")
            for event_type, count in stats['event_types'].items():
                print(f"  {event_type}: {count}")

        if stats['severity_breakdown']:
            print("\nSeverity Breakdown:")
            for severity, count in stats['severity_breakdown'].items():
                print(f"  {severity.capitalize()}: {count}")

        # Module-specific statistics
        speed_stats = self.speed_enforcement.get_violation_statistics()
        if speed_stats['total_violations'] > 0:
            print(f"\nSpeed Violations: {speed_stats['total_violations']}")
            print(f"Unique Vehicles: {speed_stats['unique_vehicles']}")

        ped_stats = self.pedestrian_monitor.get_crossing_statistics()
        print(f"\nPedestrian Crossings: {ped_stats['total_crossings']}")
        print(f"Active Crossings: {ped_stats['active_crossings']}")

        print("\nReport saved to safety events log.")
        print("="*50)

    def disconnect(self):
        """Disconnect from simulation."""
        if self.traci:
            self.traci.disconnect()
        logger.info("Disconnected from simulation")

    def stop_monitoring(self):
        """Stop the monitoring loop."""
        self.running = False
        logger.info("Monitoring stop requested")

    def get_system_status(self) -> Dict:
        """Get current system status."""
        return {
            'connected': self.traci.is_connected() if self.traci else False,
            'monitoring_active': self.running,
            'simulation_time': self.traci.get_simulation_time() if self.traci else 0,
            'safety_events': self.safety_logger.get_statistics() if self.safety_logger else {},
            'speed_stats': self.speed_enforcement.get_violation_statistics() if self.speed_enforcement else {},
            'pedestrian_stats': self.pedestrian_monitor.get_crossing_statistics() if self.pedestrian_monitor else {}
        }

def signal_handler(signum, frame):
    """Handle interrupt signals."""
    if 'system' in globals():
        system.stop_monitoring()
    logger.info("Received interrupt signal, stopping...")
    sys.exit(0)

def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description='Intersection Guardian - Smart City Traffic Safety System')
    parser.add_argument('--config', default='configs/default.yaml',
                       help='Configuration file path')
    parser.add_argument('--sumocfg', required=True,
                       help='SUMO configuration (.sumocfg) file path')
    parser.add_argument('--duration', type=float,
                       help='Maximum simulation time to run (seconds)')
    parser.add_argument('--steps', type=int,
                       help='Maximum simulation steps to run')
    parser.add_argument('--status-only', action='store_true',
                       help='Print system status and exit')

    args = parser.parse_args()

    # Setup signal handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    try:
        # Initialize system
        system = IntersectionGuardian(args.config)
        globals()['system'] = system  # For signal handler access

        # Status check
        if args.status_only:
            status = system.get_system_status()
            print(json.dumps(status, indent=2))
            return

        # Connect to simulation
        if not system.connect_simulation(args.sumocfg):
            logger.error("Failed to start monitoring")
            sys.exit(1)

        # Run monitoring
        logger.info("Starting Intersection Guardian monitoring")
        system.run_monitoring(duration=args.duration, max_steps=args.steps)

    except Exception as e:
        logger.error(f"Error: {e}")
        sys.exit(1)
    finally:
        if 'system' in locals():
            system.disconnect()

if __name__ == "__main__":
    main()
