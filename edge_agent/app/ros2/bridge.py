import asyncio, math, time
class Ros2Bridge:
    def __init__(self, enable=False, frame_id='odom', base_link='base_link', max_linear=1.0, max_angular=1.0):
        self.enable=enable; self.frame_id=frame_id; self.base_link=base_link; self.max_linear=max_linear; self.max_angular=max_angular; self._has_ros2=False; self._last=(0.0,0.0,time.time())
        if enable:
            try:
                import rclpy; from rclpy.node import Node; from geometry_msgs.msg import Twist; from nav_msgs.msg import Odometry; from std_msgs.msg import Header
                self.rclpy=rclpy; self.Node=Node; self.Twist=Twist; self.Odometry=Odometry; self.Header=Header; self._has_ros2=True
            except Exception: self._has_ros2=False
    async def run(self):
        if not self._has_ros2:
            while True: await asyncio.sleep(1.0)
        else:
            rclpy=self.rclpy; Node=self.Node; Twist=self.Twist; Odometry=self.Odometry; Header=self.Header
            class Bridge(Node):
                def __init__(self, outer):
                    super().__init__('demech_bridge'); self.o=outer
                    self.declare_parameter('max_linear', outer.max_linear); self.declare_parameter('max_angular', outer.max_angular)
                    self.sub=self.create_subscription(Twist,'cmd_vel',self.on_cmd,10); self.pub=self.create_publisher(Odometry,'odom',10)
                    self.x=0.0; self.y=0.0; self.th=0.0; self.last=time.time(); self.timer=self.create_timer(0.1,self.tick)
                def on_cmd(self,msg:Twist):
                    ml=self.get_parameter('max_linear').value; ma=self.get_parameter('max_angular').value
                    lin=max(-ml, min(ml, msg.linear.x)); ang=max(-ma, min(ma, msg.angular.z)); self.o._last=(lin,ang,time.time())
                def tick(self):
                    now=time.time(); dt=now-self.last; self.last=now; lin,ang,_=self.o._last
                    self.th+=ang*dt; self.x+=lin*math.cos(self.th)*dt; self.y+=lin*math.sin(self.th)*dt
                    o=Odometry(); o.header.frame_id=self.o.frame_id; o.child_frame_id=self.o.base_link; o.pose.pose.position.x=self.x; o.pose.pose.position.y=self.y; o.twist.twist.linear.x=lin; o.twist.twist.angular.z=ang; self.pub.publish(o)
            rclpy.init(args=None); n=Bridge(self)
            try:
                while rclpy.ok(): rclpy.spin_once(n, timeout_sec=0.1); await asyncio.sleep(0.1)
            finally:
                n.destroy_node(); rclpy.shutdown()
    async def cmd_velocity(self, linear: float, angular: float): pass
    async def publish_odometry(self, x: float, y: float, theta: float): pass
