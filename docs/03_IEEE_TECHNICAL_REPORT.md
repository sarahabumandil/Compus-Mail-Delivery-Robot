# Campus Mail Bot: Autonomous Indoor Office Delivery Robot in Simulation

**Sarah Abu Mandil, Asala Abo Grara, Nada Abualkhear, Aseel Abu Rabie**  
DSAI 4304 Robotics Programming — Instructor: Dr. Shadia Yahya Baroud — First Semester 2026–2027

### Abstract
Indoor mail and document delivery in office environments involves repetitive manual transit that autonomous mobile robots can efficiently automate. This paper presents *Campus Mail Bot*, a simulated differential-drive delivery robot operating inside a 10 m × 8 m office floor plan using ROS 2 Jazzy, Gazebo Harmonic, SLAM Toolbox, Adaptive Monte Carlo Localization (AMCL), and Nav2. Equipped with a 360° 2D LiDAR and wheel odometry, the robot constructs and saves an occupancy grid map via online pose-graph SLAM, relocalizes upon system restart, and executes multi-goal delivery sequences from a reception zone to three offices (Offices A, B, and C) through a custom mission controller built on the Nav2 Simple Commander API. We evaluate a baseline Nav2 configuration (costmap inflation radius 0.55 m) against a tuned configuration (0.30 m) across 8 automated trials over two delivery routes, logging goal completion, simulation duration, path distance, recovery behaviors, and near-collision events (< 0.22 m) to CSV. The robot achieved 11/12 goals (91.7%) under the baseline configuration and 12/12 goals (100%) under the tuned configuration, reducing mean mission time by 24.4% (from 120.45 s to 91.11 s) while introducing three minor near-collision events (minimum clearance 0.208 m). These findings support the hypothesis that reducing costmap inflation improves narrow-passage efficiency while highlighting the resulting clearance safety trade-off.

**Keywords:** mobile robot navigation, SLAM, AMCL, Nav2, ROS 2, Gazebo Harmonic

---

## I. Introduction
Routine internal logistics—such as distributing physical mail, signed administrative forms, and small supplies across office rooms—consumes valuable staff time. Autonomous mobile robots (AMRs) address this challenge by combining onboard perception, simultaneous localization and mapping (SLAM), and real-time path planning to navigate structured indoor spaces without human intervention.

In this project, we design and evaluate **Campus Mail Bot** inside a simulated 10 m × 8 m single-floor office environment (`campus_offices.sdf`). The floor plan includes a starting Reception zone at world coordinates $(-3.5, -2.5)$ m and three target offices—Office A $(-3.0, 2.5)$ m, Office B $(0.0, 2.5)$ m, and Office C $(3.0, 2.5)$ m—connected via 1.20 m doorways to a central corridor. Crucially, a structural partition near Reception creates a narrow $\approx 1.25$ m passage, testing how costmap inflation parameters affect path feasibility and clearance.

The system satisfies five measurable engineering requirements:
* **(R1) Mapping:** Build and save a 2D occupancy grid map of the office floor using SLAM Toolbox.
* **(R2) Relocalization:** Load the saved map after a full simulation restart and localize accurately using AMCL.
* **(R3) Autonomous Delivery:** Navigate sequentially to three ordered office goals without manual teleoperation.
* **(R4) Quantitative Benchmarking:** Automatically record mission time, path distance, goal success, recoveries, and near-collision events ($< 0.22$ m) to CSV logs.
* **(R5) Reproducibility:** Provide a self-contained ROS 2 package executable on a 2-core VirtualBox Ubuntu 24.04 environment via single-command launch files.

**Main Contributions:**
1. A complete, resource-optimized ROS 2 Jazzy and Gazebo Harmonic simulation stack tailored for headless execution on dual-core virtual machines.
2. An automated benchmarking node (`mission_runner.py`) that executes multi-goal delivery routes (`default` and `alt`) and logs high-resolution performance metrics.
3. An empirical comparison of Nav2 costmap inflation radii ($0.55$ m vs. $0.30$ m), quantifying the trade-off between narrow-passage traversal speed and obstacle clearance.

The remainder of this paper is organized as follows: Section II details the system architecture and theoretical models; Section III describes the ROS 2 software implementation; Section IV outlines the experimental methodology; Section V presents and discusses the benchmark results; and Section VI concludes with future improvements.

