"""IRIS over the sunken aircraft wreck, graphical simulator, range-only estimator.

Same world as iris_wreck.launch.py, but the pilot is driven by tag_range_estimator:
the USBL gives ranges only (bearing ignored) and the full 3D tag position, depth
included, is solved from them. The pinger depth is not given to the estimator.
plot_path shows the track, the depth and the estimated tag next to the true one; pass
use_plot:=false to leave it out.
"""
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription, DeclareLaunchArgument
from launch.conditions import IfCondition, UnlessCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare

# True pinger position (NED), only drawn by plot_path as a reference, never given to the
# estimator. Keep in step with scenarios/iris_wreck.scn if the pinger moves.
PINGER_NED = [-20.956, -5.123, 23.246]


def generate_launch_description():
    use_estimator = LaunchConfiguration('use_estimator')
    radius = LaunchConfiguration('radius')

    return LaunchDescription([
        DeclareLaunchArgument('use_estimator', default_value='true',
                              description='true: range-only estimator + estimated_acoustic_pilot'),
        DeclareLaunchArgument('radius', default_value='3.0',
                              description='Orbit radius around the tag [m]'),
        DeclareLaunchArgument('use_plot', default_value='true',
                              description='Start plot_path (track, depth and estimated tag)'),
        DeclareLaunchArgument('save_file', default_value='robot_path_data.npz',
                              description='Where plot_path writes the track (overwritten)'),

        IncludeLaunchDescription(
            PythonLaunchDescriptionSource([
                PathJoinSubstitution([
                    FindPackageShare('stonefish_ros2'),
                    'launch',
                    'stonefish_simulator.launch.py'
                ])
            ]),
            launch_arguments={
                'simulation_data': PathJoinSubstitution([FindPackageShare('iris_stonefish'), 'data']),
                'scenario_desc': PathJoinSubstitution([FindPackageShare('iris_stonefish'), 'scenarios', 'iris_wreck.scn']),
                'simulation_rate': '100.0',
                'window_res_x': '1280',
                'window_res_y': '800',
                'rendering_quality': 'high',
            }.items()
        ),

        ###################################################################
        # Control: estimator path                                         #
        ###################################################################
        Node(
            package='iris_control',
            executable='tag_range_estimator',
            name='tag_range_estimator',
            output='screen',
            condition=IfCondition(use_estimator),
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
            condition=IfCondition(use_estimator),
            parameters=[{'radius': radius}]
        ),

        ###################################################################
        # Control: original path (USBL vector)                            #
        ###################################################################
        Node(
            package='iris_control',
            executable='acoustic_pilot',
            name='acoustic_pilot',
            output='screen',
            condition=UnlessCondition(use_estimator),
            parameters=[{'radius': radius}]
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
                'save_file': LaunchConfiguration('save_file'),
                'tag_true': PINGER_NED,
            }]
        ),
    ])
