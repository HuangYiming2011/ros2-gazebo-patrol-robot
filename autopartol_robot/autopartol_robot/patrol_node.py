import rclpy
from geometry_msgs.msg import PoseStamped,Pose
from nav2_simple_commander.robot_navigator import BasicNavigator,TaskResult
from rclpy.node import Node
import rclpy.time
from tf2_ros import TransformListener,Buffer
from tf_transformations import euler_from_quaternion,quaternion_from_euler
import math
from rclpy.duration import Duration
from autopatol_interfaces.srv import SpeechText
from sensor_msgs.msg import Image
from cv_bridge import CvBridge
import cv2

class PatrolNode(BasicNavigator):
    def __init__(self,node_name='patol_robot'):
        super().__init__(node_name)
        self.declare_parameter('initial_point',[0.0,0.0,0.0])
        self.declare_parameter('target_point',[0.0,0.0,0.0,1.0,1.0,1.57])
        self.declare_parameter('img_save_path','')
        self.initial_point_ = self.get_parameter('initial_point').value
        self.target_point_ = self.get_parameter('target_point').value
        self.img_save_path_ = self.get_parameter('img_save_path').value
        self.buffer_ = Buffer()
        self.listener_ = TransformListener(self.buffer_, self)
        self.client_ = self.create_client(SpeechText,'speech_text')
        self.cv_bridge = CvBridge()
        self.lastest_img = None
        self.img_sub_ = self.create_subscription(Image,'/camera_sensor/image_raw',self.img_callback,1)

    def img_callback(self,msg):
        self.lastest_img = msg

    def record_img(self):
        if self.lastest_img is not None:
            pose = self.get_current_pose()
            cv_image = self.cv_bridge.imgmsg_to_cv2(self.lastest_img)
            cv2.imwrite(f'{self.img_save_path_}_{pose.translation.x:3.2f}_{pose.translation.y:3.2f}.png',cv_image)
        

    def get_pose_by_xyyaw(self,x,y,yaw):
        #return posestamped对象
        pose = PoseStamped()
        pose.header.frame_id='map'
        pose.pose.position.x = x
        pose.pose.position.y = y
        quat = quaternion_from_euler(0,0,yaw)
        pose.pose.orientation.x = quat[0]
        pose.pose.orientation.y = quat[1]
        pose.pose.orientation.z = quat[2]
        pose.pose.orientation.w = quat[3]
        return pose

    def init_robot_pose(self):
        #初始化机器人位姿
        self.initial_point_ = self.get_parameter('initial_point').value
        self.setInitialPose(self.get_pose_by_xyyaw(self.initial_point_[0],
                                                   self.initial_point_[1],
                                                   self.initial_point_[2]))

        self.waitUntilNav2Active()

    def get_target_points(self):
        #通过参数值获取目标点集合
        points = []
        self.target_point_ = self.get_parameter('target_point').value
        for index in range(int(len(self.target_point_)/3)):
            x_ = self.target_point_[index*3]
            y_ = self.target_point_[index*3+1]
            yaw_ = self.target_point_[index*3+2]
            points.append([x_,y_,yaw_])
            self.get_logger().info(f"获取到目标点{index},{x_},{y_},{yaw_}")
        return points

    def nav_to_pose(self,target_point):
        #启动导航至目标点
        self.goToPose(target_point)
        while not self.isTaskComplete():
            feedback = self.getFeedback()
            #self.get_logger().info(
                #f'预计: {Duration.from_msg(feedback.estimated_time_remaining).nanoseconds / 1e9} s 后到达')
            # 超时自动取消
            if Duration.from_msg(feedback.navigation_time) > Duration(seconds=600.0):
                self.speech_text(f"大于超时时间,此目标点任务自动取消,即将前往下一个目标点")
                self.cancelTask()
        # 最终结果判断
        result = self.getResult()
        self.get_logger().info(f"结果：{result}")
        self.speech_text(f"结果：{result}")


    def get_current_pose(self):
        #获取当前位姿
        while rclpy.ok():
            try:
                result=self.buffer_.lookup_transform('map','base_footprint',rclpy.time.Time(seconds=0.0),rclpy.time.Duration(seconds=1.0))
                transform = result.transform
                self.get_logger().info(f'平移:{transform.translation}')
                return transform
            except Exception as e:
                self.get_logger().warn(f'坐标变化tf获取失败，原因{e}')

    def speech_text(self,text):
        while not self.client_.wait_for_service(timeout_sec=1.0):
            self.get_logger().info("正在尝试连接朗读服务端...")
        request = SpeechText.Request()
        request.text = text
        future = self.client_.call_async(request)
        rclpy.spin_until_future_complete(self,future)
        if future.result() is not None:
            response=future.result()
            if response.result==True:
                self.get_logger().info("成功朗读")
            else:
                self.get_logger().warn("朗读失败")
        else:
            self.get_logger().warn("朗读响应失败")


            


    

def main():
    rclpy.init()
    patrol=PatrolNode()
    patrol.speech_text("正在准备初始化位置")
    #rclpy.spin(patrol)
    print("节点成功启动，车辆进入初始化")
    patrol.init_robot_pose()
    patrol.speech_text("位置已经初始化")
    print("即将进入打印，车辆已经初始化")
    while rclpy.ok():
        points=patrol.get_target_points()
        for point in points:
            patrol.speech_text(f"正准备前往x为{point[0]},y为{point[1]},角度为{point[2]}度点位")
            x,y,yaw=point[0],point[1],point[2]
            target_pose = patrol.get_pose_by_xyyaw(x,y,yaw)
            patrol.speech_text("四元数成功转换,即将发布目标点位置")
            patrol.nav_to_pose(target_pose)
            patrol.speech_text("已到达目标点，正在记录图像")
            patrol.record_img()
            patrol.speech_text("保存成功")


    rclpy.shutdown()