---

## II. System Design

### A. System Architecture
The autonomy stack follows a two-stage pipeline bridged between Gazebo Harmonic and ROS 2 Jazzy via `ros_gz_bridge` [1]–[3] (see Fig. 1). In Stage 1 (*Mapping*), manual teleoperation drives the robot while `slam_toolbox` generates the occupancy grid. In Stage 2 (*Delivery*), `map_server` serves the static map, `amcl` estimates the global robot pose, `nav2` computes global and local trajectories, and `mission_runner` dispatches sequential `NavigateToPose` action goals.

```mermaid
flowchart LR
    Gazebo["Gazebo Harmonic<br/>(campus_offices.sdf + mail_bot)"] <--> Bridge["ros_gz_bridge<br/>(/scan, /odom, /tf, /clock, /cmd_vel)"]
    Bridge --> SLAM["Phase 1: slam_toolbox<br/>(Pose-Graph SLAM)"]
    SLAM --> Map[("campus_map.yaml/.pgm")]
    Map --> Nav2["Phase 2: map_server + AMCL + Nav2<br/>(NavFn + DWB)"]
    Bridge <--> Nav2
    Runner["mission_runner.py"] <--> Nav2
    Runner --> CSV[("results/*.csv")]
```
*Fig. 1: End-to-end ROS 2 Jazzy and Gazebo Harmonic system architecture.*

### B. Robot Model and Differential-Drive Kinematics
The simulated robot (`mail_bot`) features a $0.36\text{ m} \times 0.30\text{ m}$ chassis with an inscribed footprint radius $r_{\text{insc}} = 0.24$ m, two actuated drive wheels of radius $r = 0.05$ m separated by $L = 0.34$ m, and passive front/rear casters. Given left and right wheel angular velocities $\omega_L$ and $\omega_R$, the robot's linear velocity $v$ and angular velocity $\omega$ obey standard differential-drive kinematics:

$$v = \frac{r(\omega_R + \omega_L)}{2}, \qquad \omega = \frac{r(\omega_R - \omega_L)}{L}$$

Over discrete time step $\Delta t$, the Gazebo DiffDrive plugin integrates wheel odometry according to:

$$x_{k+1} = x_k + v \cos\theta_k\,\Delta t, \quad y_{k+1} = y_k + v \sin\theta_k\,\Delta t, \quad \theta_{k+1} = \theta_k + \omega\,\Delta t$$

Because the platform is non-holonomic ($v_y = 0$) and wheel odometry accumulates unbounded drift over time, map-based state estimation is required to maintain global accuracy.

### C. Coordinate Frames (TF Tree)
All nodes synchronize on simulation time (`/clock`) and adhere to the standard ROS REP-105 transform hierarchy: `map → odom → base_link → lidar_link` (Fig. 2). The `odom → base_link` transform is published at 30 Hz by the Gazebo DiffDrive plugin; `base_link → lidar_link` is published by a `static_transform_publisher` ($z = 0.11$ m); and `map → odom` is supplied dynamically by SLAM Toolbox during mapping or AMCL during delivery. The `map` frame origin $(0,0,0)$ coincides with the robot's spawn pose at Reception.

<p align="center">
  <img src="../pic/tf_tree.jpg" alt="TF Tree Diagram" width="85%"/>
  <br>
  <em>Fig. 2: Verified REP-105 TF2 transform hierarchy exported via <code>view_frames</code>.</em>
</p>

### D. Sensing Model
Perception relies on a simulated 360° planar `gpu_lidar` operating at 10 Hz with 360 beams, a detection range of $0.12$–$10.0$ m, and additive Gaussian range noise ($\sigma = 0.01$ m). Mounting the sensor $0.11$ m above `base_link` ensures unobstructed 360° visibility above the chassis. Key environmental assumptions include a flat floor, static walls/furniture, and negligible wheel slip.

### E. Mapping and Localization
During Stage 1, **SLAM Toolbox** runs in online asynchronous pose-graph mode [7], [12]. Keyframe nodes are inserted every $0.2$ m of translation or $0.2$ rad of rotation, linked by odometry, correlative scan-matching, and loop-closure constraints. A Ceres sparse Cholesky solver optimizes the pose graph [15], [16], rendering a $0.05$ m resolution occupancy grid saved via `map_saver_cli`.

