# Kindle Touch 日曆電台

**目前進度**　免越獄版 v.0.2.0 已在電腦瀏覽器驗證。Kindle 已成功載入早期測試頁，完整主畫面仍待實機驗收。內建喇叭能播放本機 MP3，網路電台尚未出聲。

**下次從這裡開始**　先在 Kindle 重新載入首頁，確認右上角顯示 v.0.2.0，再按月份右箭頭。使用者預計自行處理越獄和 KUAL，目前未回報完成。**先獨立驗證 MPlayer 能讓內建喇叭播放網路電台，確認後才把 GUI 控制接上播放器。**

## 開發進度

程式基準為 `main` 的 `9e8dbeb`。兩套介面共用設計，但程式碼分開維護。

| 版本 | 入口與用途 | 已完成 |
| --- | --- | --- |
| Kindle v.0.2.0 | [kindle.html](kindle.html) 經 [build_touch.py](build_touch.py) 產生 `touch.html`，由 [touch_server.py](touch_server.py) 提供 | 翻頁鐘、農曆、月曆、放大檢視、抬頭與語系、行程記事、天氣、選台 |
| 桌面 v.0.1.10 | [gallery.html](gallery.html) 與 [index.html](index.html) | 六種畫面預覽、抬頭字型設定、電台與天氣介面 |

- 預設抬頭為「大南五甲邦基師」。[clock_icons.py](clock_icons.py) 將預設楷書和氣象圖示轉成圖片，其他抬頭字型依裝置支援而定。
- [cities.json](cities.json) 預設嘉義縣梅山鄉，另可選全台 22 縣市。預報顯示明天起三天的天氣、高低溫與估計日雨量。電腦每小時嘗試更新資料，Kindle 頁面每 15 分鐘向電腦重新取資料。
- 行程與偏好存在各瀏覽器的本機儲存空間。變更主機網址或連接埠後，原資料可能不會顯示。Google 日曆同步、實際電量讀取均未完成。
- 台灣流行 5 台、全球古典 6 台目前只有名稱與分類。播放、切台、音量及波形皆為介面模擬，沒有連到音訊程序。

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

本專案未修改原廠韌體。KUAL 能啟動、可使用 Root 終端機、MPlayer 能執行和喇叭有聲音是四項不同的驗證。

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

## KUAL 與 MPlayer 整合計畫

| 候選 | 目前證據 | 尚待確認 |
| --- | --- | --- |
| KUAL 2.7.37，Kindlet 版 `KUAL-KDK-2.0.azw2` | [KUAL 文件](https://github.com/NiLuJe/KUAL_Booklet/blob/master/README.txt)及[相同韌體使用紀錄](https://www.reddit.com/r/kindlejailbreak/comments/1tbheq0) | 本機可否開啟及列出擴充功能 |
| Novo 的 `mplayer.zip` | [原帖](https://www.mobileread.com/forums/showthread.php?t=170213)及[5.3.7.2 使用者回覆](https://www.mobileread.com/forums/showthread.php?p=3049247) | 回覆只確認選單問題處理後可運作。確切編譯版、5.3.7.3 相容性與串流出聲仍未確認 |
| Kindle-Alarm-Clock | [audioControl.py](https://github.com/PhilippMundhenk/Kindle-Alarm-Clock/blob/master/mnt/us/alarm/audioControl.py) 使用 MPlayer 與 ALSA | 可參考播放架構。未驗證此韌體，亦未整合到本專案 |

### 依序驗收

- [ ] 使用者確認已完成 KUAL 安裝後，記錄實機版本和啟動畫面。USB 儲存模式只能傳檔，沒有遠端終端機時需由使用者在 Kindle 啟動並確認聲音。
- [ ] 核對播放器來源、版本、校驗值、授權、相依庫與音訊輸出，先備份會變動的檔案。避免覆蓋既有擴充功能。
- [ ] 以 MPlayer 低音量播放自製 `ClockTest.mp3`。記錄是否從內建喇叭聽到中文語音，再測停止與音量。
- [ ] 以同一區網主機的 `/live.mp3` 測試串流。這是重複八次的有限長度語音測試，另有 `/ClockTest.mp3` 與 `/voice.wav` 可供比對。分開記錄伺服器請求、解碼結果及使用者聽感。
- [ ] 以有權使用的電台測試來源驗證連續播放、切台、斷線恢復及停止。記錄 HTTP／HTTPS、編碼格式與實機結果，逐台驗證後才標為可播放。
- [ ] **確認實機電台出聲後**，才將播放、停止、切台及音量接到原生播放器。限制為固定電台與允許的操作，避免網頁直接傳入系統指令。介面依播放器回報更新，保留免越獄版作為退回選項。

## 資料與素材

天氣來自 [Open-Meteo](https://open-meteo.com/)。內附霞鶩文楷繁體及 [OFL 授權](OFL.txt)。`ClockTest.mp3` 和 `radio-test.wav` 為自製語音測試素材。請勿提交私人行程、裝置序號、認證資料、區網位址、執行紀錄或產生的天氣快取。
