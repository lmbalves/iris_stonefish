"""IRIS over the aircraft wreck, headless (no window, no GPU).

Same scene and control stack as iris_wreck.launch.py, but console mode (which rejects
the vision sensors in iris_full.scn). plot_path adds a live XY track and depth plot;
pass use_plot:=false for a console-only run.
"""
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    use_plot = LaunchConfiguration('use_plot')

    return LaunchDescription([
        DeclareLaunchArgument('use_plot', default_value='true',
                              description='Start plot_path at all'),
        DeclareLaunchArgument('plot_window', default_value='true',
                              description="plot_path's own windows; false records and saves only"),
        DeclareLaunchArgument('save_file', default_value='robot_path_data.npz',
                              description='Where plot_path writes the track ([], empty = never)'),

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

        Node(
            package='iris_control',
            executable='plot_path.py',
            name='plot_path',
            output='screen',
            condition=IfCondition(use_plot),
            parameters=[{
                'plot': LaunchConfiguration('plot_window'),
                'save_file': LaunchConfiguration('save_file'),
            }],
        ),
    ])
