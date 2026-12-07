"""IRIS over the sunken aircraft wreck, graphical simulator.

Same control stack as iris_acoustic_full.launch.py, but the world is iris_wreck.scn:
100 x 100 m of seabed with a broken airliner and the black-box pinger as the tag.
"""
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    return LaunchDescription([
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

        Node(
            package='iris_control',
            executable='acoustic_pilot',
            name='acoustic_pilot',
            output='screen',
        ),

        Node(
            package='iris_control',
            executable='thrust_setpoints_pub',
            name='thrust_setpoints_pub',
            output='screen',
        ),
    ])
