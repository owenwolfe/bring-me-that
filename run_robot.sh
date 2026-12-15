#!/usr/bin/env bash
set -e

repo_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
arm=true
for arg in "$@"; do
    case "$arg" in
        -h|--help) exec /usr/bin/python3 "$repo_dir/launch_robot.py" "$@" ;;
        --vision-only) arm=false ;;
    esac
done

source "${BMT_ROS_SETUP:-/opt/ros/humble/setup.bash}"
if "$arm"; then
    source "${BMT_ARM_SETUP:-$HOME/colcon_ws/install/setup.bash}"
fi
export ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-30}"
export RMW_IMPLEMENTATION="${RMW_IMPLEMENTATION:-rmw_fastrtps_cpp}"
export ROS_LOCALHOST_ONLY="${ROS_LOCALHOST_ONLY:-0}"
export PYTHONNOUSERSITE=1

exec /usr/bin/python3 -u "$repo_dir/launch_robot.py" "$@"
