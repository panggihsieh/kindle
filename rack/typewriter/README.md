# 打字機支架（後方附充電座）

改作自 Artem Novichkov 的 [Typewriter Kindle & E-Reader Stand](https://www.printables.com/model/1886726-typewriter-kindle-e-reader-stand)（[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/deed.zh-hant)）。依原作造型，為 Kindle Touch 與 e-Power QI10000 重新建模，並加入 Home 鍵缺口、充電走線、後方充電座與可調尺寸介面。專案不包含原作檔案，原作 STL 請到作者頁面下載。本改作同樣採用 CC BY-NC-SA 4.0，使用時請保留原作者與本專案的標示，見 [ATTRIBUTION.txt](ATTRIBUTION.txt)。

此版尚未試印。

正式版是 v3：閱讀器座、充電座、滾筒三件，充電座可以往上抽出分開。v1 是閱讀器座與充電座一體成形的備選版本，外形幾乎相同，可以加裝[筆筒](#v1-的筆筒)。

![正面](front.png)
![充電座從閱讀器座往上抽出](v3.png)
![背面](rear.png)
![電池座右側的 Type-C 充電孔](port.png)

## 列印

| 檔案 | 用途 |
| --- | --- |
| [Kindle-typewriter-fit-test.stl](Kindle-typewriter-fit-test.stl) | 凹槽試配件，先印這個（約 15 分鐘、4 cm³） |
| [Kindle-typewriter-v3-joint-test.stl](Kindle-typewriter-v3-joint-test.stl) | 接合測試件，也先印（約 16 分鐘、3 cm³） |
| [Kindle-typewriter-v3-reader.stl](Kindle-typewriter-v3-reader.stl) | 閱讀器座，平放列印 |
| [Kindle-typewriter-v3-charger.stl](Kindle-typewriter-v3-charger.stl) | 充電座，平放列印 |
| [Kindle-typewriter-roller.stl](Kindle-typewriter-roller.stl) | 滾筒，平面朝下 |
| [Kindle-typewriter-body.stl](Kindle-typewriter-body.stl) | 備選的 v1 一體式機身，用來代替閱讀器座與充電座，滾筒相同 |
| [Kindle-typewriter-pen-cup.stl](Kindle-typewriter-pen-cup.stl) | v1 的筆筒，底面朝下，不適用 v3 |
| [Kindle-typewriter-pen-cup-foot.stl](Kindle-typewriter-pen-cup-foot.stl) | 筆筒後腳墊 |

層高 0.2 mm、兩圈外牆、填充 15%，不需支撐。滾筒對準滑軌左側 14 mm 處放下，再往右推到卡緊。

滾筒滑軌是楔形，每 1 mm 長度每側加寬 0.08 mm。最後 2 mm 左右會越推越緊，前後不晃，並把滾筒往下壓在台面上。拆下時往左敲一下。列印誤差只會改變卡緊的位置，每側差 0.1 mm 約移動 1.3 mm。試配件的兩小塊推緊後，兩端應該切齊：還差 1 mm 就卡住，把 `[roller] gap` 加 0.08；超過 1 mm 才卡緊，就減 0.08。

| 機身 | 用料 | 列印時間 |
| --- | --- | --- |
| v3 閱讀器座 | 129 cm³（約 164 g） | 5 小時 27 分 |
| v3 充電座 | 32 cm³（約 41 g） | 1 小時 36 分 |
| 備選 v1 一體式 | 158 cm³（約 200 g） | 6 小時 46 分 |
| v1 的筆筒 | 133 cm³（約 169 g） | 9 小時 21 分 |
| 筆筒後腳墊 | 5 cm³（約 7 g） | 21 分 |

用料與時間是 PrusaSlicer 以 MK4、0.4 mm 噴頭、PETG、0.20 mm SPEED 設定估算的，不含滾筒（約 10 cm³、33 分鐘）。

電池座右側板（從鍵盤正面看）有 Type-C 充電孔，不必取出電池就能充電。孔寬 14 mm、前後置中，從電池底部往上 23 mm，再以斜角收窄。孔心離電池底部約 7 到 17 mm 時，一般 Type-C 插頭（12.4 × 6.5 mm 以內）直放或橫放都插得進去。充電線要先拔掉，電池才能往上抽出。孔的位置是估計值，查不到 QI10000 的孔位圖，列印前請量實機；尺寸在 `[port]`。凹槽深度設得太淺時，孔會直接開到頂。

## 接合與分離

充電座前方有兩條直立的鳩尾滑軌，從上方對準閱讀器座背面的兩道槽，往下套到桌面就接合，靠重量定位，不需工具或膠水。往上提充電座就會分開，電池可以留在座上；先拔掉 Kindle 的充電線。拿起閱讀器座時，充電座會掛在滑軌底部的斜面上一起被提起，整組搬動時仍請托住兩邊。

滑軌每側間隙 = `[joint] gap` + 2 × 膨脹係數（公母兩件都會膨脹），預設 0.1 + 0.2 = 0.3 mm。接合測試件套不進去就把 `gap` 加 0.05，太鬆就減 0.05。

底部共有八個腳墊凹槽，兩件各四個，適用直徑 12 mm、厚 2 mm 的自黏腳墊。八個要用同一種厚度，兩件才會等高。

接合後與 v1 一樣穩。拆開後都比較容易倒，以 Kindle 213 g、電池 230 g 估算，在 15 cm 高處水平推：

| 狀態 | 開始傾倒 |
| --- | --- |
| 接合，往後推 | 約 240 公克力 |
| 只有閱讀器座與 Kindle，往後推 | 約 80 公克力 |
| 只有充電座與電池，往前推 | 約 30 公克力 |

## v1 的筆筒

![電池與筆筒一起使用](pen-cup.png)
![筆筒上視圖](pen-cup-top.png)
![筆筒側面圖與剖面](pen-cup-side.png)

筆筒從上方套在 v1 電池座外側，電池照常使用。預設 140.2 × 92.8 × 100 mm，左右與鍵盤切齊，後排 3 格比例 1:2:3，電池左邊另有一小格。外壁 1.8 mm、隔板 1.6 mm，牆面不鏤空，上緣、下緣一圈與隔板頂邊加厚到 3.2 至 3.6 mm。走線通道的外框往前多凸出 1.2 mm。電池座左右兩側的矮牆比電池座高 3 mm，用來定位。

電池右邊沒有底，留給 Type-C 插頭與充電線。筆筒右側是封閉的，走線通道在前壁正中間：線從插頭往上，越過電池座右前方的牆，從兩個電池座之間往下，直接穿過通道與中間的拱門，接到 Kindle、手機或平板。請用直徑 4.5 mm 以內的線，先把線接好、排好，再套上筆筒；筆筒底部的通道是開放的，接著線也能拿起。

- 每側間隙預設 0.2 mm，套合很緊。建議在切片軟體只留底部約 10 mm 先試印，套不進去就把 `[cup] gap` 加 0.05 到 0.1。
- 筆筒超出底板後緣約 46 mm，後腳墊用膠水黏進底部凹槽，再貼兩片和支架相同厚度的腳墊。超出不到 24 mm 時不需要後腳墊，也不會輸出這個檔案。
- 長、寬、間隙、格數與比例在 CAD 介面調整，或修改 `[cup]` 後執行 `cad run pen_cup.py`。電池太寬、旁邊放不下充電線時，不能加筆筒。電池凹槽深度超過 80 mm 時，筆筒會跟著加高。

## CAD 介面

雙擊 `Start-CAD.cmd`，瀏覽器會開啟 http://127.0.0.1:8770/ 。從下拉選單選閱讀器會自動填入長寬厚，也可在表格自行調整，3D 圖會立即跟著改變大小。即時畫面是把現有模型變形的近似圖，精確模型約 25 秒後自動替換，這時才能下載 STL。上方可切換三種版本：v3 分離式、v1 一體式、v1 + 筆筒，按鈕會換成該版本的 ZIP 與各零件 STL。選「v1 + 筆筒」會多出筆筒的長、寬、間隙、格數與比例，拉「抬起」可以看筆筒套入的方式。Blender 渲染圖只有 v3。啟動後會在背景預先建好清單上的 10 台，建好後切換機型幾乎不用等。

畫面預設只顯示支架，勾選「顯示閱讀器與電池」可以放上裝置，閱讀器螢幕會貼上本專案的行事曆介面（`screen.png`，示意圖）。介面改版後，先執行 `build_kindle_app.py`，再執行 `python screen.py` 重新擷取。已安裝 Blender 時，可按「Blender 渲染圖」把目前尺寸輸出成 PNG。

| 單位 mm | 閱讀器 | 可調範圍 | 電池 | 可調範圍 |
| --- | --- | --- | --- | --- |
| 長度 | 172 | 130 到 260 | 148 | 70 到 220 |
| 寬度 | 120 | 110 到 170 | 68 | 45 到 100 |
| 厚度 | 10.1 | 7 到 18 | 20 | 10 到 38 |
| 凹槽深度 | 8 | 4 到 12 | 42 | 15 到 90 |

膨脹係數預設 0.1 mm（每側，PETG 實測值），範圍 0 到 0.5。長度是直立時的高度，用於預覽與檢查，不改變支架形狀。

凹槽前後寬度 = 機身厚度 + 2 ×（間隙 + 膨脹係數）。預設 Kindle 為 10.1 + 2 ×（0.4 + 0.1）= 11.1 mm，電池為 20 + 2 ×（0.5 + 0.1）= 21.2 mm。左右寬度也用同樣方式計算。滾筒滑軌每側間隙 = `[roller] gap` + 膨脹係數，預設 0.05 + 0.1 = 0.15 mm。

勾選「顯示行事曆」後，右邊會出現可以操作的行事曆介面，大小會跟著視窗縮放。按播放會真的連到電台，從電腦的喇叭播出；`player.js` 代替 Kindle 上的 `radio.sh`，支援換台、音量、靜音和播放時限，但不會響鬧鐘。分段串流（HLS）電台由 `gui.py` 轉接。右邊的介面來自 `dist/meishan`，沒有時先執行 `build_kindle_app.py`。電量固定顯示為充電中。

需要 text-to-cad 的 `cad` 命令。CAD 部分不需要網路，收音機和天氣預報需要。3D 預覽使用 three.js（MIT 授權，放在 `three/`）。介面執行時可用 `python test_gui.py` 測試。

## Windows 程式

cad-v1.1.0 起的 Windows 程式包含 v3、v1 與筆筒，cad-v1.1.1 起筆筒改為不鏤空，走線通道在中間。較早的 cad-v1.0.0 沒有 Type-C 充電孔、楔形滑軌與 v3，不要和這裡的零件混用。

不想安裝 Python 和 `cad`，可到 [Releases](https://github.com/panggihsieh/kindle/releases) 下載 `Kindle-Typewriter-CAD.zip`，解壓縮後執行 `Kindle-Typewriter-CAD.exe`，瀏覽器會開啟同一個介面。關閉黑色視窗就會結束。程式沒有數位簽章，Windows 可能會先跳出警告。建好的模型存在 `%LOCALAPPDATA%\Kindle-Typewriter-CAD`，刪除程式時可一併刪除。

自行打包：先執行 `build_kindle_app.py`，再到裝有 `build123d` 和 `pyinstaller` 的環境執行 `python pack.py`。

## 建議機型

下拉選單（`devices.json`）只列 10 台電子紙閱讀器，條件是內建喇叭、有 Wi-Fi、支架放得下，並從查到的機型中挑上市價較低的，再大致依二手價由低到高排列。Kindle Touch 排第一，因為行事曆與收音機程式目前只支援它。其他機型都要另外移植程式，支架也尚未試印。

| 機型 | 長 (mm) | 寬 (mm) | 厚 (mm) | 二手參考價 | 上市價 | 系統 | 規格 | 備註 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Kindle Touch | 172 | 120 | 10.1 | [US$20–40](https://www.ebay.com/b/Kindle-Touch-D01200/171485/bn_7023372408) | US$149 | Kindle 韌體 | [規格](https://comparisontabl.es/e-readers/kindle-touch/) | 本專案可直接使用 |
| Kindle Keyboard | 190.5 | 121.9 | 8.5 | [US$22–55](https://www.ebay.com/sch/i.html?_nkw=kindle+keyboard&_sop=12) | US$139 | Kindle 韌體 | [規格](https://comparisontabl.es/e-readers/kindle-keyboard/) | 沒有觸控，機身下方是實體鍵盤 |
| Meebook M7 | 171 | 132 | 7.4 | [US$143–175](https://www.ebay.com/itm/336334633124) | US$199 | Android 11 | [規格](https://comparisontabl.es/e-readers/meebook-m7/) | 螢幕下緣可能被滾筒擋到，凹槽深度可改淺 |
| HyRead Gaze Mini+ | 161 | 120 | 8.5 | [NT$4,000–5,900](https://biggo.com.tw/s/Hyread+Gaze+%E4%BA%8C%E6%89%8B) | NT$7,290 | Android 11 | [規格](https://ebook.hyread.com.tw/activity/201902gaze/specs_compare.jsp?searchName=miniPlus) | 台灣廠牌 |
| Meebook P78 Pro | 197.2 | 138 | 8 | [US$140–255](https://www.ebay.com/itm/178487130738) | US$259 | Android 11 | [規格](https://comparisontabl.es/e-readers/meebook-p78-pro/) |  |
| PocketBook InkPad Color 2 | 189.5 | 134 | 7.95 | [US$200 起](https://www.ebay.com/itm/157764853824) | US$320 | Linux | [規格](https://comparisontabl.es/e-readers/pocketbook-inkpad-color-2/) | 彩色，需另寫程式，留意下方按鍵 |
| BOOX Nova 3 | 197.3 | 137 | 7.7 | [US$200–300](https://www.ebay.com/shop/boox-nova-3?_nkw=boox+nova+3) | US$340 | Android 10 | [規格](https://comparisontabl.es/e-readers/boox-nova-3/) |  |
| PocketBook InkPad 4 | 189.5 | 134 | 7.95 | [US$249 起](https://www.ebay.com/sch/i.html?_nkw=pocketbook+inkpad+4&_sop=12) | US$290 | Linux | [規格](https://comparisontabl.es/e-readers/pocketbook-inkpad-4/) | 需另寫程式，留意下方按鍵 |
| Meebook M8 | 193 | 140 | 7 | 查無資料 | US$260 | Android 14 | [規格](https://comparisontabl.es/e-readers/meebook-m8/) |  |
| Meebook M8C | 193 | 140 | 7 | 查無資料 | US$350 | Android 14 | [規格](https://comparisontabl.es/e-readers/meebook-m8c/) | 彩色 |

二手參考價是 2026 年 12 月查詢到的賣家刊登價，刊登日期可能更早，也不是成交價，未含運費與進口費用，樣本很少，購買前請重新查詢。除 HyRead 外，資料來自第三方規格網站。螢幕下緣位置除 Kindle Touch 外，是由螢幕尺寸估算，只用來檢查滾筒會不會擋到螢幕。列印前請以卡尺量實機，並確認充電孔、喇叭孔與按鍵的位置。

7 吋且按鍵在側邊的機型（如 BOOX Go 7、Leaf 2、PocketBook Era）也有喇叭，但估算下邊框只有約 7 mm，直立時螢幕會被凹槽擋住，所以沒有列入。

## 其他尺寸

先用游標卡尺量實機，把尺寸填入 `params.toml`。試配件的長夾套 Kindle、短夾套行動電源，都從有連接片的那一面（列印時貼床的面）套入。這一面比目前槽寬多 0.5 mm，往上 1.6 mm 縮成目前槽寬：整個穿得過就是合適，卡在中間那一階就是稍緊。另外兩小塊測試滾筒滑軌，調法見上方「列印」。太緊就把對應的 gap 加 0.1 到 0.2，太鬆就減，再重建：

```powershell
cad run dock.py
```

輸出的 `clash` 表示裝置與支架重疊的體積（mm³）。除了 Home 鍵的手指空間，其他都應接近 0。預覽圖以 `blender -b -P render.py` 重建。
