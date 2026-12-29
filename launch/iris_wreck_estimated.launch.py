"""IRIS over the sunken aircraft wreck, graphical simulator, range-only estimator.

Same world as iris_wreck.launch.py, but the pilot is driven by tag_range_estimator:
the USBL gives ranges only (bearing ignored) and the full 3D tag position, depth
included, is solved from them. The pinger depth is not given to the estimator.
"""
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription, DeclareLaunchArgument
from launch.conditions import IfCondition, UnlessCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    use_estimator = LaunchConfiguration('use_estimator')
    radius = LaunchConfiguration('radius')

    return LaunchDescription([
        DeclareLaunchArgument('use_estimator', default_value='true',
                              description='true: range-only estimator + estimated_acoustic_pilot'),
        DeclareLaunchArgument('radius', default_value='3.0',
                              description='Orbit radius around the tag [m]'),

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
    ])
