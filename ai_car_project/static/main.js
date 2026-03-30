// --- 全域變數 ---
let autoDrive = false;
let pressedKeys = {};
let lastAction = 'stop';

// --- 輔助功能：日誌更新 ---
function addLog(msg) {
    const log = document.getElementById('log');
    if (log) {
        log.innerHTML += `<div>[${new Date().toLocaleTimeString()}] ${msg}</div>`;
        log.scrollTop = log.scrollHeight;
    }
}

let currentSpeed = 35; // 預設速度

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

// --- 新增：手動擷取狀態的函式 ---
function updateStatus() {
    fetch('/get_status')
        .then(response => response.json())
        .then(data => {
            const errSpan = document.getElementById('err_val');
            const stSpan = document.getElementById('st_val');
            if (errSpan) errSpan.innerText = data.error.toFixed(1);
            if (stSpan) stSpan.innerText = data.steering.toFixed(1);
        })
        .catch(err => console.log("暫時無法取得小車狀態"));
}

// --- 修改後的 sendCmd ---
function sendCmd(action) {
    fetch('/control', {
        method: 'POST',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        body: 'action=' + action
    }).then(() => {
        // 當指令發送成功後，順便擷取一次最新的狀態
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

// 更新自動駕駛按鈕 UI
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
    
    // 1. 小車 WASD
    if (['w', 'a', 's', 'd'].includes(key)) {
        pressedKeys[key] = true;
        updateMovement();
    } 
    // 2. 鏡頭方向鍵
    else if (e.key.startsWith('Arrow')) {
        e.preventDefault(); // 防止網頁捲動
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

// 計算組合鍵狀態
function updateMovement() {
    let action = 'stop';

    if (pressedKeys['w'] && pressedKeys['a']) action = 'forward_left';
    else if (pressedKeys['w'] && pressedKeys['d']) action = 'forward_right';
    else if (pressedKeys['s'] && pressedKeys['a']) action = 'backward_left';
    else if (pressedKeys['s'] && pressedKeys['d']) action = 'backward_right';
    else if (pressedKeys['w']) action = 'forward';
    else if (pressedKeys['s']) action = 'backward';
    else if (pressedKeys['a']) action = 'left';
    else if (pressedKeys['d']) action = 'right';

    if (action !== lastAction) {
        sendCmd(action);
        lastAction = action;
    }
}

