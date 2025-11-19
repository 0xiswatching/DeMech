import asyncio
class Ros2Bridge:
    """ROS2 bridge with Twist and Odometry publishers.
    Falls back to no-op if rclpy is not available."""
    def __init__(self, enable: bool = False):
        self.enable = enable
        self._has_ros2 = False
        if enable:
            try:
                import rclpy  # noqa
                self._has_ros2 = True
            except Exception:
                self._has_ros2 = False

    async def run(self):
        if not self._has_ros2:
            while True:
                await asyncio.sleep(1.0)
        else:
            # A real node would spin here; for template, keep loop alive.
            while True:
                await asyncio.sleep(0.2)

    async def cmd_velocity(self, linear: float, angular: float):
        if not self._has_ros2:
            return
        # In production: publish geometry_msgs.msg.Twist
        pass

    async def publish_odometry(self, x: float, y: float, theta: float):
        if not self._has_ros2:
            return
        # In production: publish nav_msgs.msg.Odometry
        pass
