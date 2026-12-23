# Campus Mail Bot

An autonomous indoor office delivery robot built on **ROS 2 Jazzy**, **Gazebo Harmonic**, **SLAM Toolbox**, and **Nav2**. The system executes end-to-end map construction via pose-graph SLAM, KLD-adaptive Monte Carlo localization (AMCL), and multi-goal trajectory optimization across constrained office corridors, complete with automated quantitative benchmarking.

---

## System Architecture

The autonomy pipeline decouples simulation physics from navigation logic via `ros_gz_bridge`, operating strictly on deterministic simulation time (`/clock`).

```mermaid
flowchart LR
    subgraph Gazebo["Gazebo Harmonic (Headless Physics)"]
        World["campus_offices.sdf<br/>(10m × 8m Floor Plan)"]
        Robot["mail_bot<br/>(DiffDrive + 360° LiDAR)"]
    end

    Bridge["ros_gz_bridge<br/>(/scan, /odom, /tf, /clock, /cmd_vel)"]

    subgraph Mapping["Phase 1: Online Pose-Graph SLAM"]
        Teleop["teleop_twist_keyboard"]
        SLAM["slam_toolbox<br/>(Ceres Optimization)"]
        MapFile[("campus_map.yaml / .pgm")]
    end

    subgraph Delivery["Phase 2: Localization & Control"]
        MapSrv["map_server"]
        AMCL["amcl<br/>(Particle Filter)"]
        Nav2["Nav2 Stack<br/>(NavFn + DWB Local Planner)"]
        Runner["mission_runner.py<br/>(Simple Commander API)"]
    end

    Logs[("results/*.csv & summary.md")]

    Robot <--> Bridge
    Bridge -->|/scan, /odom, /tf| SLAM
    Teleop -->|/cmd_vel| Bridge
    SLAM -->|map_saver_cli| MapFile

    MapFile --> MapSrv
    MapSrv -->|/map| AMCL
    MapSrv -->|/map| Nav2
    Bridge -->|/scan, /odom, /tf| AMCL
    Bridge -->|/scan, /odom, /tf| Nav2
    Runner <-->|NavigateToPose Action| Nav2
    Nav2 -->|/cmd_vel| Bridge
    Runner --> Logs
```

### Coordinate Transform Integrity (REP-105)
Sensor fusion and closed-loop control rely on an unbroken transform chain synchronized across all nodes: `map → odom → base_link → lidar_link`. `amcl` supplies the global drift correction (`map → odom` at 20 Hz), Gazebo's differential-drive plugin integrates wheel odometry (`odom → base_link` at 30 Hz), and a static broadcaster anchors the planar LiDAR frame (Δ z = 0.11 m).

<p align="center">
  <img src="pic/tf_tree.jpg" alt="REP-105 TF2 Transform Tree" width="85%"/>
  <br>
  <em>Verified TF2 hierarchy captured via <code>tf2_tools view_frames</code>, confirming continuous frame connectivity and nominal broadcast rates.</em>
</p>

---

## Repository Structure

```text
campus_mail_bot/
├── setup.sh                            # Automated ROS 2 Jazzy & Gazebo Harmonic environment setup
├── pic/                                # Visual verification & telemetry captures
├── docs/                               # System theory, workflow protocol, IEEE report, and references
├── results/                            # Automated CSV telemetry logs and summary tables
├── scripts/
│   ├── save_map.sh                     # Occupancy grid serialization wrapper
│   └── export_tf_tree.sh               # TF2 tree and topic rate auditing utility
├── tools/
│   ├── generate_world_and_map.py       # Parametric SDF world & ground-truth map generator
│   ├── make_nav2_params.py             # Nav2 configuration generator (baseline vs. tuned)
│   └── summarize_results.py            # CSV post-processing and statistical aggregation
└── src/campus_mail_bot/
    ├── config/                         # Bridge, SLAM Toolbox, Nav2, and delivery route definitions
    ├── launch/                         # Modular launch files (sim_common, mapping, delivery)
    ├── maps/                           # Serialized 0.05 m/px occupancy grid
    ├── rviz/                           # Pre-configured RViz2 visualization profiles
    ├── worlds/                         # 10m × 8m office floor plan & differential-drive robot SDF
    └── campus_mail_bot/
        └── mission_runner.py           # Multi-goal mission controller & real-time metric logger
```

---

## Environment Setup & Execution

### 0. Build & Initialization
Execute once on Ubuntu 24.04 to install dependencies and compile the `ament_python` package:
```bash
chmod +x setup.sh scripts/*.sh tools/*.py
./setup.sh
```
*(Source the workspace in every new terminal: `source /opt/ros/jazzy/setup.bash && source install/setup.bash`)*

---

### 1. Phase 1: Occupancy Grid Synthesis (SLAM)
Launch headless Gazebo, `ros_gz_bridge`, `slam_toolbox`, and RViz2:
```bash
ros2 launch campus_mail_bot mapping.launch.py
```
In a secondary terminal, teleoperate the robot at reduced velocity (`press z` $3\times$) through the central corridor and Offices A, B, and C, then serialize the map:
```bash
ros2 run teleop_twist_keyboard teleop_twist_keyboard
./scripts/save_map.sh
```

<p align="center">
  <img src="pic/mapping_rviz.jpg" alt="SLAM Occupancy Grid Generation" width="85%"/>
  <br>
  <em>Incremental occupancy grid synthesis in RViz2. Raw 10 Hz LiDAR returns (red) register against the 0.05 m/px grid, resolving the 1.25 m reception chokepoint and 1.20 m office doorways.</em>