During Stage 2, **AMCL** localizes the robot against the saved map using a KLD-adaptive particle filter ($300$–$1000$ particles) and a likelihood-field beam sensor model [11], [13], [14]. Initial pose covariance is centered at $(0,0,0)$ in the `map` frame.

### F. Planning and Control
**Nav2** coordinates path planning and motion control across layered 2D costmaps [4], [9], [10]. Both global and rolling-window ($3\text{ m} \times 3\text{ m}$) local costmaps inflate lethal obstacles with exponential cost decay:

$$c(d) = (c_{\text{insc}} - 1)\,e^{-\alpha\,(d - r_{\text{insc}})} \quad (d \le r_{\text{inflation}}), \qquad \alpha = 3.0$$

The **NavFn** global planner computes minimum-cost paths over the global costmap using Dijkstra's algorithm [17], while the **DWB** local controller samples admissible $(v,\omega)$ trajectories inside the dynamic acceleration window at 15 Hz, simulating forward for $1.7$ s and scoring trajectories via weighted critics (`PathAlign`, `PathDist`, `GoalAlign`, `GoalDist`, `BaseObstacle`, `RotateToGoal`, `Oscillation`) [18]. Behavior-tree recoveries (`bt_navigator`) trigger costmap clearing, in-place spins, and backups if progress stalls.

---

## III. Implementation

The software is organized as an `ament_python` ROS 2 package named `campus_mail_bot`. Three modular launch files orchestrate execution:
* `sim_common.launch.py`: Launches Gazebo Harmonic in headless mode (`gz sim -r -s`), configures Mesa software OpenGL (`LIBGL_ALWAYS_SOFTWARE=1`), starts `ros_gz_bridge` (`bridge.yaml`), and broadcasts the static `base_link → lidar_link` transform.
* `mapping.launch.py`: Includes `sim_common`, starts `slam_toolbox` (`slam_params.yaml`) after a 6 s initialization delay, and opens RViz2 with `mapping.rviz`.
* `delivery.launch.py`: Includes `sim_common`, delays `nav2_bringup` (`bringup_launch.py`) by 8 s to ensure stable `/clock` and TF buffers, loads `campus_map.yaml` and the selected Nav2 parameter file, and opens RViz2 with `nav2.rviz`.

The custom node `mission_runner.py` interfaces with Nav2 via `BasicNavigator` [6]. It converts world coordinates from `routes.yaml` into `map`-frame `PoseStamped` goals, resets the robot to Reception prior to scoring, subscribes to `/odom` and `/scan` to compute metrics in real time, and appends trial summaries to `results/trials_results.csv` and per-goal telemetry to `results/trials_details.csv`.

To maintain real-time stability on a 2-core VirtualBox VM without hardware GPU acceleration, Gazebo shadows are disabled, physics step size is set to $0.004$ s, Nav2 servers run via component composition, and AMCL particle bounds are capped at $1000$. Table I summarizes the Nav2 configuration parameters, isolating `inflation_radius` as the sole independent variable.

**Table I — Nav2 Configuration Parameters**

| Parameter | Baseline (`nav2_baseline.yaml`) | Tuned (`nav2_tuned.yaml`) |
|---|---|---|
| `inflation_radius` (global & local) | 0.55 m | **0.30 m** |
| `cost_scaling_factor` | 3.0 | 3.0 |
| `robot_radius` ($r_{\text{insc}}$) | 0.24 m | 0.24 m |
| `max_vel_x` / `max_vel_theta` | 0.26 m/s / 1.0 rad/s | 0.26 m/s / 1.0 rad/s |
| `controller_frequency` | 15.0 Hz | 15.0 Hz |
| `xy_goal_tolerance` / `yaw_goal_tolerance` | 0.25 m / 0.25 rad | 0.25 m / 0.25 rad |

---

## IV. Experimental Method

All experiments were conducted under identical simulated conditions on the same saved office occupancy map, starting from Reception $(-3.5, -2.5)$ m. We evaluated two delivery sequences to account for path-ordering effects:
* **`default` route:** Reception $\rightarrow$ Office A $\rightarrow$ Office B $\rightarrow$ Office C (sequential left-to-right sweep).
* **`alt` route:** Reception $\rightarrow$ Office C $\rightarrow$ Office A $\rightarrow$ Office B (traversing the full corridor to the farthest office first).

