# Kindle Touch 日曆電台

**目前進度**　Kindle Touch 已越獄，開機後自動進入本專案畫面。越獄版 v.0.4.0 有真實電量、29 個網路電台、鳥叫與蟲鳴鬧鐘。實機已聽到喇叭播放測試語音、Classic FM 和中廣流行網（v.0.3.0）。

**下次從這裡開始**　v.0.4.0 已在電腦測試通過，**實機待確認**：音量鍵是否真的改變音量、分段傳送的 5 個電台、新增的電台、鬧鐘與整點報時。實機紀錄在 `D:\meishan\radio.log`。之後再做 Google 日曆（唯讀）。

## 開發進度

兩套介面共用設計，但程式碼分開維護。越獄版由免越獄版的 `kindle.html` 產生。

| 版本 | 入口與用途 | 已完成 |
| --- | --- | --- |
| Kindle 越獄版 v.0.4.0 | [kindle.html](kindle.html) 經 [build_kindle_app.py](build_kindle_app.py) 產生 `dist/`，複製到 Kindle 執行 | 開機自動啟動、電量、直接更新天氣、電台、音量、鬧鐘 |
| Kindle 免越獄版 v.0.2.0 | [kindle.html](kindle.html) 經 [build_touch.py](build_touch.py) 產生 `touch.html`，由 [touch_server.py](touch_server.py) 提供 | 翻頁鐘、農曆、月曆、放大檢視、抬頭與語系、行程記事、天氣、選台 |
| 桌面 v.0.1.10 | [gallery.html](gallery.html) 與 [index.html](index.html) | 六種畫面預覽、抬頭字型設定、電台與天氣介面 |

- 預設抬頭為「大南五甲邦基師」。[clock_icons.py](clock_icons.py) 將預設楷書和氣象圖示轉成圖片，其他抬頭字型依裝置支援而定。
- [cities.json](cities.json) 預設嘉義縣梅山鄉，另可選全台 22 縣市。預報顯示明天起三天的天氣、高低溫與估計日雨量。電腦每小時嘗試更新資料，Kindle 頁面每 15 分鐘向電腦重新取資料。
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

桌面設計預覽另用 `python -m http.server 8764 --bind 127.0.0.1`，在電腦開啟 [六頁總覽](http://127.0.0.1:8764/gallery.html)。這個網址僅供本機使用。

## 越獄版

### 更新到 Kindle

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
| [battery.sh](kindle_app/battery.sh)、[restart_watch.sh](kindle_app/restart_watch.sh) | 讀取電量、更新後自動重新啟動 |
| [stations.json](kindle_app/stations.json) | 電台清單：台灣 6 台、古典 12 台、New Age 8 台、大陸科技與財經 3 台 |
| [make_sounds.py](kindle_app/make_sounds.py) | 以程式合成鳥叫與蟲鳴，不使用錄音。重新產生才需要 numpy 與 ffmpeg |

### 實機得知的限制

- 系統內建 `gst-launch-0.10` 能解 MP3 與 AAC，但不能自己連網，所以由 `curl` 抓取後交給它播放。
- `curl` 無法驗證目前的 HTTPS 憑證，電台一律使用 HTTP 網址。
- 內建工具是 BusyBox 1.17.1，沒有 `hexdump`，也不支援 `head -c` 與 `grep -E`。分段傳送的電台（HLS）改用 `od` 或 `cmp` 取出聲音。
- 用 `amixer` 改喇叭音量只會改數字，聲音不變。[核心驅動](https://github.com/katadelos/linux-2.6.31-lab126/blob/master/sound/soc/codecs/wm8962.c)需要另外的更新位元，因此改寫 `/sys` 下的 `wm8962_codec_diags_volume`。

電台依 [Radio Browser](https://www.radio-browser.info/) 的收聽次數與可用性挑選，並非公認排名。每台都在電腦上以相同方式播放 10 秒以上並確認有聲音。電台網址可能隨時變更。

## 資料與素材

天氣來自 [Open-Meteo](https://open-meteo.com/)。內附霞鶩文楷繁體及 [OFL 授權](OFL.txt)。`ClockTest.mp3` 和 `radio-test.wav` 為自製語音測試素材。請勿提交私人行程、裝置序號、認證資料、區網位址、執行紀錄或產生的天氣快取。
