# Kindle Touch 日曆電台

針對二手電子紙閱讀器做的 Maker 專案：行事曆、網路收音機與氣象台。

## 適合 Maker 改造的二手電子書閱讀器

**想沿用本專案的觸控介面和內建喇叭，優先找 Kindle Touch D01200。** 請賣家拍機背型號及「設定 → 裝置資訊」畫面，確認韌體為 `5.3.7.3 (271528 002)`。Windows 維護中心目前只支援這個組合，裝置還須已安裝本專案才能透過維護中心更新。購買前可先看[實機紀錄](#kindle-實機紀錄)與[實機限制](#實機得知的限制)。

若只想做月曆、氣象或智慧家庭看板，可依手邊的二手機型選擇下列做法。除第一列外，其餘都是其他專案的案例，本專案尚未在這些機型上驗證。看板能顯示資訊，也不代表能用內建喇叭播放電台。

| 二手搜尋關鍵字 | 適合的用途 | 選購與改造重點 |
| --- | --- | --- |
| **Kindle Touch D01200**（第四代、K5） | 觸控日曆、鬧鐘、收音機 | 本專案以 600 × 800 直向畫面設計。驗機時請拔掉耳機，用內建播放器試播本機 MP3。網路電台另需驗證原生播放環境。 |
| **Kindle 4 NT**（非觸控版） | 用實體按鍵換城市的氣象台 | [yakwd](https://github.com/petervflocke/yakwd) 有此機型的測試紀錄。賣場若只寫「Kindle 4」，先看正面按鍵照片，避免與 Touch 混淆。 |
| **Kindle Paperwhite 3**（PW3） | 以瀏覽器顯示氣象看板 | [kindle-weather-dashboard](https://github.com/matopeto/kindle-weather-dashboard) 列有 PW3 測試紀錄。先試目標網頁的中文顯示和重新整理。 |
| **Kobo Mini** | 小型桌面看板 | [TRMNL Kobo](https://github.com/usetrmnl/trmnl-kobo) 列有此機型。適合精簡為時間、日期與單日天氣，先確認小字是否看得清楚。 |
| **Kobo Clara HD**（[N249](https://help.kobo.com/hc/en-us/articles/360019127253-Kobo-Clara-HD)） | 月曆、氣象或智慧家庭看板 | [TRMNL Kobo](https://github.com/usetrmnl/trmnl-kobo) 有 Clara HD 的顯示設定。也可參考 [Kobo Clara 智慧家庭看板](https://github.com/peterpeerdeman/kobo-domotics-dashboard) 的橫向排版。 |

### 二手驗機清單

- **螢幕與操作**　請賣家切換全白、深色及文字頁並完整刷新，檢查固定線條或不更新的區塊。觸控機測四角，按鍵機逐一測翻頁鍵。
- **連線與供電**　確認 Wi-Fi 可連線、USB 可傳檔，拔線後能持續運作。若要常駐顯示，先測休眠、喚醒及斷電重啟後能否回到看板。
- **韌體與隱私**　請賣家遮住序號、帳號和 MAC 位址。核對實際版本與目標專案需求後，再決定是否購入。舊案例不保證目前的韌體、網頁或電台仍相容。

## Windows 維護中心

雙擊 [Start-Kindle.cmd](Start-Kindle.cmd)，或在專案目錄執行 `.\Start-Kindle.cmd`。需要 Python 3.10 以上版本，第一次執行會在專案的 `.venv` 安裝相依套件。瀏覽器會開啟 [localhost:8765](http://localhost:8765/)。保持啟動視窗開啟，完成後按 Ctrl+C 結束。若已啟動，重複雙擊會開啟現有服務。若連接埠被占用，可執行 `.\.venv\Scripts\python.exe station_server.py --port 8764 --open`。

1. 用「桌面操作」測試介面。「電台管理」修改正式清單後，按「重新建置預覽」，再用滑鼠檢查「Kindle 預覽」。預覽顯示 600 × 800 的建置檔，電量、Wi-Fi、喇叭、觸控與電子紙刷新仍要在 Kindle 驗證。瀏覽器的私人記事與偏好只留在電腦上。
2. 將已安裝本專案的 Kindle Touch 接到 Windows，使用 **USB 儲存模式**，按「重新偵測」。只支援單一磁碟標籤為 Kindle、韌體為 5.3.7.3 (271528 002) 的裝置。USBNetwork 網卡模式沒有磁碟，需要切回儲存模式。複製檔案不依賴 SSH。
3. 核對磁碟代號、程式版本和電台數。「上傳到 Kindle」→「備份並上傳」會用建置清單取代裝置的電台清單，不會自動合併。若根目錄有 `.bin` 更新檔或已有 `meishan/restart` 標記，請先處理該更新，切勿手動重啟。
4. 維護中心會先將即將替換的程式檔備份至 `%USERPROFILE%\KindleBackups\K5-update-…`，逐檔核對 SHA-256，再上傳並驗證。只有成功後才建立 `meishan/restart`。不覆寫書籍、偏好、記錄檔或 USBNetwork。若更新中斷，請先檢查回報的復原狀態及備份，勿直接重啟。
5. 顯示上傳已驗證後，從 Windows 安全退出磁碟、拔線並等候自動重啟。先確認 Kindle 上的版本與選台，再測試操作。

### 檢查自動重啟

開機後，`emergency.sh` 分別啟動更新監控、電源管理與畫面監看。更新監控每 5 秒檢查一次，USB 儲存模式期間暫停讀取。電源管理維持每 30 秒檢查一次。新監控程式要在下一次開機才會載入。

- `meishan/boot.log` 記錄最近一次開機、三個程序的 PID 和日曆啟動結果。
- `meishan/restart.log` 記錄監控啟動、每約 10 分鐘的存活訊號、偵測到的 USB 儲存區恢復、重啟請求及指令返回碼。開機時若發現先前的重啟標記，會清除一次，避免循環重啟。
- 測試成功須確認重啟請求後出現新的開機紀錄及監控啟動紀錄。僅有標記消失或指令返回成功不足以證明裝置重啟。

**目前進度**　Kindle Touch 已越獄，開機後自動進入本專案畫面。越獄版 v.0.4.0 有真實電量、29 個網路電台、鳥叫與蟲鳴鬧鐘。使用者已在實機試用 v.0.4.0，回報全部正常。

**下次從這裡開始**　Google 日曆（唯讀）尚未開始。電台如果失效，先看 Kindle 上的 `meishan/radio.log`，再到 [stations.json](kindle_app/stations.json) 換網址。電台長時間連續播放尚未測試。

## 開發進度

兩套介面共用設計，但程式碼分開維護。越獄版由免越獄版的 `kindle.html` 產生。

| 版本 | 入口與用途 | 已完成 |
| --- | --- | --- |
| Kindle 越獄版 v.0.4.0 | [kindle.html](kindle.html) 經 [build_kindle_app.py](build_kindle_app.py) 產生 `dist/`，複製到 Kindle 執行 | 開機自動啟動、電量、直接更新天氣、電台、音量、鬧鐘 |
| Kindle 免越獄版 v.0.2.0 | [kindle.html](kindle.html) 經 [build_touch.py](build_touch.py) 產生 `touch.html`，由 [touch_server.py](touch_server.py) 提供 | 翻頁鐘、農曆、月曆、放大檢視、抬頭與語系、行程記事、天氣、選台 |
| 桌面 v.0.1.10 | [gallery.html](gallery.html) 與 [index.html](index.html) | 六種畫面預覽、抬頭字型設定、電台與天氣介面 |

- 預設抬頭為「大南五甲邦基師」。[clock_icons.py](clock_icons.py) 將預設楷書和氣象圖示轉成圖片，其他抬頭字型依裝置支援而定。
- 在 Kindle 首頁點時鐘會隱藏月曆，標題列以下改為時鐘 3/5（大字時間加小字日期）、電台 1/5、天氣 1/5，再點一次恢復。選擇會保留到下次開機。「設定」可將放大的時鐘改成圓形掛鐘，預設為數字鐘。
- 播放時，播放鈕右側顯示電台隨聲音送出的節目或曲名；Podcast 顯示製作更新檔時的集數名稱。電台沒有提供時留白。名稱來自外部，只當文字顯示。
- 首頁收音機下方有五個圖示，一次只能選一個，再點一次取消，選擇會保留。放大時鐘時不顯示這排圖示，但設定仍有效。
  - **時鐘加公事包：** 只在週一至週五 08:00–12:00 和 13:30–17:00 播放。按 ▶ 後，時間外會顯示「等待 08:00」之類的字樣，時間到自動播放，直到按下停止。重新開機或接過 USB 後要再按一次 ▶。
  - **圓餅 1 到 4：** 播放 1 到 4 小時後自動停止。換台、調音量或鬧鐘響鈴不會重新計時；停止後再按 ▶ 才重新計時。
- 左上角電量旁顯示估計的剩餘時數。「開收音機」和「沒開」分開記錄耗電速度，播放或停止時立即換成對應的時數。每種情況第一次要連續用掉約 4% 的電，期間顯示「估算中」；之後會記住速度，重新開機後也能立即顯示。充電時不顯示。
- 所有鬧鐘與整點報時都用鳥叫，不再提供蟲鳴選項。
- [cities.json](cities.json) 預設嘉義縣梅山鄉，另可選全台 22 縣市。預報顯示今天起四天的天氣與高低溫。電腦每小時嘗試更新資料，Kindle 頁面每 15 分鐘向電腦重新取資料。
- 行程與偏好存在各瀏覽器的本機儲存空間。變更主機網址或連接埠後，原資料可能不會顯示。Google 日曆同步未完成。
- 免越獄版的電台只是介面模擬，不會出聲。真正播放請用越獄版。

## Kindle 實機紀錄

裝置為 **Kindle Touch 第四代（K5，D01200）**，韌體 **5.3.7.3（271528 002）**，電子紙解析度 600 × 800。以下為既有測試紀錄，重新驗收時請記下版本與裝置端結果。

| 項目 | 結果與判讀 |
| --- | --- |
| USB | 曾掛載為 Windows D 槽，成功寫入並核對自製語音檔。每次重接須重新確認磁碟代號與 `system/version.txt`。 |
| 原生 MP3 Player | 使用者確認從 `music/ClockTest.mp3` 聽到正確中文語音。這項測試只驗證本機檔案與喇叭。 |
| 早期區網測試頁 | 伺服器收到 Kindle 的 `/` 與 `/event/ready`，確認網頁與 JavaScript 可運作。 |
| 瀏覽器音訊 | 三次回報 `/event/unsupported`，測試頁未找到可用的音訊播放方法。另有兩次 `/ClockTest.mp3` 請求，使用者確認沒聽到聲音。`/event/heard` 只是按鍵事件，不算播放成功。 |
| v.0.2.0 完整主畫面 | 電腦端已測跨年換月、設定、行程頁、選台與地區切換。當時新版紀錄只有 `local`，待確認 Kindle 實機排版、觸控、翻頁殘影及重新載入後的設定。 |
| 第三方執行環境 | 上次唯讀掃描 USB 可見範圍共 204 個項目，未見 KUAL、MPlayer、USBNetwork 或 extensions。USB 儲存模式看不到完整 Linux 系統，無法據此判定 Root 狀態。 |

越獄使用 NiLuJe 的 K5 JailBreak，未安裝 KUAL、MPlayer 或 USBNetwork。電腦只能透過 USB 傳檔與讀紀錄，沒有遠端終端機。

## 啟動與驗收

在專案根目錄開啟兩個 PowerShell 終端機，使用 Python 3.10 以上版本。先確認電腦與 Kindle 連在同一可信任的 IPv4 /24 區網。伺服器使用 HTTP，無登入機制，請勿公開到網際網路。

**終端機一**　安裝相依套件並持續產生頁面。若只建置一次，可改用 `python build_touch.py --once`。

```powershell
python -m pip install -r requirements.txt
python build_touch.py
```

**終端機二**　等候 `touch.html` 出現後執行。輸入電腦在該區網的 IPv4 位址，並將印出的網址輸入 Kindle 瀏覽器。若省略環境變數，預設只接受電腦本機連線。

```powershell
$env:KINDLE_HOST = Read-Host '請輸入電腦的區網 IPv4 位址'
Write-Output "http://${env:KINDLE_HOST}:8765/"
python touch_server.py
```

1. 若 Kindle 正處於 USB 儲存模式，先安全退出並拔線。從 Home → Menu → Experimental → Web Browser 開啟上方網址。
2. 確認版本與日期。按一次下月，再按上月。終端機二應出現 `Kindle /event/ready` 和 `Kindle /event/calendar`。以實機畫面核對年月、日期及底欄有沒有截斷。只看到 `local` 代表電腦端測試。
3. 點抬頭修改設定、重新整理確認保留。測試梅山與嘉義市切換、選台、行程記事及返回首頁。控制項有反應不代表音訊已連線。
4. 兩個程序都以 Ctrl+C 停止。請修改 `kindle.html`，直接修改 `touch.html` 會在下次產生時被覆蓋。

## 桌面預覽與電台管理

啟動維護中心後，在電腦開啟 [主畫面](http://127.0.0.1:8765/index.html) 或 [六頁總覽](http://127.0.0.1:8765/gallery.html)。管理服務只監聽本機 127.0.0.1。與免越獄版的 `touch_server.py` 同時使用時請指定不同連接埠。

1. 按「選台」→「[電台管理](http://127.0.0.1:8765/stations.html)」。按「播放中文語音範例」可試聽專案內的 ClockTest.mp3。按「帶入 WFMT 範例」可查看正式電台的網址格式。
2. 貼上公開的 HTTP 或 HTTPS 音訊直連網址，按「試播」。可填電台名稱、分類、地區。網址會明文存到專案，請勿使用含帳密或私人權杖的網址。
3. 按「加入待驗證」，資料寫入 `kindle_app/stations_pending.json`。展開待驗證電台，實際聽到聲音後按「確認實播」並確認，才會移入 `kindle_app/stations.json`。桌面瀏覽器能播放不保證 Kindle 也能播放。
4. 返回主畫面可看到更新的正式選台。管理服務不會自動覆寫實機。要更新 Kindle，請依下方步驟重新建置與安裝。

### 收藏與常聽電台排序

Kindle 播放器回報電台連線失敗時，依 ★ 收藏順序嘗試下一台，最後一台會接回第一台。非收藏台失敗時從第一台收藏開始。每輪每台只試一次，無收藏或全部失敗就停止。播放中不會定時換台，成功後若再次斷線，仍先重連原台。手動停止、鬧鐘和喇叭測試不會觸發換台。

選台時點 ☆ 加入收藏，點 ★ 取消。首頁播放器「選台」左邊的星星可直接收藏或取消目前的電台。收藏順序以加入時間為準，收藏台優先出現在各分類及上下台的播放順序中。重新開啟時優先預選第一個收藏台，不會自動開聲或中斷正在播放的電台。桌面和 Kindle 各自儲存收藏。


Kindle v.0.4.5 起，每次播放器確認播放時記一次。音量調整、同一次播放的重連、鬧鐘和測試音不會重複計次。再次開啟「選台」時，各分類按播放次數由多至少排列，同分依正式清單順序。有多個分類且有收聽紀錄時，最前面的「常聽」會列出跨分類最多六台。未收藏的電台依正式清單、待驗證清單的順序切換。

統計以電台名稱儲存在該裝置的本機儲存空間。改名後會另計。桌面模擬播放有獨立的排序，電台管理的試播和連線測試不影響排名。修改 `station_order.js` 後需重新建置。建置後可用 `node --test test_station_order.js` 驗證排序。

### 測試電台與處理異常

按「測試電台」會逐一檢查正式和待驗證清單的公開網址，只發送 HTTP HEAD，記錄時間、耗時、音訊格式或失敗原因。沒有格式資訊或不允許 HEAD 的來源會標為待試播。回應成功無法保證有聲音或長時間播放穩定。

「問題電台」列出本次連線失敗或尚未處理的播放問題。連線恢復會清除連線異常標記。瀏覽器試播已登錄的網址發生播放錯誤時會自動記錄，也能在電台列選擇「沒有聲音」或「播放中斷」後按「記錄問題」。播放問題須手動按「已恢復」才會解除。

每台的最近 20 筆事件及累計測試次數存於本機 `kindle_app/station_checks.json`，不納入 Git 或上傳到 Kindle。測試不會自動刪台。移除需展開問題電台並二次確認，至少保留一台正式電台。

## 越獄版

### 手動更新到 Kindle

建議優先使用上方 Windows 維護中心。手動更新前也需確認裝置型號與韌體、備份現有檔案，並確認根目錄沒有待安裝的 `.bin`。

```powershell
python build_kindle_app.py
```

1. 接上 USB，把 `dist/emergency.sh` 複製到 Kindle 根目錄，`dist/meishan/` 複製到根目錄的 `meishan/`。
2. 最後在 `meishan/` 建立名為 `restart` 的空檔案。退出 Kindle 並拔線後，它會自動重新啟動並載入新版。
3. 刪除根目錄的 `emergency.sh` 並重新啟動，就會回到原廠首頁。

### 組成

| 檔案 | 用途 |
| --- | --- |
| [emergency.sh](kindle_app/emergency.sh) | 越獄程式每次開機以 root 執行它。登錄並啟動畫面，開啟背景程式 |
| [radio.sh](kindle_app/radio.sh) | 播放電台、控制音量、準時響鈴。網頁只能選固定清單內的電台與固定指令 |
| [radio-stream](kindle_app/radio-stream) | 編譯好的 Rust 播放模組，原始碼在 [radio_stream/](radio_stream/)。無法執行時，`radio.sh` 會改用原本的播放方式 |
| [battery.sh](kindle_app/battery.sh)、[restart_watch.sh](kindle_app/restart_watch.sh) | 讀取電量、在日曆前景時防休眠、畫面程式消失時保存紀錄並重新開啟、更新後自動重新啟動 |
| [stations.json](kindle_app/stations.json) | 桌面選台和 Kindle 建置共用的正式清單 |
| [stations_pending.json](kindle_app/stations_pending.json) | 桌面和 Kindle 均可選播，清單與播放狀態標示「待驗證」 |
| [make_sounds.py](kindle_app/make_sounds.py) | 以程式合成鳥叫與蟲鳴，不使用錄音。重新產生才需要 numpy 與 ffmpeg |

### 播放模組與當機紀錄

v.0.4.9 起，電台由 Rust 模組下載並交給系統內建的 `gst-launch-0.10` 解碼。介面沒有改變，鬧鐘和測試音仍用原本的方式播放。使用者曾回報播放時畫面和聲音一起停住，**原因尚未證實**，這個版本用來降低負擔並留下紀錄，還沒有在實機驗收。

- 下載緩衝依剩餘記憶體在 64 到 512 KB 之間調整。緩衝滿了就暫停下載。
- 播放 10 秒後記下當時的記憶體作為基準。可用記憶體低於 6 MB 且不到基準的一半，持續 3 秒就停止播放。解碼器超過 48 MB 且增加一倍以上時會重新啟動。平常記憶體就偏低但穩定時，不會因此停止。門檻是估計值，請依實機紀錄調整 [main.rs](radio_stream/src/main.rs)。
- 新模組完全沒有聲音就失敗時，該次播放會改用原本的播放方式再試一次，原因記在 `radio.log`。
- 播放程式的優先順序低於畫面。記憶體用盡時，系統會優先結束播放程式。
- 分段電台（HLS）不再用 `od`、`awk`、`sh` 逐位元組轉換。強制停止時，解碼器會一起結束。

再次當機時，重新啟動後接上 USB，查看 `meishan/radio.log` 和 `radio.1.log` 到 `radio.3.log`（保留最近 3 次有開台的紀錄）。播放時每分鐘記一次：

| 紀錄 | 判讀 |
| --- | --- |
| `MemFree` 與 `free=` 持續下降 | 記憶體不足。再看 `page:`（畫面）或 `decoder=`（解碼器）是誰在增加 |
| `page silent`，但之後仍有新紀錄 | 只有畫面停住 |
| 紀錄突然中斷，之前的數字都正常 | 較像驅動程式或系統卡死，播放模組無法解決 |

修改原始碼後重新編譯：

```powershell
rustup target add armv7-unknown-linux-musleabi
cd radio_stream
cargo build --release --target armv7-unknown-linux-musleabi
Copy-Item target/armv7-unknown-linux-musleabi/release/radio-stream ../kindle_app/radio-stream
```

`radio_stream/test_faults.py` 在 Linux 或 WSL 模擬斷線、錯誤網址、低記憶體和解碼器異常，用法是 `python3 test_faults.py <Linux 版執行檔>`。

### 畫面程式消失時的紀錄與自動重開

v.0.5.1 起，`restart_watch.sh` 每秒確認日曆的畫面程式（`mesquite`）是否還在。它消失時，先保存當時的系統紀錄，再判斷是否重開。實機已能認出畫面程式，**自動重開還沒有在實機驗收。**

- **會重開：** 約 10 秒後最前面仍是日曆，但畫面程式不在。直接開啟沒有反應時，會先回 Kindle 首頁再開啟。每小時最多 3 次。電台不會中斷，畫面會接回正在播放的電台。
- **不會重開：** 最前面已是首頁、書籍或設定，或裝置在休眠、USB 儲存模式。當掉後若由系統自行回到首頁，目前無法和使用者按 Home 區分，所以只留紀錄。
- **幫不上忙：** 畫面程式還在但沒有反應，或整台 Kindle 卡死。

| 紀錄 | 內容 |
| --- | --- |
| `meishan/page.log` | 每次事件一行，包含消失當下與之後的最前面程式（`front=`）。開機後應出現 `watching page process`，沒有就代表認不出日曆的程式，不會自動重開 |
| `meishan/page-crash.1.log` 到 `page-crash.3.log` | 日曆在最前面時消失，最近 3 次的系統紀錄 |
| `meishan/page-closed.log` | 最前面是其他程式時結束，只留最近 1 次 |

系統紀錄可能含有序號、Wi-Fi 名稱或帳號資料。只留在自己的裝置，不要提交或分享。

### 防休眠與喚醒驗收

v.0.4.6 以後，日曆在前景時每 30 秒檢查一次防休眠設定，必要時重新套用，同時重設閒置計時器。偵測到休眠或 USB 切換後，若先前正在顯示日曆、現在已醒來且停在 Kindle 首頁，會嘗試開啟日曆一次。從日曆右上角點 Wi-Fi 進入系統設定後，按 Home 回到 Kindle 首頁會自動返回日曆一次。若先回到日曆或切換到閱讀器，這次自動返回就會取消。平常按 Home 仍可離開日曆。這個功能不會強制喚醒已休眠的裝置。

保持喚醒會增加耗電，長時間使用建議接一般充電器。若要保留系統自動休眠，將 `kindle_app/emergency.sh` 的 `KEEP_AWAKE` 設為 `0`，再建置、更新及重新啟動。

安裝後確認顯示 v.0.4.6 或更新版本，拔線並靜置至少 20 分鐘，確認時間仍在前進。若再次退出，記下時間，再連接 USB 查看 `meishan/boot.log` 和 `meishan/power.log`。後者只記狀態變化，`prevent=1` 代表已讀回防休眠開關，`timer_rc=0` 代表重設計時器的命令執行成功。

### 收音機與 Wi-Fi 休眠

v.0.5.10 起，日曆在最前面且收音機停止滿 2 分鐘，`radio.sh` 會關閉 Wi-Fi，右上角顯示「Wi-Fi 休眠」，同時把檢查操作的間隔由 1 秒放慢為 2 秒。畫面和鬧鐘照常運作，鬧鐘使用 Kindle 內的音檔，不需要 Wi-Fi。**電腦端已測試，實機的 Wi-Fi 開關與省電效果尚未驗收。**

- **定時優先：** 工作時間定時在等待期間讓 Wi-Fi 休眠，08:00 和 13:30 前 2 分鐘先連線，時間到自動播放。1 到 4 小時定時播放期間保持連線，停止滿 2 分鐘後才休眠。
- **非工作時段手動播放：** v.0.5.11 起，設了工作時間定時，在時段外從「☰ 選台」點電台會立刻連線播放；按 ▶ 則照舊等待時段開始。手動播放會持續到使用者停止；若一直播到工作時段，之後就照定時在時段結束時停止。
- **自動開啟：** 按 ▶、點右上角 Wi-Fi、切換到書籍或其他程式時，會重新開啟 Wi-Fi。休眠時按 ▶ 要多等幾秒連線。
- **圖示更新：** v.0.5.11 起，收音機狀態一改變就重讀 Wi-Fi 狀態；其他時候每 30 秒更新一次。
- **天氣：** 每小時開啟一次，收到預報就關閉，最多等 3 分鐘。
- **連線異常：** 開啟後 30 秒仍未連上會再開關一次。Wi-Fi 原本就沒連上，或已由使用者關閉時，不會介入。
- **停用：** 將 `kindle_app/radio.sh` 的 `SAVE_WIFI` 設為 `0`，再建置及更新。
- 若在休眠時移除本專案，請到 Kindle 的「設定」自行開啟 Wi-Fi。一般重新啟動會自動恢復。

驗收時先看 `meishan/radio.log` 是否依序出現 `wifi off`、`wifi on: radio` 和 `wifi connected`。出現 `wifi came back by itself` 代表系統曾自行連線，程式會再關閉。

### 實機得知的限制

- 切換畫面後，視窗尺寸可能改變，讓整頁偏右（v.0.5.1 使用者回報，原因從程式推斷）。v.0.5.2 起，頁面固定靠齊螢幕，開啟 2 秒後就沿用當時的尺寸；實機紀錄中，首頁、從鬧鐘返回和放大的時鐘都已置中。實際位置記在 Kindle 的 localStorage `mslayout`，每筆依序為：畫面、視窗寬、視窗高、螢幕寬、頁面寬、內容寬、捲動量、整頁左右邊、時鐘左右邊、縮放千分比，v.0.5.4 起再加時間數字上下邊、電台頂端、天氣頂端、電台與天氣的內容高度。`msparts0`（首頁）與 `msparts1`（放大）另記各元件的左、上、右、下。
- 系統內建 `gst-launch-0.10` 能解 MP3 與 AAC，但不能自己連網，所以由 `curl` 抓取後交給它播放。
- 舊版 `curl` 無法驗證部分 HTTPS 憑證，優先使用電台提供的公開 HTTP 音訊網址。
- 內建工具是 BusyBox 1.17.1，沒有 `hexdump`，也不支援 `head -c` 與 `grep -E`。分段傳送的電台（HLS）改用 `od` 或 `cmp` 取出聲音。
- 用 `amixer` 改喇叭音量只會改數字，聲音不變。[核心驅動](https://github.com/katadelos/linux-2.6.31-lab126/blob/master/sound/soc/codecs/wm8962.c)需要另外的更新位元，因此改寫 `/sys` 下的 `wm8962_codec_diags_volume`。

原始電台清單參考 [Radio Browser](https://www.radio-browser.info/)。電台網址可能隨時變更，請以實際收聽結果為準。

## 資料與素材

天氣來自 [Open-Meteo](https://open-meteo.com/)。內附霞鶩文楷繁體及 [OFL 授權](OFL.txt)。`ClockTest.mp3` 和 `radio-test.wav` 為自製語音測試素材。請勿提交私人行程、裝置序號、認證資料、區網位址、執行紀錄或產生的天氣快取。

## 授權

[![創用 CC 姓名標示-非商業性-相同方式分享](cc-by-nc-sa.png)](https://creativecommons.org/licenses/by-nc-sa/4.0/deed.zh-hant)

本專案的程式、文件、圖片與 3D 模型採用[創用 CC 姓名標示-非商業性-相同方式分享 4.0 國際授權](https://creativecommons.org/licenses/by-nc-sa/4.0/deed.zh-hant)（CC BY-NC-SA 4.0）。使用時請標示作者 panggihsieh 並附上本專案連結，不得用於商業目的，改作後須以相同授權分享。

[打字機支架](rack/typewriter/README.md)改作自 Artem Novichkov 的 [Typewriter Kindle & E-Reader Stand](https://www.printables.com/model/1886726-typewriter-kindle-e-reader-stand)（CC BY-NC-SA 4.0），使用時請一併標示原作者。

霞鶩文楷字型仍採用 [SIL OFL 1.1](OFL.txt)，不受此授權限制。電台節目、天氣資料與商標屬於各自的權利人。詳見 [LICENSE](LICENSE)。
