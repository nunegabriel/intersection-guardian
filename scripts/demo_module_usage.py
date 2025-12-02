#!/usr/bin/env python3
from src.intersection_guardian.modules.speed_enforcement import SpeedEnforcement
from src.intersection_guardian.modules.pedestrian_crossing import PedestrianCrossingMonitor
import time

def demo():
    se = SpeedEnforcement(speed_limit_kmh=50)
    pc = PedestrianCrossingMonitor()

    print("Simulating some events...")
    # simulate vehicle passing
    se.check_speed("veh_1", 14.5, "road1", 1.0)  # ~52.2 km/h => violation
    se.check_speed("veh_2", 10.0, "road1", 2.0)  # ~36 km/h => ok

    violations = se.get_violations()
    print("Speed violations:")
    if violations:
        for v in violations:
            print(f"  Vehicle {v['veh_id']} at {v['speed_kmh']} km/h (over by {v['overspeed_kmh']} km/h)")
    else:
        print("  None")

    print("Pedestrian crossings: Simulated 0 for demo")

if __name__ == "__main__":
    demo()
