import time
import math
import smbus2 as smbus
from gpiozero import DigitalOutputDevice

class PCA9685:
    __MODE1 = 0x00
    __PRESCALE = 0xFE
    __LED0_ON_L = 0x06
    __LED0_ON_H = 0x07
    __LED0_OFF_L = 0x08
    __LED0_OFF_H = 0x09

    def __init__(self, address=0x40):
        self.bus = smbus.SMBus(1)
        self.address = address
        self.write(self.__MODE1, 0x00)

    def write(self, reg, value):
        self.bus.write_byte_data(self.address, reg, value)

    def read(self, reg):
        return self.bus.read_byte_data(self.address, reg)

    def setPWMFreq(self, freq_hz):
        prescaleval = 25000000.0 / 4096.0 / float(freq_hz) - 1.0
        prescale = math.floor(prescaleval + 0.5)
        oldmode = self.read(self.__MODE1)
        newmode = (oldmode & 0x7F) | 0x10 
        self.write(self.__MODE1, newmode)
        self.write(self.__PRESCALE, int(prescale)) 
        self.write(self.__MODE1, oldmode)
        time.sleep(0.005)
        self.write(self.__MODE1, oldmode | 0x80)

    def set_pwm_raw(self, channel, on, off):
        self.write(self.__LED0_ON_L + 4*channel, on & 0xFF)
        self.write(self.__LED0_ON_H + 4*channel, on >> 8)
        self.write(self.__LED0_OFF_L + 4*channel, off & 0xFF)
        self.write(self.__LED0_OFF_H + 4*channel, off >> 8)

    def setDutycycle(self, channel, duty):
        val = int(4095 * (duty / 100.0))
        self.set_pwm_raw(channel, 0, val)

    def set_servo_angle(self, channel, angle):
        # 修正舵機脈衝計算
        pulse_width = (angle * 11) + 500
        duty = int(4096 * pulse_width / 20000)
        self.set_pwm_raw(channel, 0, duty)

