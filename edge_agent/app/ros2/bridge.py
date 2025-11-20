
"""
ROS2 bridge for the DeMech edge agent.

The design is conservative: if ROS2 is not installed or cannot be
imported, the bridge falls back to a no-op implementation so the rest
of the system can still be exercised in simulation.

When ROS2 is available, the bridge:

- Subscribes to /cmd_vel (geometry_msgs/Twist) for velocity commands.
- Publishes to /odom (nav_msgs/Odometry) as a very small dead-reckoning
  model based on the commanded velocities.
"""

from __future__ import annotations

import asyncio
import math
import time
from dataclasses import dataclass
from typing import Optional


@dataclass
class Ros2Config:
    enable: bool = False
    frame_id: str = "odom"
    base_link: str = "base_link"
    max_linear: float = 1.0
    max_angular: float = 1.0


class Ros2Bridge:
    def __init__(
        self,
        enable: bool = False,
        frame_id: str = "odom",
        base_link: str = "base_link",
        max_linear: float = 1.0,
        max_angular: float = 1.0,
    ) -> None:
        self.cfg = Ros2Config(
            enable=enable,
            frame_id=frame_id,
            base_link=base_link,
            max_linear=max_linear,
            max_angular=max_angular,
        )
        self._has_ros2 = False
        self._lin = 0.0
        self._ang = 0.0
        self._last_update = time.time()
        self._node = None  # type: ignore[assignment]

        if self.cfg.enable:
            try:
                # Lazy imports so CI and non-ROS environments still work.
                import rclpy
                from rclpy.node import Node
                from geometry_msgs.msg import Twist
                from nav_msgs.msg import Odometry
                from std_msgs.msg import Header

                self._rclpy = rclpy
                self._Node = Node
                self._Twist = Twist
                self._Odometry = Odometry
                self._Header = Header
                self._has_ros2 = True
            except Exception:
                # Running without ROS2 is valid for simulation or CI.
                self._has_ros2 = False

    async def run(self) -> None:
        """
        Main loop for the bridge.

        In non-ROS2 environments this simply sleeps so the task never
        exits. When ROS2 is enabled, this spins a small node that wires
        up the cmd_vel subscriber and odom publisher.
        """
        if not self._has_ros2:
            while True:
                await asyncio.sleep(1.0)
            # Unreachable, but keeps type checkers happy.
        else:
            rclpy = self._rclpy
            Node = self._Node
            Twist = self._Twist
            Odometry = self._Odometry
            Header = self._Header
            cfg = self.cfg

            class BridgeNode(Node):
                def __init__(self, outer: "Ros2Bridge") -> None:
                    super().__init__("demech_bridge")
                    self._outer = outer
                    self.declare_parameter("max_linear", cfg.max_linear)
                    self.declare_parameter("max_angular", cfg.max_angular)
                    self._sub = self.create_subscription(
                        Twist, "/cmd_vel", self.on_cmd, 10
                    )
                    self._pub = self.create_publisher(Odometry, "/odom", 10)
                    self._x = 0.0
                    self._y = 0.0
                    self._theta = 0.0
                    self._last = time.time()

                def on_cmd(self, msg: Twist) -> None:
                    max_l = float(self.get_parameter("max_linear").value)
                    max_a = float(self.get_parameter("max_angular").value)
                    lin = max(-max_l, min(max_l, msg.linear.x))
                    ang = max(-max_a, min(max_a, msg.angular.z))
                    self._outer._lin = lin
                    self._outer._ang = ang

                def tick(self) -> None:
                    now = time.time()
                    dt = now - self._last
                    self._last = now
                    lin = self._outer._lin
                    ang = self._outer._ang
                    self._theta += ang * dt
                    self._x += lin * math.cos(self._theta) * dt
                    self._y += lin * math.sin(self._theta) * dt

                    odom = Odometry()
                    odom.header = Header()
                    odom.header.stamp = self.get_clock().now().to_msg()
                    odom.header.frame_id = cfg.frame_id
                    odom.child_frame_id = cfg.base_link
                    odom.pose.pose.position.x = self._x
                    odom.pose.pose.position.y = self._y
                    odom.twist.twist.linear.x = lin
                    odom.twist.twist.angular.z = ang
                    self._pub.publish(odom)

            rclpy.init(args=None)
            node = BridgeNode(self)
            self._node = node

            try:
                while rclpy.ok():
                    rclpy.spin_once(node, timeout_sec=0.1)
                    node.tick()
                    await asyncio.sleep(0.1)
            finally:
                node.destroy_node()
                rclpy.shutdown()

    async def cmd_velocity(self, linear: float, angular: float) -> None:
        """
        Update the commanded velocity.

        Even in no-ROS2 mode this updates the internal state so tests and
        higher layers can still reason about motion.
        """
        max_l = self.cfg.max_linear
        max_a = self.cfg.max_angular
        self._lin = max(-max_l, min(max_l, float(linear)))
        self._ang = max(-max_a, min(max_a, float(angular)))
        self._last_update = time.time()

    async def publish_odometry(self, x: float, y: float, theta: float) -> None:
        """
        In ROS2 mode this method simply updates the internal state and
        lets the tick loop publish a consistent odometry stream. In
        no-ROS2 mode it becomes a structured no-op.
        """
        self._last_update = time.time()
        # The simplified model does not need explicit external calls here.
        # The tick loop uses the commanded velocities to integrate pose.
        return None
