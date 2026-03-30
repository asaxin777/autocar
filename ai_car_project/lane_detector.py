import cv2
import numpy as np

class LaneDetector:
    def __init__(self):
        self.error = 0
        self.lane_width = 300 # 請依照實測畫面中兩條線的像素距離微調

    def process_frame(self, frame):
        # ==========================================
        # 1. 預處理 (保留 CLAHE 克服場地陰影，與你滿意的 200 門檻)
        # ==========================================
        height, width = frame.shape[:2]
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        
        clahe = cv2.createCLAHE(clipLimit=1.5, tileGridSize=(8,8))
        gray = clahe.apply(gray)
        
        _, white_only = cv2.threshold(gray, 200, 255, cv2.THRESH_BINARY)
        blur = cv2.medianBlur(white_only, 5)
        
        # 降噪優化 3：形態學「開運算 (Opening)」
        # 完美抹除畫面上的孤立細小白點(雜訊)，只留下大塊的車道線
        kernel = np.ones((7, 7), np.uint8)
        clean_mask = cv2.morphologyEx(blur, cv2.MORPH_OPEN, kernel)
        
        # 針對乾淨的遮罩進行邊緣偵測
        edges = cv2.Canny(clean_mask, 50, 150)
        
        # 遮罩 (只看畫面下半部，濾掉遠方背景)
        mask = np.zeros_like(edges)
        y_top = int(height * 0.4)
        polygon = np.array([[
            (0, height),      # 左下角 (畫面左下)
            (width, height),  # 右下角 (畫面右下)
            (width, y_top),   # 右上角 (貼齊畫面最右邊)
            (0, y_top)        # 左上角 (貼齊畫面最左邊)
        ]], np.int32)
        cv2.fillPoly(mask, polygon, 255)
        cropped_edges = cv2.bitwise_and(edges, mask)
        
        display_img = cv2.cvtColor(cropped_edges, cv2.COLOR_GRAY2BGR)
        
        # ==========================================
        # 2. 霍夫轉換：尋找最長的車道線
        # ==========================================
        # maxLineGap=40 允許膠帶有 40 像素的破損斷點，自動視為同一條線
        lines = cv2.HoughLinesP(cropped_edges, 1, np.pi / 180, threshold=40, minLineLength=30, maxLineGap=40)
        
        longest_left = None
        max_len_left = 0
        longest_right = None
        max_len_right = 0

        if lines is not None:
            for line in lines:
                x1, y1, x2, y2 = line[0]
                if x1 == x2: continue 
                
                slope = (y2 - y1) / (x2 - x1)
                # 利用畢氏定理計算線段長度
                length = np.sqrt((x2 - x1)**2 + (y2 - y1)**2)
                
                # 左車道 (斜率為負)
                if slope < -0.3:
                    if length > max_len_left:
                        max_len_left = length
                        longest_left = (x1, y1, x2, y2)
                # 右車道 (斜率為正)
                elif slope > 0.3:
                    if length > max_len_right:
                        max_len_right = length
                        longest_right = (x1, y1, x2, y2)

        # ==========================================
        # 3. 核心邏輯：判斷線對位置去對小車置中
        # ==========================================
        mid_x = width // 2
        # 我們盯著車頭前方一點點的地方 (高度 80% 處) 來判斷置中
        target_y = int(height * 0.8) 
        
        l_x = 0
        r_x = width

        # 一個小函式：給定一條線的兩點，算出它在指定高度(y)的 X 座標
        def get_x_at_y(y, x1, y1, x2, y2):
            if y2 == y1: return x1
            return int(x1 + (y - y1) * (x2 - x1) / (y2 - y1))

        # 畫出最長左線，並算出它的 X 位置
        if longest_left:
            lx1, ly1, lx2, ly2 = longest_left
            cv2.line(display_img, (lx1, ly1), (lx2, ly2), (0, 0, 255), 3)
            l_x = get_x_at_y(target_y, lx1, ly1, lx2, ly2)

        # 畫出最長右線，並算出它的 X 位置
        if longest_right:
            rx1, ry1, rx2, ry2 = longest_right
            cv2.line(display_img, (rx1, ry1), (rx2, ry2), (0, 0, 255), 3)
            r_x = get_x_at_y(target_y, rx1, ry1, rx2, ry2)

        # 根據單邊或雙邊線的 X 位置，算出目前的「車道中心點」
        if longest_left and longest_right:
            lane_center = (l_x + r_x) / 2
        elif not longest_left and longest_right:
            lane_center = r_x - (self.lane_width / 2)
        elif longest_left and not longest_right:
            lane_center = l_x + (self.lane_width / 2)
        else:
            lane_center = mid_x

        # ⭐️ 你的第三點：判斷線對位置來置中！
        # 這個 Error 值本身就已經包含了「轉向判斷」！
        # 如果車偏左 (lane_center 跑到右邊)，Error 就是正的，馬達就會向右轉來置中。
        self.error = lane_center - mid_x
        
        # ==========================================
        # 4. 繪圖與存檔
        # ==========================================
        cv2.line(display_img, (0, target_y), (width, target_y), (100, 100, 100), 1)
        if longest_left: cv2.circle(display_img, (l_x, target_y), 5, (255, 0, 0), -1)
        if longest_right: cv2.circle(display_img, (r_x, target_y), 5, (255, 0, 0), -1)
        
        cv2.circle(display_img, (int(lane_center), target_y), 8, (0, 255, 0), -1)
        cv2.line(display_img, (int(lane_center), target_y), (int(lane_center), height), (0, 255, 0), 3)
        cv2.line(display_img, (mid_x, target_y), (mid_x, height), (0, 255, 255), 1)
        
        #cv2.imwrite("debug_canvas.jpg", display_img)
        
        return display_img, self.error