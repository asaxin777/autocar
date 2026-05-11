import cv2
import numpy as np
import threading
import time
import base64
from flask import Flask, render_template, request, Response, jsonify

# 引入所有功能模組
from motor import RobotControl
from picamera2 import Picamera2
from lane_detector import LaneDetector
from pid_controller import PID
from traffic_detector import TrafficDetector

app = Flask(__name__)

# --- 沿用你的初始化名稱 ---
car = RobotControl()
lanedetector = LaneDetector()
lane_pid = PID(Kp=0.5, Ki=0.001, Kd=0.1)
# 初始化交通號誌偵測器
traffic_detector = TrafficDetector(model_path='traffic_best.pt')

# 相機設定
picam2 = Picamera2()
picam2.configure(picam2.create_preview_configuration(main={"size": (640, 480)}))
picam2.start()

# --- 沿用你的全域變數 ---
status_data = {"error": 0.0, "steering": 0.0, "light": "none"}
current_original_jpg = None
current_edges_jpg = None
is_auto_pilot = False  # 預設為手動模式
base_speed = 35        # 自動巡線基礎速度

car.camera_move('cam_center')

# --- 核心邏輯處理 ---

def main_loop():
    """
    主要處理迴圈：負責影像抓取、AI 辨識、PID 計算與硬體控制
    """
    global current_original_jpg, current_edges_jpg, status_data, is_auto_pilot
    
    while True:
        # 1. 取得 Picamera2 原始影像
        frame_data = picam2.capture_array()
        if frame_data is None:
            continue
    
        # 影像轉換 (RGB 轉 BGR 給 OpenCV/YOLO 使用)
        frame = cv2.cvtColor(frame_data, cv2.COLOR_RGB2BGR)        

        # --- 在這裡加入翻轉程式碼 ---
        # 0 表示沿著 X 軸翻轉 (上下顛倒)
        # 1 表示沿著 Y 軸翻轉 (左右反轉)
        # -1 表示同時上下左右翻轉
        frame = cv2.flip(frame, -1) 
        # -------------------------        
        # 2. 執行交通號誌偵測
        # 回傳標註後的影像及偵測到的物件清單 (包含 red, green, yellow)[cite: 7]
        annotated_frame, detections = traffic_detector.process_frame(frame)
        light_status = traffic_detector.get_status(detections) # 取得主要燈號[cite: 7]
        status_data["light"] = light_status
        
        # 3. 執行車道線偵測
        lane_frame, lane_info = lanedetector.process_frame(annotated_frame)
        
        # 修改後的邏輯：判斷 lane_info 是字典還是直接的數值
        if isinstance(lane_info, dict):
            error = lane_info.get('error', 0.0)
        else:
            # 如果 lanedetector 直接回傳 offset (float)，則直接賦值
            error = float(lane_info)
        
        status_data["error"] = error
        
        # 4. 自動駕駛控制邏輯
        if is_auto_pilot:
            if light_status == 'red':
                car.stop()
                print("偵測到紅燈：停車")
            elif light_status == 'green':
                # 強制給予一個速度，忽略巡線測試看看
                steering = lane_pid.update(error)
                car.steer(base_speed, steering)
                print(f"偵測到綠燈：前進中，轉向: {steering}")
            else:
                # 黃燈或無燈號
                steering = lane_pid.update(error)
                car.steer(base_speed * 0.5, steering)
        
        # --- 5. 更新影像流 (轉為 JPG 供前端顯示) ---
        _, buffer_orig = cv2.imencode('.jpg', lane_frame)
        current_original_jpg = buffer_orig.tobytes()
        
        # 修改這裡：先判斷 lane_info 是否為字典，再尋找 edges
        if isinstance(lane_info, dict) and 'edges' in lane_info:
            _, buffer_edges = cv2.imencode('.jpg', lane_info['edges'])
            current_edges_jpg = buffer_edges.tobytes()
        else:
            # 如果 lane_info 只是數字或沒有 edges，就不更新邊緣影像
            current_edges_jpg = None
        time.sleep(0.2) # 控制迴圈頻率，避免 CPU 滿載

# 啟動背景執行緒
t = threading.Thread(target=main_loop, daemon=True)
t.start()

# --- Flask 路由與 API ---
@app.route('/control', methods=['POST'])
def control():
    # 這裡使用 request.form 因為 main.js 用的是 url-encoded 格式
    action = request.form.get('action')
    
    # 指令對應表，將前端指令轉回 motor.py 辨識的字串
    cmd_map = {
        'forward': 'w', 'backward': 's', 'left': 'a', 'right': 'd',
        'forward_left': 'wa', 'forward_right': 'wd',
        'backward_left': 'sa', 'backward_right': 'sd',
        'stop': 'stop'
    }
    direction = cmd_map.get(action, action)

    if direction == 'stop':
        car.stop()
    elif 'cam' in direction:
        car.camera_move(direction)
    else:
        # 確保這裡不要加 duration，否則 time.sleep 會卡死整個 Flask
        car.move(base_speed, direction)
        
    return jsonify({"status": "ok"})# 修正 main.js 呼叫的自動駕駛路由
@app.route('/autocar', methods=['POST'])
def autocar():
    global is_auto_pilot
    # 這裡配合您的 main.js 切換邏輯
    is_auto_pilot = not is_auto_pilot
    if not is_auto_pilot:
        car.stop()
    return jsonify({"is_auto_pilot": is_auto_pilot})

# 處理速度同步
@app.route('/update_speed', methods=['POST'])
def update_speed():
    global base_speed
    base_speed = int(request.form.get('speed', 35))
    return jsonify({"speed": base_speed})

@app.route('/')
def index():
    return render_template('index.html')

def gen_video():
    """串流影像生成器"""
    while True:
        if current_original_jpg is not None:
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + current_original_jpg + b'\r\n')
        time.sleep(0.2) # 約 20 FPS

@app.route('/video_feed')
def video_feed():
    return Response(gen_video(), mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/toggle_auto', methods=['POST'])
def toggle_auto():
    """切換自動駕駛模式"""
    global is_auto_pilot
    data = request.json
    is_auto_pilot = data.get('auto', False)
    if not is_auto_pilot:
        car.stop()
    return jsonify({"is_auto_pilot": is_auto_pilot})

@app.route('/get_status')
def get_status():
    """提供給前端 JavaScript 的狀態介面"""
    return jsonify(status_data)

if __name__ == '__main__':
    # 注意：debug=False 才能確保多執行緒正常運作
    app.run(host='0.0.0.0', port=5000, debug=False, threaded=True)