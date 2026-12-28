# Kindle Touch 日曆電台

免越獄網頁版提供時鐘、農曆、月曆、行程記事與臺灣三日天氣。行程與偏好儲存在瀏覽器。電台按鍵模擬操作，尚未接上原生播放器、電池讀數或 Google 日曆。

## 啟動 Kindle 版

以 Python 3.10 以上版本，在專案目錄執行下列 PowerShell 指令。

```powershell
python -m pip install -r requirements.txt
python build_touch.py
```

產生 touch.html 後保留該程序，另開終端機執行以下指令。

```powershell
python touch_server.py
```

預設只在 http://127.0.0.1:8765/ 提供服務。若要在 Kindle 開啟，請先將環境變數 KINDLE_HOST 設為電腦的區網 IPv4 位址，再啟動伺服器。Kindle 以 HTTP 連到該位址的 8765 埠。僅限可信任的同一 /24 區網，請勿將服務公開至網際網路。兩個程序皆可用 Ctrl+C 停止。

## 桌面設計預覽

在專案目錄執行 `python -m http.server 8764 --bind 127.0.0.1`，瀏覽 http://127.0.0.1:8764/gallery.html 查看六個畫面。

天氣來自 [Open-Meteo](https://open-meteo.com/)。內附霞鶩文楷繁體及 OFL.txt。ClockTest.mp3 和 radio-test.wav 是自製語音測試素材。
