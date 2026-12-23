# Campus Mail Bot :  Quick Execution Guide 4 (Ubuntu 24.04 VirtualBox) 

> **Rule for every new terminal (`Ctrl+Shift+T`):**
> ```bash
> cd ~/campus_mail_bot && source /opt/ros/jazzy/setup.bash && source install/setup.bash
> ```

---

## 0. Clean Up & Setup (Run Once)
```bash
# Kill any stale simulation processes
pkill -f "gz sim"; pkill -f ros2; pkill -f rviz2 || true

# Generate workspace, install dependencies, and build
bash create_campus_mail_bot.sh
cd ~/campus_mail_bot
chmod +x setup.sh scripts/*.sh tools/*.py
./setup.sh
```

---

## 1. Phase 1 : Slow Scan Mapping ( open 3 Terminals)

* **Terminal 1** (Gazebo headless + SLAM Toolbox + RViz2):
  ```bash
  ros2 launch campus_mail_bot mapping.launch.py
  ```
* **Terminal 2** (Teleop — press `z` 3x to slow down, drive through corridor & offices A, B, C):
  ```bash
  ros2 run teleop_twist_keyboard teleop_twist_keyboard
  ```
* **Terminal 3** (Save map once walls & doors look clean in RViz2):
  ```bash
  ./scripts/save_map.sh
  ```
*(Take an RViz screenshot for `docs/evidence/`, then press `Ctrl+C` in T1 and T2).*

---

## 2. Phase 2 :  Autonomous Delivery Benchmark (2 Terminals)

### A. Baseline Trials (`inflation_radius: 0.55`)
* **Terminal 1** (Wait ~60s until map & green AMCL particles appear in RViz2):
  ```bash
  ros2 launch campus_mail_bot delivery.launch.py params_file:=nav2_baseline.yaml
  ```
* **Terminal 2** (Run sequentially /;  wait for `RESULT` after each):
  ```bash
  ros2 run campus_mail_bot mission_runner --route default --trial 1 --tag baseline
  ros2 run campus_mail_bot mission_runner --route alt --trial 2 --tag baseline
  ros2 run campus_mail_bot mission_runner --route default --trial 3 --tag baseline
  ros2 run campus_mail_bot mission_runner --route alt --trial 4 --tag baseline
  ```
*(Take an RViz screenshot showing global/local paths during a run, then `Ctrl+C` in T1).*

### B. Tuned Trials (`inflation_radius: 0.30`)
* **Terminal 1** (Restart with tuned config, wait ~60s):
  ```bash
  ros2 launch campus_mail_bot delivery.launch.py params_file:=nav2_tuned.yaml
  ```
* **Terminal 2** (Run sequentially):
  ```bash
  ros2 run campus_mail_bot mission_runner --route default --trial 5 --tag tuned_inflation
  ros2 run campus_mail_bot mission_runner --route alt --trial 6 --tag tuned_inflation
  ros2 run campus_mail_bot mission_runner --route default --trial 7 --tag tuned_inflation
  ros2 run campus_mail_bot mission_runner --route alt --trial 8 --tag tuned_inflation
  ```

---

## 3. Export Evidence & Results Summary (While T1 is still running)
```bash
# Export TF tree PDF and topic rates to docs/evidence/
./scripts/export_tf_tree.sh

# Generate Markdown summary table for the IEEE report
python3 tools/summarize_results.py > results/summary.md
cat results/summary.md
```
