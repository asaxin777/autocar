import cv2
import numpy as np
from ultralytics import YOLO

class TrafficDetector:
    def __init__(self, model_path='traffic_best.pt', conf_thres=0.5, imgsz=640):
        """
        初始化交通號誌偵測器
        """
        # 載入 YOLO11 模型權重
        self.model = YOLO(model_path)
        self.conf_thres = conf_thres
        self.imgsz = imgsz
        
        # 根據模型 Meta Data 定義顏色對應 (BGR 格式)
        self.colors = {
            'green': (0, 255, 0),    # 綠色
            'red': (0, 0, 255),      # 紅色
            'yellow': (0, 255, 255)   # 黃色
        }

    def process_frame(self, frame):
        """
        處理單張影像影格，進行偵測並繪製結果
        """
        # 執行推論，設定影像尺寸為 640 以符合訓練規格
        results = self.model.predict(
            source=frame, 
            conf=self.conf_thres, 
            imgsz=self.imgsz, 
            verbose=False
        )
        
        annotated_frame = frame.copy()
        detections = []

        for r in results:
            for box in r.boxes:
                # 取得類別資訊 (0: green, 1: red, 2: yellow)[cite: 7]
                cls_id = int(box.cls[0])
                label = self.model.names[cls_id]
                conf = float(box.conf[0])
                coords = box.xyxy[0].cpu().numpy().astype(int) # [x1, y1, x2, y2]

                # 整理回傳數據
                detections.append({
                    "label": label,
                    "confidence": conf,
                    "bbox": coords.tolist()
                })

                # 繪製視覺化結果
                color = self.colors.get(label, (255, 255, 255))
                self._draw_detection(annotated_frame, label, conf, coords, color)

        return annotated_frame, detections

    def _draw_detection(self, img, label, conf, coords, color):
        """
        私有輔助函數：在影像上繪製方框與標籤
        """
        x1, y1, x2, y2 = coords
        # 繪製邊界框
        cv2.rectangle(img, (x1, y1), (x2, y2), color, 2)
        
        # 建立標籤文字
        text = f"{label} {conf:.2f}"
        (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
        
        # 繪製文字背景填充
        cv2.rectangle(img, (x1, y1 - th - 5), (x1 + tw, y1), color, -1)
        
        # 寫入文字 (白色)
        cv2.putText(img, text, (x1, y1 - 5), 
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)

    def get_status(self, detections):
        """
        邏輯判斷：回傳目前畫面上最主要的燈號狀態[cite: 7]
        """
        if not detections:
            return "none"
        
        # 如果有多個燈號，依信心度排序，取最高者作為目前狀態
        top_detection = max(detections, key=lambda x: x['confidence'])
        return top_detection['label']