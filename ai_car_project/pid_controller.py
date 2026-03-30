import time

class PID:
    def __init__(self, Kp, Ki, Kd):
        self.Kp = Kp
        self.Ki = Ki
        self.Kd = Kd
        
        self.last_error = 0
        self.integral = 0
        self.last_time = time.time()

    def update(self, error):
        current_time = time.time()
        dt = current_time - self.last_time
        if dt <= 0: dt = 1e-6 # 防止除以零

        # 1. P 項
        P = self.Kp * error
        
        # 2. I 項 (誤差隨時間累積)
        self.integral += error * dt
        I = self.Ki * self.integral
        
        # 3. D 項 (誤差的變化率)
        derivative = (error - self.last_error) / dt
        D = self.Kd * derivative
        
        # 計算總輸出
        output = P + I + D
        
        # 限制輸出範圍在 -100 ~ +100 (飽和處理)
        output = max(-100, min(100, output))
        
        # 紀錄本次數值供下次使用
        self.last_error = error
        self.last_time = current_time
        
        return output