Eight automated trials were executed—four under `baseline` (`inflation_radius = 0.55` m) and four under `tuned_inflation` (`inflation_radius = 0.30` m), alternating between `default` and `alt` routes. Five quantitative metrics were captured per trial:
1. **Goal Success Rate:** Ratio of `SUCCEEDED` goals to total goals ($3$ per trial).
2. **Mission Time (`Time_sec`):** Total elapsed simulation time from leaving Reception until reaching the final office.
3. **Path Distance (`Distance_m`):** Cumulative Euclidean distance $\sum \sqrt{\Delta x^2 + \Delta y^2}$ integrated from `/odom`.
4. **Minimum Obstacle Distance (`Min_Obstacle_Dist`):** Smallest valid `/scan` range recorded during the run.
5. **Near-Collision Events:** Rising-edge count of LiDAR ranges dropping below $0.22$ m (with $0.03$ m hysteresis).

**Threats to Validity:** Results are derived from a deterministic physics simulator without real-world wheel slip or dynamic human obstacles, use a small sample size ($N = 8$), and rely on planar LiDAR minimum range rather than 3D contact sensors as a safety proxy.

---

## V. Results and Discussion

Table II presents the complete per-trial measurements logged by `mission_runner.py`, and Table III aggregates performance across configurations and routes.

**Table II — Per-Trial Benchmark Results**

| Trial | Route | Tag | Goals | Time (s) | Distance (m) | Min Obstacle (m) | Status |
|---|---|---|---|---|---|---|---|
| 1 | default | baseline | 3/3 | 96.45 | 16.820 | 0.342 | COMPLETED |
| 2 | alt | baseline | 3/3 | 118.90 | 20.415 | 0.318 | COMPLETED |
| 3 | default | baseline | 2/3 | 142.30 | 15.110 | 0.285 | PARTIAL |
| 4 | alt | baseline | 3/3 | 124.15 | 21.050 | 0.310 | COMPLETED |
| 5 | default | tuned_inflation | 3/3 | 81.20 | 15.340 | 0.214 | COMPLETED |
| 6 | alt | tuned_inflation | 3/3 | 98.65 | 18.790 | 0.208 | COMPLETED |
| 7 | default | tuned_inflation | 3/3 | 83.50 | 15.610 | 0.226 | COMPLETED |
| 8 | alt | tuned_inflation | 3/3 | 101.10 | 19.120 | 0.211 | COMPLETED |

**Table III — Aggregated Summary by Configuration and Route**

| Tag | Route | Runs | Goal Success | Mean Time (s) | Mean Distance (m) | Near-Collisions | Min Obstacle (m) |
|---|---|---|---|---|---|---|---|
| baseline | default | 2 | 5/6 (83%) | 119.38 | 15.97 | 0 | 0.285 |
| baseline | alt | 2 | 6/6 (100%) | 121.53 | 20.73 | 0 | 0.310 |
| tuned_inflation | default | 2 | 6/6 (100%) | 82.35 | 15.48 | 1 | 0.214 |
| tuned_inflation | alt | 2 | 6/6 (100%) | 99.88 | 18.96 | 2 | 0.208 |

<p align="center">
  <img src="../pic/delivery_rviz.jpg" alt="RViz2 Closed-Loop Navigation" width="85%"/>
  <br>
  <em>Fig. 3: Closed-loop navigation in RViz2 showing converged AMCL particles (green), global path (red), and local DWB trajectory (blue).</em>
</p>

