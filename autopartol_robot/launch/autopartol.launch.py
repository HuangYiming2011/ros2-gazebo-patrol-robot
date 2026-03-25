import launch
import launch_ros
from ament_index_python.packages import get_package_share_directory

def generate_launch_description():
    autopartol_robot_path = get_package_share_directory('autopartol_robot')
    default_partol_config = autopartol_robot_path + "/config/partol_config.yaml"
    action_patrol_node = launch_ros.actions.Node(
        package='autopartol_robot',
        executable='patrol_node',
        output='screen',
        parameters=[default_partol_config]
    )
    action_speaker_node = launch_ros.actions.Node(
        package='autopartol_robot',
        executable='speaker',
        output='screen',
    )
    return launch.LaunchDescription([
        action_patrol_node,
        action_speaker_node,
    ])