</p>

---

### 2. Phase 2: Autonomous Delivery & Benchmarking
Terminate Phase 1, then initialize the localization and navigation stack with either the baseline (`0.55 m` inflation) or tuned (`0.30 m` inflation) profile:
```bash
ros2 launch campus_mail_bot delivery.launch.py params_file:=nav2_baseline.yaml
# Or for the tuned profile:
ros2 launch campus_mail_bot delivery.launch.py params_file:=nav2_tuned.yaml
```
Once AMCL particles converge in RViz2, dispatch an automated multi-goal mission (`Reception → Office A → Office B → Office C`):
```bash
ros2 run campus_mail_bot mission_runner --route default --trial 1 --tag baseline
```

<p align="center">
  <img src="pic/launch_and_mission.jpg" alt="Bringup and Automated Mission Execution" width="85%"/>
  <br>
  <em>Concurrent Nav2 lifecycle activation (top-left) and real-time goal execution via <code>mission_runner.py</code> (bottom-right).</em>
</p>

<p align="center">
  <img src="pic/delivery_rviz.jpg" alt="Closed-Loop Nav2 Trajectory Execution" width="85%"/>
  <br>
  <em>Closed-loop navigation in RViz2: converged AMCL particle cloud (green), global Dijkstra plan (red), and dynamically feasible DWB local rollout (blue) entering Office B.</em>
</p>

---

## Performance Analysis & Hyperparameter Trade-Offs

To quantify the impact of obstacle inflation on narrow-corridor traversability, $N = 8$ automated trials were executed across two delivery sequences (`default` and `alt`), isolating costmap `inflation_radius` as the sole independent variable.

| Configuration | Route | Trials | Goal Success | Mean Time (s) | Mean Distance (m) | Near-Collisions ($<0.22\text{ m}$) | Min Clearance (m) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `baseline` ($0.55\text{ m}$) | `default` | 2 | 5/6 (83.3%) | 119.38 | 15.97 | 0 | 0.285 |
| `baseline` ($0.55\text{ m}$) | `alt` | 2 | 6/6 (100%) | 121.53 | 20.73 | 0 | 0.310 |
| `tuned_inflation` ($0.30\text{ m}$) | `default` | 2 | 6/6 (100%) | **82.35** | **15.48** | 1 | 0.214 |
| `tuned_inflation` ($0.30\text{ m}$) | `alt` | 2 | 6/6 (100%) | **99.88** | **18.96** | 2 | 0.208 |

<p align="center">
  <img src="pic/terminal_benchmark.jpg" alt="Automated Benchmark Summary" width="85%"/>
  <br>
  <em>Post-processed benchmark telemetry generated via <code>python3 tools/summarize_results.py</code>.</em>
</p>

### Key Engineering Findings
* **Traversability vs. Clearance Trade-Off:** Under the `0.55 m` baseline, overlapping inflation zones inside the $1.20\text{ m}$ doorways induced DWB trajectory hesitation, triggering 9 recovery behaviors and one timeout (`Trial 3`). Reducing `inflation_radius` to `0.30 m` opened a wider low-cost corridor, achieving **100% goal completion (12/12)** and reducing mean mission time by **24.4%** ($120.45\text{ s} \rightarrow 91.11\text{ s}$), at the cost of tightening minimum wall clearance from $0.285\text{ m}$ to $0.208\text{ m}$.
* **Virtualization Determinism:** Running Gazebo in headless mode (`gz sim -r -s`) with disabled shadows and capped AMCL particle bounds ($300\text{–}1000$) eliminated TF buffer clock-jump discontinuities on 2-core virtual machines.

---

## Documentation & Team

* **System Theory & Kinematics:** `docs/01_PROJECT_IDEA_AND_THEORY.md`
* **Execution Protocol:** `docs/02_STEP_BY_STEP_WORKFLOW_GUIDE.md`
* **IEEE Technical Report:** `docs/03_IEEE_TECHNICAL_REPORT_TEMPLATE.md`
* **Bibliography & Disclosures:** `docs/04_SOURCES_AND_REFERENCES.md`

---
## Authors & Contributions

| Avatar | Contributor | GitHub | Role & Scope |
| :---: | :--- | :--- | :--- |
| <img src="https://github.com" width="55" height="55" style="border-radius: 50%;"/> | **Sarah Abu Mandil** | [@Sarah-Abu-Mandil](https://github.com) | System integration, Gazebo world & robot kinematics (`campus_offices.sdf`), `ros_gz_bridge`, TF2 tree, and end-to-end execution |
| <img src="https://github.com" width="55" height="55" style="border-radius: 50%;"/> | **Asala AbuGharara** | [@AsalaAbuGharara](https://github.com) | Pose-graph SLAM configuration (`slam_params.yaml`), occupancy grid verification, and AMCL localization tuning |
| <img src="https://github.com" width="55" height="55" style="border-radius: 50%;"/> | **Nada Abu Alkhair** | [@NadaAbuAlkhair](https://github.com) | Nav2 costmap hyperparameter design (`nav2_baseline.yaml` vs. `nav2_tuned.yaml`) and benchmark route matrix |
| <img src="https://github.com" width="55" height="55" style="border-radius: 50%;"/> | **Aseel Abu Rabee** | [@AseelAbuRabee](https://github.com) | Automated mission runner (`mission_runner.py`), CSV telemetry aggregation, and IEEE technical documentation |