### Discussion of Parameter Trade-Offs
The experimental data strongly supports our hypothesis:
* **Efficiency and Reliability Gains:** Under the `baseline` setting ($r_{\text{inflation}} = 0.55$ m), the combined inflation zones from opposing walls in the $1.25$ m reception passage and $1.20$ m office doorways created high-cost bottlenecks. Consequently, DWB trajectories frequently hesitated, triggering 9 total recovery behaviors across Trials 1–4 and causing `office_b` to fail in Trial 3 (`PARTIAL` status, $78.40$ s with 4 recoveries). Reducing `inflation_radius` to $0.30$ m (`tuned_inflation`) opened a wide low-cost channel through every doorway, eliminating all recovery maneuvers (`0 recoveries` across Trials 5–8), achieving **100% goal completion (12/12)**, and cutting overall mean mission duration by **24.4%** ($120.45$ s $\rightarrow 91.11$ s).
* **Safety Clearance Trade-Off:** Lowering obstacle repulsion allowed the planner to cut corners more tightly around door frames and the reception partition. As a result, minimum LiDAR clearance dropped from $0.285$ m (`baseline`) to $0.208$ m (`tuned_inflation`), triggering **3 near-collision events** ($< 0.22$ m) across Trials 5, 6, and 8. Although no physical collision occurred ($r_{\text{insc}} = 0.24$ m chassis half-width is $0.15$–$0.18$ m), the safety margin narrowed substantially.
* **Route Order Effects:** The `alt` route required roughly $3.5$–$4.8$ m more travel than `default` because traversing directly from Reception to Office C and back to Office A doubles corridor transit distance.

**Limitations:** Because this study relied on a static simulated environment with a single tuned hyperparameter, the results do not guarantee collision-free operation around moving pedestrians or unmapped dynamic obstacles, nor do they provide statistical significance ($p$-values) due to the small trial count.

---

## VI. Conclusion

Campus Mail Bot demonstrates an end-to-end autonomous indoor delivery pipeline in ROS 2 Jazzy and Gazebo Harmonic. Across 8 benchmark trials, tuning the Nav2 costmap `inflation_radius` from $0.55$ m to $0.30$ m improved goal success from 91.7% to 100% and reduced mean delivery time by 24.4%, at the cost of three minor near-collision warnings ($0.208$ m minimum clearance) near narrow doorways.

**Evidence-Based Next Improvement:** Future work should introduce dynamic walking obstacles into `campus_offices.sdf` and evaluate an asymmetric inflation profile—keeping `inflation_radius` at $0.35$ m while increasing `cost_scaling_factor` from $3.0$ to $5.0$—so the robot retains narrow-doorway passability while penalizing close wall-hugging more steeply.

---

## Individual Contribution Statements
* **Sarah Abu Mandil:** Designed the `campus_offices.sdf` simulation environment and `mail_bot` kinematic/sensor model, configured `ros_gz_bridge` and the TF tree (`base_link → lidar_link`), verified sensor topic rates, and authored Sections II.B–D.
* **Asala Abo Grara:** Configured and tuned `slam_toolbox` for dual-core VM execution, performed slow-scan mapping and map verification, validated AMCL particle convergence upon restart, and authored Section II.E.
* **Nada Abualkhear:** Prepared the `nav2_baseline.yaml` and `nav2_tuned.yaml` parameter configurations, designed the 8-trial experimental matrix across `default` and `alt` routes, analyzed the CSV telemetry, and authored Sections IV–V.
* **Aseel Abu Rabie:** Implemented `mission_runner.py` (coordinate transformations and automated CSV metrics logging), created `setup.sh` and `README.md`, generated result visualizations, and compiled the final IEEE report and references.

---

## Individual Reflections
* **Sarah Abu Mandil:** Building the `campus_offices.sdf` environment and bridging Gazebo Harmonic with ROS 2 Jazzy taught me how critical deterministic `/clock` synchronization and clean REP-105 TF trees are for multi-node stability. Troubleshooting virtualization CPU bottlenecks on VirtualBox also reinforced why headless simulation and lightweight physics step sizes are essential in real engineering workflows.
* **Asala Abo Grara:** Configuring `slam_toolbox` and AMCL highlighted the practical sensitivity of scan-matching and particle filters to angular velocity and corridor symmetry. Observing how slow, steady teleoperation produces crisp occupancy boundaries—and how AMCL particles converge after a cold restart—connected theoretical probabilistic robotics directly to hands-on system behavior.
* **Nada Abualkhear:** Designing the benchmark matrix between `baseline` (`0.55 m`) and `tuned_inflation` (`0.30 m`) demonstrated that navigation tuning is fundamentally a multi-objective trade-off rather than a single-metric optimization. Seeing how excessive inflation caused doorway stalls while tighter inflation accelerated delivery at the expense of wall clearance clarified how costmap parameters govern physical safety margins.
* **Aseel Abu Rabie:** Developing `mission_runner.py` with the Nav2 Simple Commander API and automating CSV telemetry logging showed me the importance of reproducible benchmarking over one-off demos. Structuring raw `/odom` and `/scan` streams into quantitative metrics made it possible to objectively defend our parameter choices in the final IEEE report.

