"""IRIS over the aircraft wreck, headless (no 3D window, no GPU), range-only estimator.

Same control stack as iris_wreck_estimated.launch.py: the USBL gives ranges only (bearing
ignored) and tag_range_estimator solves the full 3D tag position from them. The pinger depth
is not given to the estimator. plot_path shows the track, the depth and the estimated tag
next to the true one; pass plot_window:=false to only record, use_plot:=false to skip it.
"""
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare

# True pinger position (NED), only drawn by plot_path as a reference, never given to the
# estimator. Keep in step with scenarios/iris_wreck_nogpu.scn if the pinger moves.
PINGER_NED = [-20.956, -5.123, 23.246]


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('radius', default_value='3.0',
                              description='Orbit radius around the tag [m]'),
        DeclareLaunchArgument('use_plot', default_value='true',
                              description='Start plot_path (track, depth and estimated tag)'),
        DeclareLaunchArgument('plot_window', default_value='true',
                              description="plot_path's own windows; false records and saves only"),
        DeclareLaunchArgument('save_file', default_value='robot_path_data.npz',
                              description='Where plot_path writes the track (overwritten)'),

        IncludeLaunchDescription(
            PythonLaunchDescriptionSource([
                PathJoinSubstitution([
                    FindPackageShare('stonefish_ros2'),
                    'launch',
                    'stonefish_simulator_nogpu.launch.py'
                ])
            ]),
            launch_arguments={
                'simulation_data': PathJoinSubstitution([FindPackageShare('iris_stonefish'), 'data']),
                'scenario_desc': PathJoinSubstitution([FindPackageShare('iris_stonefish'), 'scenarios', 'iris_wreck_nogpu.scn']),
                'simulation_rate': '100.0',
            }.items()
        ),

        Node(
            package='iris_control',
            executable='tag_range_estimator',
            name='tag_range_estimator',
            output='screen',
            parameters=[{
                'range_sigma': 0.1,
                'window': 40,
                'min_pings': 12,
                'converged_std': 0.3,
            }]
        ),
        Node(
            package='iris_control',
            executable='estimated_acoustic_pilot',
            name='estimated_acoustic_pilot',
            output='screen',
            parameters=[{'radius': LaunchConfiguration('radius')}]
        ),
        Node(
            package='iris_control',
            executable='thrust_setpoints_pub',
            name='thrust_setpoints_pub',
            output='screen'
        ),

        Node(
            package='iris_control',
            executable='plot_path.py',
            name='plot_path',
            output='screen',
            condition=IfCondition(LaunchConfiguration('use_plot')),
            parameters=[{
                'plot': LaunchConfiguration('plot_window'),
                'save_file': LaunchConfiguration('save_file'),
                'tag_true': PINGER_NED,
            }]
        ),
    ])
