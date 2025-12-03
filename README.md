# Intersection Guardian 🚦

**Authors:** Gabriel Nunekpeku <nune.gabriel.gn@gmail.com>, Edudzi Mamattah <medudzi@gmail.com>

A modular smart-city traffic-safety system that monitors vehicle speeds, detects pedestrian crossings, and logs safety events with realistic urban-mobility simulation integration via SUMO + TraCI.

## Features

- **Real-time Vehicle Monitoring**: Track vehicle speeds and detect violations with configurable speed limits
- **Pedestrian Safety**: Monitor pedestrian crossings and detect safety hazards
- **TraCI Integration**: Seamless connection to SUMO simulations for realistic traffic scenarios
- **Safety Event Logging**: Centralized logging and reporting of all safety events
- **Modular Architecture**: Extensible design for easy customization and expansion
- **Configuration Management**: Flexible YAML-based configuration system

## Installation

### Prerequisites

- Python 3.8+
- SUMO (Simulation of Urban Mobility) - [Download here](https://sumo.dlr.de/docs/Downloads.html)

### Setup

1. Clone the repository:
```bash
git clone <repository-url>
cd IntersectionGuardian
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Configure SUMO path (optional):
   - Edit `configs/default.yaml` and set `simulation.sumo_home` to your SUMO installation path
   - Or set the `SUMO_HOME` environment variable

## How to Run

### Quick Demo (Recommended for Getting Started)

The project includes a pre-configured simple intersection simulation that you can run immediately:

1. **Visual Simulation (GUI)**:
   ```bash
   sumo-gui -c data/simple.sumocfg
   ```
   Opens a graphical window showing vehicles moving through the intersection.

2. **Terminal Simulation**:
   ```bash
   sumo -c data/simple.sumocfg
   ```
   Runs the simulation in the command line without a GUI.

3. **With Safety Monitoring**:
   ```bash
   ./scripts/run_local_demo.sh
   ```
   Launches the full Intersection Guardian system, starting SUMO in the background and monitoring traffic safety in real-time.

### Full Monitoring System

For custom simulations or advanced monitoring features:

```bash
python -m src.main --sumocfg path/to/your_simulation.sumocfg
```

## Quick Start

### Simple Demo

A pre-configured SUMO simulation is provided in the `data/` directory with a small 2-junction intersection network.

**Run the SUMO simulation directly (with GUI):**
```bash
sumo-gui -c data/simple.sumocfg
```

**Run the SUMO simulation in terminal-only mode:**
```bash
sumo -c data/simple.sumocfg
```

**Run the Intersection Guardian monitoring system:**
```bash
./scripts/run_local_demo.sh
# or equivalently:
python -m src.main --sumocfg data/simple.sumocfg
```

This will start SUMO in headless mode and run real-time safety monitoring, logging speed violations and pedestrian events to the console and log files.

### Running Custom Simulations

1. Create or obtain a SUMO configuration file (`.sumocfg`)

2. Run the monitoring system:
```bash
python -m src.main --sumocfg path/to/your/simulation.sumocfg
```

### Basic Module Demo

Run the built-in module unit tests and demos:
```bash
python scripts/demo_module_usage.py
```

## Configuration

The system uses YAML configuration files. The default configuration is in `configs/default.yaml`:

```yaml
simulation:
  sumo_binary: "sumo"  # Use "sumo-gui" for visual simulation
  step_length: 1.0     # Simulation step length in seconds

speed_limits:
  default: 50.0        # Default speed limit (km/h)
  edges:              # Edge-specific limits
    highway: 80.0

safety_zones:
  main_intersection:
    junction: "J1"
    radius: 50.0      # Safety zone radius in meters
```

## Usage Examples

### Command Line Interface

```bash
# Basic monitoring
python -m src.main --sumocfg simulation.sumocfg

# Run for specific duration
python -m src.main --sumocfg simulation.sumocfg --duration 3600

# Run for specific number of steps
python -m src.main --sumocfg simulation.sumocfg --steps 1000

# Use custom config file
python -m src.main --config configs/custom.yaml --sumocfg simulation.sumocfg

# Check system status
python -m src.main --status-only
```

### Programmatic Usage

```python
from intersection_guardian.modules.traci_connector import TraCIConnector
from intersection_guardian.modules.speed_enforcement import SpeedEnforcement
from intersection_guardian.modules.pedestrian_crossing import PedestrianCrossingMonitor
from intersection_guardian.modules.safety_logger import SafetyEventLogger

# Initialize components
traci = TraCIConnector("sumo", "path/to/config.sumocfg")
speed_monitor = SpeedEnforcement(speed_limit_kmh=50.0)
pedestrian_monitor = PedestrianCrossingMonitor()
safety_logger = SafetyEventLogger()

# Connect to simulation
if traci.connect():
    try:
        while True:  # Monitoring loop
            sim_time = traci.step()

            # Monitor vehicle speeds
            vehicle_data = traci.get_vehicle_data()
            violations = speed_monitor.check_vehicles(vehicle_data, sim_time)

            # Monitor pedestrians
            pedestrian_data = traci.get_pedestrian_data()
            junction_positions = traci.get_junctions()
            safety_events = pedestrian_monitor.monitor_pedestrians(
                pedestrian_data, junction_positions, sim_time
            )

            # All events are automatically logged via callbacks

    finally:
        traci.disconnect()
```

### Configuring Speed Limits

```python
from intersection_guardian.modules.speed_enforcement import SpeedEnforcement

# Create speed enforcement with custom limits
speed_monitor = SpeedEnforcement(speed_limit_kmh=50.0)

# Set edge-specific limits
speed_monitor.set_edge_speed_limit("highway_entrance", 80.0)
speed_monitor.set_edge_speed_limit("residential_street", 30.0)

# Check specific vehicle
violation = speed_monitor.check_speed("vehicle_123", 18.0, "highway_entrance", 100.0)
if violation:
    print(f"Violation: {violation['overspeed_kmh']} km/h over limit")
```

### Safety Event Analysis

```python
from intersection_guardian.modules.safety_logger import SafetyEventLogger

# Load logged events
logger = SafetyEventLogger("data/logs/safety_events.jsonl")

# Get statistics
stats = logger.get_statistics()
print(f"Total events: {stats['total_events']}")
print(f"Severity breakdown: {stats['severity_breakdown']}")

# Filter events
speed_violations = logger.get_events(event_type="speed_violation")
high_severity = logger.get_events(severity="high")

# Export filtered events
logger.export_events("speed_report.json",
                    lambda e: e.get('time', 0) > 1000)  # Time > 1000s
```

## Architecture

### Core Modules

- **`TraCIConnector`**: Handles SUMO simulation connection and data retrieval
- **`SpeedEnforcement`**: Monitors vehicle speeds and detects violations
- **`PedestrianCrossingMonitor`**: Tracks pedestrian movements and safety
- **`SafetyEventLogger`**: Centralized event logging and reporting

### Data Flow

```
SUMO Simulation → TraCI → Modules → Event Logger → Reports
     ↓              ↓         ↓        ↓
Vehicle Data    Real-time   Safety    JSON/Console
Pedestrian Data Monitoring  Events    Export
```

## Testing

Run the test suite:

```bash
# Install test dependencies
pip install pytest pytest-cov

# Run all tests
pytest

# Run with coverage
pytest --cov=src/intersection_guardian

# Run specific test file
pytest tests/test_speed_enforcement.py
```

## Creating SUMO Simulations

To use Intersection Guardian, you need SUMO network and route files:

1. Create a SUMO network (using `netedit` or from OSM data)
2. Define routes and vehicle types
3. Create a `.sumocfg` configuration file
4. Include pedestrian flows (optional)

Example minimal `.sumocfg`:
```xml
<configuration>
    <input>
        <net-file value="network.net.xml"/>
        <route-files value="routes.rou.xml"/>
        <additional-files value="pedestrians.add.xml"/>
    </input>
    <time>
        <begin value="0"/>
        <end value="3600"/>
    </time>
</configuration>
```

## API Reference

### TraCIConnector

- `connect(config_file)`: Connect to SUMO simulation
- `get_vehicle_data()`: Get all vehicle data
- `get_pedestrian_data()`: Get all pedestrian data
- `step()`: Advance simulation one step

### SpeedEnforcement

- `check_vehicles(vehicle_data, time)`: Check all vehicles for violations
- `set_speed_limit(limit)`: Set default speed limit
- `set_edge_speed_limit(edge, limit)`: Set edge-specific limit

### PedestrianCrossingMonitor

- `monitor_pedestrians(pedestrian_data, junctions, time)`: Monitor pedestrians
- `add_safety_zone(zone_id, junction, radius)`: Add safety monitoring zone
- `get_crossing_statistics()`: Get crossing statistics

### SafetyEventLogger

- `log_event(event)`: Log a safety event
- `get_events(filters...)`: Retrieve filtered events
- `export_events(filename)`: Export events to file

## Future Extensions

The Intersection Guardian system has been designed with modularity and extensibility in mind. Here are potential future enhancements that could be implemented:

### Advanced Analytics & AI
- **Predictive Safety Analysis**: Use machine learning algorithms to predict potential collision risks before they occur
- **Trend Analysis**: Historical data analysis to identify patterns and high-risk time periods
- **Anomaly Detection**: Automated detection of unusual traffic behaviors or system malfunctions

### Real-world Integration
- **Smart Traffic Light Control**: Integration with adaptive traffic signal systems for dynamic signal timing
- **CCTV Integration**: Connect with existing traffic cameras for visual verification of safety events
- **IoT Sensor Network**: Integration with road sensors, weather stations, and infrastructure monitoring devices

### Communication & Alerts
- **Real-time Alerts**: SMS/email notifications and mobile app alerts for safety incidents
- **Emergency Services Integration**: Automatic alerts to emergency services with incident data
- **Public Information Dashboard**: Web-based dashboard for citizens to view safety statistics and incident reports

### Enhanced Monitoring Capabilities
- **Advanced Pedestrian Analysis**: Integration with pedestrian counting systems and behavior analysis
- **Vehicle Classification**: Enhanced detection of different vehicle types (emergency, autonomous, heavy vehicles)
- **Environmental Factors**: Integration of weather conditions and road conditions into safety calculations
- **Multi-junction Coordination**: System-wide monitoring across multiple intersections with coordinated safety responses

### Data Management & Privacy
- **Blockchain Integration**: Immutable safety records for accident investigations and insurance claims
- **Privacy-preserving Analytics**: Techniques to analyze safety data while protecting individual privacy
- **Data Export Standards**: Standardized formats for sharing safety data with authorities and researchers

### User Interfaces
- **Web Dashboard**: Comprehensive web interface for system monitoring and configuration
- **Mobile Application**: Citizen-facing app for reporting incidents and viewing safety data
- **Operator Control Panel**: Advanced interface for traffic operators to manage safety responses

### Scalability & Performance
- **Distributed Processing**: Support for high-traffic urban environments with multiple processing nodes
- **Real-time Edge Computing**: Localized processing at traffic intersections for immediate response
- **Cloud Integration**: Cloud-based analytics and storage for large-scale deployments

### Research & Education
- **Simulation Mode**: Advanced simulation capabilities for testing safety scenarios offline
- **Educational Tools**: Tools for traffic safety education and research
- **API for Researchers**: Rich programmatic APIs for academic research and innovation

Contributions for any of these extensions are welcome! Please see the Contributing section below for guidelines.

## Contributing

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/new-feature`
3. Make your changes and add tests
4. Run tests: `pytest`
5. Submit a pull request

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Acknowledgments

- Built with [SUMO](https://sumo.dlr.de/) (Simulation of Urban Mobility)
- Uses [TraCI](https://sumo.dlr.de/docs/TraCI.html) for simulation control
- Inspired by smart city traffic safety initiatives

---

For issues, questions, or contributions, please create an issue on the project's repository.
