// Bộ điều khiển ESP32 DevKit V1 cho dự án nhà thông minh dùng ký hiệu ASL.
// Cài gói bo mạch ESP32 và thư viện ESP32Servo trong Arduino IDE.
// Điền tên và mật khẩu Wi-Fi bên dưới trước khi nạp.
#include <WiFi.h>
#include <WebServer.h>
#include <ESP32Servo.h>

const char *WIFI_SSID = "FullHouse";
const char *WIFI_PASSWORD = "88886666";

// Đấu dây theo Nhom1_IOT_v3.docx. Relay phải nhận tín hiệu 3,3 V và kích ở mức LOW.
constexpr uint8_t LIGHT_PIN = 25;       // LED nối tiếp điện trở 330 ohm
constexpr uint8_t FAN_RELAY_PIN = 26;   // Quạt 5 V qua relay kênh 1
constexpr uint8_t DOOR_SERVO_PIN = 18;  // Servo MG90S, cấp nguồn 5 V riêng
constexpr uint8_t HELP_LED_PIN = 33;
constexpr uint8_t BUZZER_RELAY_PIN = 27; // Còi chủ động 5 V qua relay kênh 2
constexpr uint8_t RELAY_ON = LOW;
constexpr uint8_t RELAY_OFF = HIGH;
constexpr int DOOR_LOCK_ANGLE = 0;
constexpr int DOOR_UNLOCK_ANGLE = 90;
constexpr unsigned long ALARM_DURATION_MS = 10000;
constexpr unsigned long BLINK_INTERVAL_MS = 250;

WebServer server(80);
Servo doorServo;
bool lightOn = false;
bool fanOn = false;
bool doorUnlocked = false;
bool alarmOn = false;
bool beepOn = false;
unsigned long beepStartedAt = 0;
bool helpLedOn = false;
unsigned long alarmStartedAt = 0;
unsigned long lastBlinkAt = 0;
unsigned long lastWifiAttemptAt = 0;
bool wifiWasConnected = false;

void setLight(bool on) {
  lightOn = on;
  digitalWrite(LIGHT_PIN, on ? HIGH : LOW);
}

void setFan(bool on) {
  fanOn = on;
  digitalWrite(FAN_RELAY_PIN, on ? RELAY_ON : RELAY_OFF);
}

void setDoor(bool unlocked) {
  doorUnlocked = unlocked;
  doorServo.write(unlocked ? DOOR_UNLOCK_ANGLE : DOOR_LOCK_ANGLE);
}

void setAlarm(bool on) {
  beepOn = false;
  alarmOn = on;
  alarmStartedAt = millis();
  lastBlinkAt = alarmStartedAt;
  helpLedOn = on;
  digitalWrite(HELP_LED_PIN, on ? HIGH : LOW);
  digitalWrite(BUZZER_RELAY_PIN, on ? RELAY_ON : RELAY_OFF);
}

String statusJson() {
  unsigned long remaining = 0;
  if (alarmOn) {
    const unsigned long elapsed = millis() - alarmStartedAt;
    if (elapsed < ALARM_DURATION_MS) remaining = ALARM_DURATION_MS - elapsed;
  }
  String json = "{\"light\":\"";
  json += lightOn ? "on" : "off";
  json += "\",\"fan\":\"";
  json += fanOn ? "on" : "off";
  json += "\",\"door\":\"";
  json += doorUnlocked ? "unlocked" : "locked";
  json += "\",\"alarm\":\"";
  json += alarmOn ? "on" : "off";
  json += "\",\"alarm_remaining_ms\":";
  json += remaining;
  json += "}";
  return json;
}

void sendStatus() {
  server.send(200, "application/json; charset=utf-8", statusJson());
}

void badRequest(const char *allowed) {
  server.send(400, "text/plain; charset=utf-8", String("Invalid state; use ") + allowed);
}