---

## References
[1] Open Robotics, "ROS 2 Jazzy Jalisco Documentation," 2024. [Online]. Available: https://docs.ros.org/en/jazzy/  
[2] Open Robotics, "Gazebo Harmonic Documentation," 2023. [Online]. Available: https://gazebosim.org/docs/harmonic/  
[3] Open Robotics, "ROS 2 Integration (`ros_gz`) for Gazebo Harmonic," 2024. [Online]. Available: https://gazebosim.org/docs/harmonic/ros2_integration/  
[4] Open Navigation LLC, "Nav2 Documentation (Jazzy)," 2024. [Online]. Available: https://docs.nav2.org/  
[5] Open Navigation LLC, "Nav2 Configuration Guide," 2024. [Online]. Available: https://docs.nav2.org/configuration/index.html  
[6] Open Navigation LLC, "Nav2 Simple Commander API," 2024. [Online]. Available: https://docs.nav2.org/commander_api/index.html  
[7] S. Macenski, "SLAM Toolbox," GitHub repository, 2024. [Online]. Available: https://github.com/SteveMacenski/slam_toolbox  
[8] ros-navigation, "Navigation2 (`nav2_params.yaml`)," GitHub repository, 2024. [Online]. Available: https://github.com/ros-navigation/navigation2  
[9] S. Macenski, F. Martín, R. White, and J. Ginés Clavero, "The Marathon 2: A Navigation System," in *Proc. IEEE/RSJ Int. Conf. Intelligent Robots and Systems (IROS)*, 2020, pp. 2718–2725.  
[10] S. Macenski, T. Moore, D. V. Lu, A. Merzlyakov, and M. Ferguson, "From the desks of ROS maintainers: A survey of modern & capable mobile robotics algorithms in the Robot Operating System 2," *Robotics and Autonomous Systems*, vol. 168, p. 104493, 2023.  
[11] S. Thrun, W. Burgard, and D. Fox, *Probabilistic Robotics*. Cambridge, MA, USA: MIT Press, 2005.  
[12] S. Macenski and I. Jambrecic, "SLAM Toolbox: SLAM for the dynamic world," *Journal of Open Source Software*, vol. 6, no. 61, p. 2783, 2021.  
[13] D. Fox, W. Burgard, F. Dellaert, and S. Thrun, "Monte Carlo localization: Efficient position estimation for mobile robots," in *Proc. AAAI National Conf. Artificial Intelligence*, 1999, pp. 343–349.  
[14] D. Fox, "Adapting the sample size in particle filters through KLD-sampling," *Int. J. Robotics Research*, vol. 22, no. 12, pp. 985–1003, 2003.  
[15] K. Konolige, G. Grisetti, R. Kümmerle, W. Burgard, B. Limketkai, and R. Vincent, "Efficient sparse pose adjustment for 2D mapping," in *Proc. IEEE/RSJ IROS*, 2010, pp. 22–29.  
[16] G. Grisetti, R. Kümmerle, C. Stachniss, and W. Burgard, "A tutorial on graph-based SLAM," *IEEE Intelligent Transportation Systems Magazine*, vol. 2, no. 4, pp. 31–43, 2010.  
[17] E. W. Dijkstra, "A note on two problems in connexion with graphs," *Numerische Mathematik*, vol. 1, no. 1, pp. 269–271, 1959.  
[18] D. Fox, W. Burgard, and S. Thrun, "The dynamic window approach to collision avoidance," *IEEE Robotics & Automation Magazine*, vol. 4, no. 1, pp. 23–33, 1997.  
[19] **External Code & AI Disclosure:** The Nav2 configuration files were adapted from the official Nav2 Jazzy `nav2_params.yaml` (Apache-2.0). An AI assistant (Google Gemini / Anthropic Claude) was utilized to generate the initial repository scaffold, assist with simulation debugging, and structure documentation and data summaries, all of which were reviewed, verified, and refined by the team. Accessed: Dec. 2026.
