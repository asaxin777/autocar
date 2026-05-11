// --- 全域變數 ---
let autoDrive = false;
let pressedKeys = {};
let lastAction = 'stop';
let currentSpeed = 35; // 預設速度
let statusInterval = null;
let statusTimeout = null; // 改用變數儲存

// --- 輔助功能：日誌更新 ---
function addLog(msg) {
    const log = document.getElementById('log');
    if (log) {
        log.innerHTML += `<div>[${new Date().toLocaleTimeString()}] ${msg}</div>`;
        log.scrollTop = log.scrollHeight;
    }
}

// --- 速度調節功能 ---
function changeSpeed(val) {
    currentSpeed = val;
    document.getElementById('speed_val').innerText = val;
    
    // 將速度同步到後端，這樣自動駕駛也會變快/慢
    fetch('/update_speed', {
        method: 'POST',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        body: 'speed=' + val
    });
}

// --- 更新：擷取狀態與交通燈號的函式 ---
function updateStatus() {
    // 每次執行前先清除舊的，防止重疊
    if (statusTimeout) clearTimeout(statusTimeout);

    fetch('/get_status')
        .then(response => response.json())
        .then(data => {
            // ... 你的 UI 更新邏輯 (errSpan, stSpan, lightSpan) ...
            
            // ⭐️ 關鍵：請求成功後，才預約 200ms 後的下一次請求
            statusTimeout = setTimeout(updateStatus, 200);
        })
        .catch(err => {
            console.log("暫時無法取得小車狀態");
            // 失敗也要預約下次，但可以稍微延遲久一點
            statusTimeout = setTimeout(updateStatus, 1000);
        });
}

// 啟動點 (確保只啟動一次)
window.onload = function() {
    updateStatus(); 
};
// 輔助功能：燈號視覺化更新
function updateLightUI(light) {
    const lightSpan = document.getElementById('light_val');
    if (!lightSpan) return;

    // 清除舊樣式
    lightSpan.style.color = "white";
    lightSpan.style.padding = "2px 8px";
    lightSpan.style.borderRadius = "4px";

    if (light === 'red') {
        lightSpan.style.backgroundColor = "#d32f2f"; // 紅色
        if (autoDrive) addLog("偵測到紅燈：自動停止");
    } else if (light === 'green') {
        lightSpan.style.backgroundColor = "#388e3c"; // 綠色
    } else if (light === 'yellow') {
        lightSpan.style.backgroundColor = "#fbc02d"; // 黃色
        lightSpan.style.color = "black";
    } else {
        lightSpan.style.backgroundColor = "#757575"; // 無訊號
        lightSpan.innerText = "NONE";
    }
}

// --- 修改後的 sendCmd ---
function sendCmd(action) {
    fetch('/control', {
        method: 'POST',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        body: 'action=' + action
    }).then(() => {
        updateStatus();
    });

    if (!action.includes('stop')) {
        addLog(`執行: ${action} (速度: ${currentSpeed})`);
    }

    // 手動介入自動駕駛關閉邏輯
    const moveActions = ['forward', 'backward', 'left', 'right', 'forward_left', 'forward_right'];
    if (moveActions.includes(action) && autoDrive) {
        autoDrive = false;
        updateAutoUI();
    }
}

// --- 自動駕駛切換 ---
function toggleAuto() {
    autoDrive = !autoDrive;
    updateAutoUI();
    
    fetch('/autocar', {
        method: 'POST',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        body: 'action=auto_toggle'
    });

    addLog(autoDrive ? "狀態切換: 自動巡線開啟" : "狀態切換: 回手動模式");
}

function updateAutoUI() {
    const btn = document.getElementById('auto_btn');
    if (btn) {
        btn.innerText = autoDrive ? "自動駕駛：開啟中" : "自動駕駛：關閉";
        btn.style.backgroundColor = autoDrive ? "#d32f2f" : "#ff9800";
    }
}

// --- PID 參數更新 ---
function updatePID() {
    const kp = document.getElementById('kp').value;
    const ki = document.getElementById('ki').value;
    const kd = document.getElementById('kd').value;

    fetch('/update_pid', {
        method: 'POST',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        body: `kp=${kp}&ki=${ki}&kd=${kd}`
    }).then(response => {
        if (response.ok) addLog(`PID 已更新: P=${kp} I=${ki} D=${kd}`);
    });
}

// --- 鍵盤監聽邏輯 ---
document.addEventListener('keydown', (e) => {
    const key = e.key.toLowerCase();
    if (['w', 'a', 's', 'd'].includes(key)) {
        pressedKeys[key] = true;
        updateMovement();
    } 
    else if (e.key.startsWith('Arrow')) {
        e.preventDefault();
        const camMap = {
            'ArrowUp': 'cam_up',
            'ArrowDown': 'cam_down',
            'ArrowLeft': 'cam_left',
            'ArrowRight': 'cam_right'
        };
        sendCmd(camMap[e.key]);
    }
});

document.addEventListener('keyup', (e) => {
    const key = e.key.toLowerCase();
    if (['w', 'a', 's', 'd'].includes(key)) {
        delete pressedKeys[key];
        updateMovement();
    }
});

function updateMovement() {
    let action = 'stop';
    if (pressedKeys['w'] && pressedKeys['a']) action = 'wa';
    else if (pressedKeys['w'] && pressedKeys['d']) action = 'wd';
    else if (pressedKeys['s'] && pressedKeys['a']) action = 'sa';
    else if (pressedKeys['s'] && pressedKeys['d']) action = 'sd';
    else if (pressedKeys['w']) action = 'w';
    else if (pressedKeys['s']) action = 's';
    else if (pressedKeys['a']) action = 'a';
    else if (pressedKeys['d']) action = 'd';

    if (action !== lastAction) {
        sendCmd(action);
        lastAction = action;
    }
}

// --- 新增：定時同步狀態 ---
// 每 200ms 自動更新一次儀表板狀態（包含紅綠燈）
function startStatusLoop() {
    // ⭐️ 核心修正：如果已經有計時器在跑，先清除它，確保永遠只有一個
    if (statusInterval) {
        clearInterval(statusInterval);
    }
    
    statusInterval = setInterval(updateStatus, 200); // 設為 200ms (一秒 5 次)
    console.log("狀態更新計時器已啟動");
}

// 確保頁面載入時只呼叫一次
window.onload = function() {
    startStatusLoop();
};
