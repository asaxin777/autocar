import cv2
import numpy as np
import threading
import time
from flask import Flask, render_template, request, Response, jsonify
from motor import RobotControl
from picamera2 import Picamera2
from lane_detector import LaneDetector
from pid_controller import PID

# --- 初始化組件 ---
app = Flask(__name__)
car = RobotControl()
detector = LaneDetector()
lane_pid = PID(Kp=0.5, Ki=0.001, Kd=0.1)

# 相機設定
picam2 = Picamera2()
picam2.configure(picam2.create_preview_configuration(main={"size": (640, 480)}))
picam2.start()

# --- 全域變數 ---
status_data = {"error": 0.0, "steering": 0.0}
current_original_jpg = None
current_edges_jpg = None
is_auto_pilot = False  # 預設為手動模式
base_speed = 35        # 自動巡線基礎速度

car.camera_move('cam_center')

# --- 核心影像處理與自動駕駛執行緒 ---
def gen_frames():
    global current_original_jpg, current_edges_jpg, status_data
    while True:
        try:
            # 1. 擷取影像
            frame = picam2.capture_array()
            frame = cv2.flip(frame, -1)
            
            # 2. 車道偵測 (獲取處理後的影像與誤差值)
            # 假設 detector 返回 processed_img 和相對於中心(320)的 error
            processed_img, error = detector.process_frame(frame)
            
            # 3. PID 計算轉向值
            steering_value = lane_pid.update(error)
            
            # 4. 更新網頁狀態數據
            status_data["error"] = error
            status_data["steering"] = steering_value

            # 5. 如果開啟自動駕駛，直接控制馬達
            if is_auto_pilot:
                car.steer(base_speed, steering_value)

            # 6. 編碼影像供串流使用
            ret1, buf1 = cv2.imencode('.jpg', frame)
            if ret1: current_original_jpg = buf1.tobytes()
            
            ret2, buf2 = cv2.imencode('.jpg', processed_img)
            if ret2: current_edges_jpg = buf2.tobytes()

        except Exception as e:
            print(f"影像處理發生錯誤: {e}")
            time.sleep(0.1)

# 啟動背景執行緒
threading.Thread(target=gen_frames, daemon=True).start()

# --- Flask 路由設定 ---
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/control', methods=['POST'])
def control():
    global is_auto_pilot, base_speed
    action = request.form.get('action')
    
    # 這裡使用 base_speed 作為移動基準速度
    if action in ['forward', 'backward', 'left', 'right', 'stop', 'forward_left', 'forward_right', 'backward_left', 'backward_right']:
        is_auto_pilot = False
        if action == 'forward':          car.move(base_speed, 'w')
        elif action == 'backward':       car.move(base_speed, 's')
        elif action == 'left':           car.move(base_speed, 'a')
        elif action == 'right':          car.move(base_speed, 'd')
        elif action == 'stop':           car.stop()
        elif action == 'forward_left':   car.move(base_speed, 'wa')
        elif action == 'forward_right':  car.move(base_speed, 'wd')
        # ... 其他組合鍵以此類推 ...
    
    elif action in ['cam_up', 'cam_down', 'cam_left', 'cam_right', 'cam_center']:
        car.camera_move(action)
    return 'OK'

@app.route('/update_speed', methods=['POST'])
def update_speed():
    global base_speed
    new_speed = request.form.get('speed')
    if new_speed:
        base_speed = int(new_speed)
        return f"速度已更新為: {base_speed}"
    return "Error", 400

@app.route('/autocar', methods=['POST'])
def autocar():
    global is_auto_pilot
    action = request.form.get('action')
    if action == 'auto_toggle':
        is_auto_pilot = not is_auto_pilot
        if not is_auto_pilot: car.stop() # 關閉時停止馬達
        return f"Auto Mode: {'ON' if is_auto_pilot else 'OFF'}"
    return 'Unknown Action'

@app.route('/update_pid', methods=['POST'])
def update_pid():
    try:
        lane_pid.Kp = float(request.form.get('kp'))
        lane_pid.Ki = float(request.form.get('ki'))
        lane_pid.Kd = float(request.form.get('kd'))
        lane_pid.integral = 0 
        return f"PID Updated: P={lane_pid.Kp} I={lane_pid.Ki} D={lane_pid.Kd}"
    except Exception as e:
        return str(e), 400

@app.route('/get_status')
def get_status():
    return jsonify(status_data)

# --- 視訊串流生成器 ---
def stream_gen(source_type):
    while True:
        data = current_original_jpg if source_type == 'raw' else current_edges_jpg
        if data:
            yield (b'--frame\r\n' b'Content-Type: image/jpeg\r\n\r\n' + data + b'\r\n')
        time.sleep(0.05)

@app.route('/video_original')
def video_original():
    return Response(stream_gen('raw'), mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/video_edges')
def video_edges():
    return Response(stream_gen('edges'), mimetype='multipart/x-mixed-replace; boundary=frame')

# --- 主程式進入點 ---
if __name__ == '__main__':
    try:
        app.run(host='0.0.0.0', port=5000, threaded=True)
    except KeyboardInterrupt:
        pass
    finally:
        car.stop()
        picam2.stop()