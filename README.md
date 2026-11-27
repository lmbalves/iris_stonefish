IRIS AUV Stonefish Simulation Package (ROS 2)

Instructions

<<<<<<< HEAD
Tested on Ubuntu 26.04 with ROS 2 Lyrical Luth and Stonefish 1.6.
=======
Tested on Ubuntu 26.04 with ROS 2 Lyrical Luth and Stonefish 1.6.1. The `master` branch holds this ROS 2 line; the ROS 1 setup is kept on the `ros1` branch (tag `ros1-final`), unsupported. Ubuntu 24.04 / ROS 2 Jazzy is no longer supported.
>>>>>>> 344fd07 (README: Lyrical only; document the ROS 1 archive)

1) Install ROS 2 Lyrical (https://docs.ros.org/en/lyrical/Installation/Ubuntu-Install-Debs.html), including `ros-dev-tools`.

2) Clone the Stonefish fork outside your ROS workspace, then build and install it:

       sudo apt install build-essential cmake git libglm-dev libsdl2-dev libfreetype-dev libopengl-dev
       git clone https://github.com/lmbalves/stonefish.git
       cd stonefish && mkdir build && cd build
       cmake -DCMAKE_BUILD_TYPE=Release .. && make -j$(nproc)
       sudo make install && sudo ldconfig

    The Stonefish library and stonefish_ros2 must be the same version (currently 1.6.1).

    The fork is upstream Stonefish 1.6 (https://github.com/patrykcieslak/stonefish) plus a fix for the ocean surface shaders failing to link (`unresolved reference to function ShadingModel`) on some drivers, e.g. NVIDIA, and a fix that lets it compile with GCC 15 (Ubuntu 26.04).

3) Create a workspace and clone the repositories into `src/`:

       mkdir -p ~/iris_ws/src && cd ~/iris_ws/src
       git clone https://github.com/lmbalves/stonefish_ros2.git
       git clone https://github.com/lmbalves/iris_stonefish.git
       git clone https://github.com/lmbalves/iris_control.git

    The stonefish_ros2 fork is upstream 1.6 (https://github.com/patrykcieslak/stonefish_ros2) plus a compile fix for the event camera publisher, a resolvable PCL rosdep key, and the port to Lyrical: `ament_target_dependencies` (removed in Lyrical) is replaced by `target_link_libraries`, and `rclcpp::get_logging_directory()` is now `rclcpp::get_log_directory()`.

    iris_control likewise replaces `ament_target_dependencies` and uses the new tf2 `.hpp` headers.

4) Build the workspace (from `~/iris_ws`)

       source /opt/ros/lyrical/setup.bash
       rosdep install --from-paths src --ignore-src -y
       colcon build --symlink-install --cmake-args -DCMAKE_BUILD_TYPE=Release

To launch the simulation

    source install/setup.bash
    ros2 launch iris_stonefish iris_acoustic_full.launch.py

Headless (no window, no GPU needed), e.g. for control tests or scripted runs:

    ros2 launch iris_stonefish iris_acoustic_full_nogpu.launch.py

This uses `scenarios/iris_tank2_nogpu.scn` / `iris_full_nogpu.scn`, a copy of the vehicle without the cameras (Stonefish console mode rejects vision sensors). Keep `iris_full_nogpu.scn` in sync with `iris_full.scn` when editing the vehicle.

To check the mass model after editing the vehicle (CG, CB, inertia and the placement of every part, as Stonefish builds them):

    ros2 run iris_stonefish iris_mass_properties $(ros2 pkg prefix iris_stonefish)/share/iris_stonefish/data/ <scenario.scn> 40

The scenario must use plain include paths (`$(find ...)` is resolved by stonefish_ros2, not by this tool), and the data path needs the trailing slash. The vehicle trims level when CG and CB coincide in x and y.

Notes

- Body frame is NED with +x at the bow. The meshes in `data/iris` are authored with the bow at -x, so every mesh part in `iris_full.scn` carries a yaw of pi in its `compound_transform`; primitive parts (hull box, foam floats), sensors and actuators are placed directly in the bow=+x frame. Thruster positions and axes in the scenario must match the allocation matrix in `iris_control/src/thrust_setpoints_pub.cpp`. Stonefish composes `origin` and `compound_transform`, so a part needs its position mirrored *or* a yaw of pi, never both.
- Stonefish 1.6 loads meshes with rapidobj, which fails on `mtllib`/`usemtl` references to missing `.mtl` files. Those lines are commented out in `data/` meshes; do the same for any new OBJ exported without its material file.
- The legacy ROS 1 launch files (`*.launch`) are kept for reference only. The complete ROS 1 setup (catkin, `stonefish_ros`, Ubuntu 20.04, Stonefish 1.3) is on the `ros1` branch, tag `ros1-final`; it is unsupported.