class RobotControl:
    def __init__(self):
        self.pca = PCA9685(address=0x40)
        self.pca.setPWMFreq(50)
        
        # A:左前, B:右前, C:左後
        self.CHANNELS = {
            'A': {'pwm': 0, 'in1': 2, 'in2': 1}, 
            'B': {'pwm': 5, 'in1': 4, 'in2': 3}, 
            'C': {'pwm': 6, 'in1': 7, 'in2': 8}
        }
        self.motorD_pwm_ch = 11
        self.motorD_din1 = DigitalOutputDevice(25)
        self.motorD_din2 = DigitalOutputDevice(24)

        # 舵機配置：頂部9，底座10
        self.top_ch = 9
        self.base_ch = 10
        self.top_angle = 90
        self.base_angle = 90
        self.pca.set_servo_angle(self.top_ch, self.top_angle)
        self.pca.set_servo_angle(self.base_ch, self.base_angle)

    def move(self, speed, direction='w', duration=0):
        """
        控制小車移動
        direction: 方向指令 (w, s, a, d, wa, wd, sa, sd, stop)
        duration: 持續時間 (秒)，若為 0 則持續移動不自動停止
        """
        # --- 新增：停止指令處理 ---
        if direction == 'stop':
            self.stop()
            return

        # --- 原有的移動邏輯 ---
        if direction == 'w':
            self._drive('A', speed, 'fwd'); self._drive('B', speed, 'fwd')
            self._drive('C', speed, 'fwd'); self._drive_D(speed, 'fwd')
        elif direction == 's':
            self._drive('A', speed, 'back'); self._drive('B', speed, 'back')
            self._drive('C', speed, 'back'); self._drive_D(speed, 'back')
        elif direction == 'a':
            self._drive('A', speed, 'back'); self._drive('C', speed, 'back')
            self._drive('B', speed, 'fwd');  self._drive_D(speed, 'fwd')
        elif direction == 'd':
            self._drive('A', speed, 'fwd');  self._drive('C', speed, 'fwd')
            self._drive('B', speed, 'back'); self._drive_D(speed, 'back')
        elif direction == 'wa':
            self._drive('A', 0, 'fwd');      self._drive('C', 0, 'fwd')
            self._drive('B', speed, 'fwd');  self._drive_D(speed, 'fwd')
        elif direction == 'wd':
            self._drive('A', speed, 'fwd');  self._drive('C', speed, 'fwd')
            self._drive('B', 0, 'fwd');      self._drive_D(0, 'fwd')
        elif direction == 'sa':
            self._drive('A', 0, 'back');     self._drive('C', 0, 'back')
            self._drive('B', speed, 'back'); self._drive_D(speed, 'back')
        elif direction == 'sd':
            self._drive('A', speed, 'back'); self._drive('C', speed, 'back')
            self._drive('B', 0, 'back');     self._drive_D(0, 'back')

        # --- 新增：行動完後自動停止功能 ---
        if duration > 0.2:
            time.sleep(duration)
            self.stop()

    def camera_move(self, action):
        step = 10
        if action == 'cam_up':
            self.top_angle = max(0, self.top_angle - step)
        elif action == 'cam_down':
            self.top_angle = min(180, self.top_angle + step)
        elif action == 'cam_left':
            self.base_angle = min(180, self.base_angle + step)
        elif action == 'cam_right':
            self.base_angle = max(0, self.base_angle - step)
        elif action == 'cam_center':
            self.top_angle = 10
            self.base_angle = 88
        
        self.pca.set_servo_angle(self.top_ch, self.top_angle)
        self.pca.set_servo_angle(self.base_ch, self.base_angle)

    def _drive(self, motor_key, speed, direct):
        ch = self.CHANNELS[motor_key]
        self.pca.setDutycycle(ch['pwm'], speed)
        if direct == 'fwd':
            self.pca.setDutycycle(ch['in1'], 0); self.pca.setDutycycle(ch['in2'], 100)
        else:
            self.pca.setDutycycle(ch['in1'], 100); self.pca.setDutycycle(ch['in2'], 0)

    def _drive_D(self, speed, direct):
        self.pca.setDutycycle(self.motorD_pwm_ch, speed)
        if direct == 'fwd':
            self.motorD_din1.off(); self.motorD_din2.on()
        else:
            self.motorD_din1.on(); self.motorD_din2.off()

    def stop(self):
        for m in ['A', 'B', 'C']: self.pca.setDutycycle(self.CHANNELS[m]['pwm'], 0)
        self.pca.setDutycycle(self.motorD_pwm_ch, 0)
        self.motorD_din1.off(); self.motorD_din2.off()

    def steer(self, base_speed, steering):
        """
        根據 PID 輸出的 steering 進行差速轉向
        base_speed: 基礎前進速度 (0-100)
        steering: 轉向修正值 (-100 到 +100)
        正值: 右轉 (右輪減速)
        負值: 左轉 (左輪減速)
        """
        # 限制輸入範圍確保安全
        steering = max(-100, min(100, steering))
        
        # 計算左右兩側的速度
        if steering > 0:
            # 右轉：左輪維持基礎速度，右輪根據 steering 比例減速
            left_speed = base_speed
            right_speed = base_speed * (1 - (steering / 100.0))
        elif steering < 0:
            # 左轉：右輪維持基礎速度，左輪根據 steering 比例減速
            left_speed = base_speed * (1 - (abs(steering) / 100.0))
            right_speed = base_speed
        else:
            # 直行
            left_speed = base_speed
            right_speed = base_speed

        # 確保速度不低於 0
        left_speed = max(0, left_speed)
        right_speed = max(0, right_speed)

        # 驅動馬達
        # 假設 A, C 是左側輪；B, D 是右側輪
        self._drive('A', left_speed, 'fwd')  # 左前
        self._drive('C', left_speed, 'fwd')  # 左後
        self._drive('B', right_speed, 'fwd') # 右前
        self._drive_D(right_speed, 'fwd')    # 右後 (使用 PCA 通道 11)