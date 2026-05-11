# 🚗 Edge AI Autonomous Car 邊緣運算自駕車

![Python](https://img.shields.io/badge/Python-3.9+-blue.svg)
![OpenCV](https://img.shields.io/badge/OpenCV-4.x-green.svg)
![YOLO](https://img.shields.io/badge/YOLO-v11-yellow.svg)
![Flask](https://img.shields.io/badge/Flask-Web%20UI-lightgrey.svg)
![Raspberry Pi](https://img.shields.io/badge/Raspberry%20Pi-5-c51a4a.svg)

本專案為基於 Raspberry Pi 5 開發的邊緣運算（Edge AI）自動駕駛小車。系統整合了傳統電腦視覺（OpenCV）與深度學習物件偵測模型（YOLO），實現了具備車道循跡與交通號誌辨識的自動駕駛邏輯。專案同時配備全端 Web UI，提供即時影像串流與遠端遙控功能。

## 🌟 系統核心特色

本系統採用近似 Vision-Language-Action (VLA) 的代理架構雛型，分為三大子系統：

1. **車道循跡系統 (Lane Detection & Control)**
   * **影像預處理：** 使用 `cv2.createCLAHE` (直方圖均衡化) 克服場地光線與陰影干擾。
   * **降噪與特徵提取：** 透過形態學開運算 (Morphological Opening) 消除畫面孤立雜訊，並利用 Canny 邊緣偵測提取車道線。
   * **PID 轉向控制：** 將計算出的車道中心偏移量 (Error) 傳入 PID 控制器，輸出平滑的轉向補償值 (Steering)，避免車輛蛇行震盪。
2. **交通號誌辨識系統 (Traffic Light Detection)**
   * 部署輕量化 YOLO 模型 (`traffic_best.pt`) 於 Raspberry Pi 本地端進行實時推論。
   * 若辨識為紅燈，系統強制介入並觸發煞車指令；綠燈則交還 PID 循跡控制權。
3. **全端監控與遙控介面 (Web Dashboard)**
   * 後端採用 Flask 框架，提供非同步的 MJPEG 即時影像串流。
   * 前端實作互動式儀表板，支援即時 PID 參數調校、速度設定，以及 WASD 鍵盤手動介入遙控。

## 🛠️ 硬體架構

* **主控板：** Raspberry Pi 5
* **視覺感測器：** Picamera2 (解析度設定為 640x480)
* **馬達驅動模組：** PCA9685 (透過 I2C 通訊輸出 PWM 訊號)
* **動力系統：** TT 馬達 (差速轉向)

## 📁 專案目錄結構

```text
ai_car_lanefollowed/
├── app.py                  # 後端主程式與 Flask 網頁伺服器路由
├── lane_detector.py        # OpenCV 車道線偵測與誤差計算模組
├── traffic_detector.py     # YOLO 模型推論與號誌判定模組
├── pid_controller.py       # 轉向平滑控制器 (P, I, D 演算法)
├── motor.py                # PCA9685 與馬達底層驅動程式
├── traffic_best.pt         # 訓練完成的 YOLO 號誌辨識權重
├── templates/
│   └── index.html          # Web UI 前端介面 (儀表板)
└── static/
    └── main.js             # 前端互動邏輯與 API 呼叫
🚀 快速啟動指南
1. 環境依賴安裝
強烈建議在 Raspberry Pi 上建立虛擬環境 (Virtual Environment) 後再進行安裝：

python -m venv auto_car
source auto_car/bin/activate
pip install --upgrade pip
pip install opencv-python ultralytics flask smbus2 gpiozero

2. 啟動系統
在專案根目錄下執行主程式：
python app.py

3. 進入控制台
程式啟動後，請確保您的操作裝置與 Raspberry Pi 處於同一區域網路（或手機熱點）。打開瀏覽器，輸入：
http://<Raspberry_Pi_IP_Address>:5000