void setupRoutes() {
  server.on("/beep", HTTP_GET, []() {
    if (!alarmOn) {
      beepOn = true;
      beepStartedAt = millis();
      digitalWrite(BUZZER_RELAY_PIN, RELAY_ON);
    }
    sendStatus();
  });
  server.on("/status", HTTP_GET, sendStatus);
  server.on("/light", HTTP_GET, []() {
    const String state = server.arg("state");
    if (state == "on") setLight(true);
    else if (state == "off") setLight(false);
    else { badRequest("on|off"); return; }
    sendStatus();
  });
  server.on("/fan", HTTP_GET, []() {
    const String state = server.arg("state");
    if (state == "on") setFan(true);
    else if (state == "off") setFan(false);
    else { badRequest("on|off"); return; }
    sendStatus();
  });
  server.on("/door", HTTP_GET, []() {
    const String state = server.arg("state");
    if (state == "unlock") setDoor(true);
    else if (state == "lock") setDoor(false);
    else { badRequest("unlock|lock"); return; }
    sendStatus();
  });
  server.on("/alarm", HTTP_GET, []() {
    const String state = server.arg("state");
    if (state == "on") setAlarm(true);
    else if (state == "off") setAlarm(false);
    else { badRequest("on|off"); return; }
    sendStatus();
  });
  server.on("/", HTTP_GET, []() {
    server.send(200, "text/html; charset=utf-8", R"HTML(
<!doctype html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#0b1221">
<title>Điều khiển nhà thông minh | ASL Home</title>
<style>
:root{color-scheme:dark;--bg:#0b1221;--panel:#172236;--line:#2c3a51;--text:#f2f7ff;--muted:#a6b5ca;--mint:#5ce1be;--amber:#ffc979;--red:#ff7e86}
*{box-sizing:border-box}
body{margin:0;min-height:100vh;background:radial-gradient(circle at 85% 0%,#183d49 0%,transparent 35%),linear-gradient(160deg,#0b1221,#111b2c);font:16px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif;color:var(--text)}
button{font:inherit;cursor:pointer}
button:focus-visible{outline:3px solid var(--amber);outline-offset:3px}
.wrap{max-width:1060px;margin:auto;padding:26px 22px 46px}
header,.brand,.connection,.card-top,.card-head,.footer{display:flex;align-items:center}
header,.card-top,.footer{justify-content:space-between}
header{gap:20px;padding-bottom:25px;border-bottom:1px solid var(--line)}
.brand{gap:12px;font-weight:800;letter-spacing:.02em}
.brand-mark{display:grid;place-items:center;width:38px;height:38px;border-radius:12px;background:var(--mint);color:#0b2430;font-size:21px}
.brand small{display:block;color:var(--muted);font-size:11px;font-weight:600;letter-spacing:.18em}
.connection{gap:8px;padding:8px 13px;border:1px solid var(--line);border-radius:999px;background:#172438;color:var(--muted);font-size:13px;white-space:nowrap}
.dot{width:8px;height:8px;border-radius:50%;background:var(--amber);box-shadow:0 0 0 4px #ffc97922}
.connection.online .dot{background:var(--mint);box-shadow:0 0 0 4px #5ce1be22}
.connection.offline .dot{background:var(--red);box-shadow:0 0 0 4px #ff7e8622}
.hero{padding:34px 0 30px}.eyebrow{margin:0 0 10px;color:var(--mint);font-size:12px;font-weight:800;letter-spacing:.18em;text-transform:uppercase}
h1{margin:0;font-size:clamp(30px,5vw,46px);line-height:1.12;letter-spacing:-.04em}
.hero p:last-child{max-width:660px;margin:13px 0 0;color:var(--muted)}
.notice{display:none;padding:12px 16px;margin:0 0 20px;border:1px solid #ff7e8655;border-radius:13px;background:#ff7e8615;color:#ffd2d5}
.notice.show{display:block}
.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px}
.card{position:relative;overflow:hidden;min-height:218px;padding:23px;border:1px solid var(--line);border-radius:20px;background:linear-gradient(145deg,#1b2a3d,#121d2f);box-shadow:0 14px 32px #03091224}
.card:before{content:"";position:absolute;inset:0 0 auto;height:3px;background:var(--accent)}
.card[data-card="light"]{--accent:var(--amber)}
.card[data-card="fan"]{--accent:#88b9ff}
.card[data-card="door"]{--accent:var(--mint)}
.card[data-card="alarm"]{--accent:var(--red)}
.card-head{gap:14px}.icon{display:grid;place-items:center;flex:none;width:48px;height:48px;border-radius:15px;background:color-mix(in srgb,var(--accent) 15%,transparent);color:var(--accent)}
.icon svg{width:25px;height:25px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
h2{margin:0;font-size:19px;letter-spacing:-.02em}.subtitle{margin:2px 0 0;color:var(--muted);font-size:13px}
.state{margin:20px 0 16px;color:var(--muted);font-size:13px}.state strong{display:block;margin-top:2px;color:var(--text);font-size:20px}
.card.active .state strong{color:var(--accent)}
.actions{display:flex;gap:10px}
.actions button{flex:1;min-height:42px;border:1px solid #43546a;border-radius:10px;background:#24344a;color:var(--text);font-weight:700;transition:background .15s,transform .15s}
.actions button:hover{background:#344861;transform:translateY(-1px)}
.actions button.selected{border-color:var(--accent);background:color-mix(in srgb,var(--accent) 18%,#24344a);color:var(--accent)}
.actions button:disabled{opacity:.55;cursor:wait;transform:none}
.timer{height:5px;margin:-5px 0 14px;border-radius:8px;background:#39445a;overflow:hidden}
.timer span{display:block;height:100%;width:0;background:var(--red);transition:width .3s}
.footer{gap:12px;margin-top:24px;color:var(--muted);font-size:13px}
@media(max-width:660px){.wrap{padding:19px 15px 32px}.hero{padding:28px 0 24px}.grid{grid-template-columns:1fr;gap:13px}.card{min-height:0;padding:20px}.footer{display:block}.footer span{display:block;margin-top:5px}}
</style>
</head>
<body>
<main class="wrap">
  <header>
    <div class="brand"><span class="brand-mark">⌂</span><span>ASL HOME<small>SMART CONTROL</small></span></div>
    <div class="connection" id="connection" role="status"><span class="dot"></span><span id="connectionText">Đang kết nối</span></div>
  </header>
  <section class="hero">
    <p class="eyebrow">Bảng điều khiển · ESP32</p>
    <h1>Ngôi nhà trong tầm tay.</h1>
    <p>Điều khiển thiết bị trực tiếp và theo dõi trạng thái cập nhật mỗi giây.</p>
  </section>
  <div class="notice" id="notice" role="alert"></div>
  <section class="grid" aria-label="Thiết bị">
    <article class="card" data-card="light">
      <div class="card-head"><span class="icon"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 18h6m-5 3h4M8 14c-1.3-1.1-2-2.6-2-4a6 6 0 0 1 12 0c0 1.4-.7 2.9-2 4-.7.6-1 1.5-1 2H9c0-.5-.3-1.4-1-2Z"/></svg></span><div><h2>Đèn</h2><p class="subtitle">Chiếu sáng</p></div></div>
      <p class="state">Trạng thái<strong id="lightState">Đang tải...</strong></p>
      <div class="actions"><button type="button" data-device="light" data-state="on">Bật đèn</button><button type="button" data-device="light" data-state="off">Tắt đèn</button></div>
    </article>
    <article class="card" data-card="fan">
      <div class="card-head"><span class="icon"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="2"/><path d="M12 10c-2-3-2-7 1-7 2 0 3 3 2 7m-1 2c3-2 7-2 7 1 0 2-3 3-7 2m-2-1c2 3 2 7-1 7-2 0-3-3-2-7m1-2c-3 2-7 2-7-1 0-2 3-3 7-2"/></svg></span><div><h2>Quạt</h2><p class="subtitle">Thông gió</p></div></div>
      <p class="state">Trạng thái<strong id="fanState">Đang tải...</strong></p>
      <div class="actions"><button type="button" data-device="fan" data-state="on">Bật quạt</button><button type="button" data-device="fan" data-state="off">Tắt quạt</button></div>
    </article>
    <article class="card" data-card="door">
      <div class="card-head"><span class="icon"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 21V4l14-2v19H5Zm9-9h.01M19 21h2"/></svg></span><div><h2>Cửa mô hình</h2><p class="subtitle">Servo MG90S</p></div></div>
      <p class="state">Trạng thái<strong id="doorState">Đang tải...</strong></p>
      <div class="actions"><button type="button" data-device="door" data-state="unlock">Mở cửa</button><button type="button" data-device="door" data-state="lock">Đóng cửa</button></div>
    </article>
    <article class="card" data-card="alarm">
      <div class="card-head"><span class="icon"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9Zm-8 12a2 2 0 0 0 4 0M3 6l2-2m16 2-2-2"/></svg></span><div><h2>HELP</h2><p class="subtitle">Cảnh báo 10 giây</p></div></div>
      <p class="state">Trạng thái<strong id="alarmState">Đang tải...</strong></p>
      <div class="timer" aria-hidden="true"><span id="alarmProgress"></span></div>
      <div class="actions"><button type="button" data-device="alarm" data-state="on">Bật HELP</button><button type="button" data-device="alarm" data-state="off">Tắt HELP</button></div>
    </article>
  </section>
  <div class="footer"><span>Dữ liệu lấy trực tiếp từ ESP32 trong mạng Wi-Fi nội bộ.</span><span id="updated">Chưa cập nhật</span></div>
</main>
<script>
const connection=document.getElementById('connection');
const connectionText=document.getElementById('connectionText');
const notice=document.getElementById('notice');
const buttons=document.querySelectorAll('[data-device]');
let sending=false;
function showError(message){notice.textContent=message;notice.classList.add('show')}
function clearError(){notice.textContent='';notice.classList.remove('show')}
function render(s){
  const values={light:s.light,fan:s.fan,door:s.door,alarm:s.alarm};
  const labels={
    light:s.light==='on'?'Đang bật':'Đang tắt',
    fan:s.fan==='on'?'Đang bật':'Đang tắt',
    door:s.door==='unlocked'?'Đang mở':'Đã đóng',
    alarm:s.alarm==='on'?'Đang cảnh báo · '+Math.ceil(s.alarm_remaining_ms/1000)+' giây':'Đã tắt'
  };
  for(const device of Object.keys(values)){
    const card=document.querySelector('[data-card="'+device+'"]');
    card.classList.toggle('active',values[device]==='on'||values[device]==='unlocked');
    document.getElementById(device+'State').textContent=labels[device];
  }
  document.getElementById('alarmProgress').style.width=Math.max(0,Math.min(100,s.alarm_remaining_ms/100))+'%';
  for(const button of buttons){
    const selected=button.dataset.state===values[button.dataset.device];
    button.classList.toggle('selected',selected);
    button.setAttribute('aria-pressed',selected?'true':'false');
  }
  document.getElementById('updated').textContent='Cập nhật lúc '+new Date().toLocaleTimeString('vi-VN');
}
async function refresh(){
  try{
    const response=await fetch('/status',{cache:'no-store'});
    if(!response.ok)throw Error('HTTP '+response.status);
    render(await response.json());
    connection.className='connection online';
    connectionText.textContent='ESP32 đã kết nối';
    clearError();
  }catch(error){
    connection.className='connection offline';
    connectionText.textContent='Mất kết nối';
    showError('Không đọc được trạng thái ESP32. Kiểm tra Wi-Fi và thử lại.');
  }
}
async function send(device,state){
  if(sending)return;
  sending=true;
  for(const button of buttons)button.disabled=true;
  try{
    const response=await fetch('/'+device+'?state='+state,{cache:'no-store'});
    if(!response.ok)throw Error('HTTP '+response.status);
    render(await response.json());
    clearError();
  }catch(error){
    showError('Gửi lệnh thất bại: '+error.message);
  }finally{
    sending=false;
    for(const button of buttons)button.disabled=false;
  }
}
document.addEventListener('click',event=>{
  const button=event.target.closest('button[data-device]');
  if(button)send(button.dataset.device,button.dataset.state);
});
async function poll(){await refresh();setTimeout(poll,1000)}
poll();
</script>
</body></html>
)HTML");
  });
  server.onNotFound([]() { server.send(404, "text/plain", "Not found"); });
}

void setup() {
  Serial.begin(115200);
  // Đặt relay về mức tắt trước khi cấu hình GPIO thành đầu ra.
  digitalWrite(FAN_RELAY_PIN, RELAY_OFF);
  digitalWrite(BUZZER_RELAY_PIN, RELAY_OFF);
  pinMode(FAN_RELAY_PIN, OUTPUT);
  pinMode(BUZZER_RELAY_PIN, OUTPUT);
  pinMode(LIGHT_PIN, OUTPUT);
  pinMode(HELP_LED_PIN, OUTPUT);
  setLight(false);
  setFan(false);
  setAlarm(false);

  doorServo.setPeriodHertz(50);
  doorServo.attach(DOOR_SERVO_PIN, 500, 2400);
  setDoor(false);

  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  Serial.print("Connecting to Wi-Fi");
  for (int i = 0; i < 30 && WiFi.status() != WL_CONNECTED; ++i) {
    delay(500);
    Serial.print('.');
  }
  Serial.println();
  setupRoutes();
  server.begin();
  if (WiFi.status() == WL_CONNECTED) {
    Serial.print("ESP32 IP: ");
    Serial.println(WiFi.localIP());
    wifiWasConnected = true;
  } else {
    Serial.println("Wi-Fi unavailable; reconnecting in loop()");
  }
}

void loop() {
  server.handleClient();
  const unsigned long now = millis();
  if (beepOn && now - beepStartedAt >= 200) {
    beepOn = false;
    digitalWrite(BUZZER_RELAY_PIN, alarmOn ? RELAY_ON : RELAY_OFF);
  }
  const bool wifiConnected = WiFi.status() == WL_CONNECTED;
  if (wifiConnected && !wifiWasConnected) {
    Serial.print("ESP32 IP: ");
    Serial.println(WiFi.localIP());
  }
  wifiWasConnected = wifiConnected;
  if (alarmOn) {
    if (now - alarmStartedAt >= ALARM_DURATION_MS) {
      setAlarm(false);
    } else if (now - lastBlinkAt >= BLINK_INTERVAL_MS) {
      lastBlinkAt = now;
      helpLedOn = !helpLedOn;
      digitalWrite(HELP_LED_PIN, helpLedOn ? HIGH : LOW);
    }
  }
  if (!wifiConnected && now - lastWifiAttemptAt >= 10000) {
    lastWifiAttemptAt = now;
    WiFi.reconnect();
  }
}
