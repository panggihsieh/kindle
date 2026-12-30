# 打字機支架（兩件式，後方附充電座）

改作自 Artem Novichkov 的 [Typewriter Kindle & E-Reader Stand](https://www.printables.com/model/1886726-typewriter-kindle-e-reader-stand)（[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/deed.zh-hant)）。依原作造型，為 Kindle Touch 與 e-Power QI10000 重新建模，並加入 Home 鍵缺口、充電走線、後方充電座與可調尺寸介面。專案不包含原作檔案，原作 STL 請到作者頁面下載。本改作同樣採用 CC BY-NC-SA 4.0，使用時請保留原作者與本專案的標示，見 [ATTRIBUTION.txt](ATTRIBUTION.txt)。

此版尚未試印。

![正面](front.png)
![背面](rear.png)

## 列印

| 檔案 | 用途 |
| --- | --- |
| Kindle-typewriter-fit-test.stl | 試配件，先印這個 |
| Kindle-typewriter-body.stl | 機身與充電座，平放列印 |
| Kindle-typewriter-roller.stl | 滾筒，平面朝下 |

層高 0.2 mm、填充 15%，不需支撐。滾筒對準滑軌左側 14 mm 處放下，再往右推到底。

## CAD 介面

雙擊 `Start-CAD.cmd`，瀏覽器會開啟 http://127.0.0.1:8770/ 。可在表格調整尺寸，按「重建模型」後約 15 秒更新 3D 預覽，再下載機身與滾筒 STL。

| 單位 mm | Kindle | 可調範圍 | 電池 | 可調範圍 |
| --- | --- | --- | --- | --- |
| 寬度 | 120 | 110 到 170 | 68 | 45 到 100 |
| 長度 | 172 | 130 到 260 | 148 | 70 到 220 |
| 厚度 | 10 | 7 到 18 | 20 | 10 到 38 |
| 凹槽深度 | 8 | 4 到 12 | 42 | 15 到 90 |

膨脹係數預設 0.1 mm（每側，PETG 實測值），範圍 0 到 0.5。長度只影響預覽與檢查，不改變支架。

凹槽前後寬度 = 機身厚度 + 2 ×（間隙 + 膨脹係數）。預設 Kindle 為 10 + 2 ×（0.4 + 0.1）= 11 mm，電池為 20 + 2 ×（0.5 + 0.1）= 21.2 mm。左右寬度也用同樣方式計算。膨脹係數不影響滾筒滑軌，滑軌另用 `[roller] gap` 調整。

需要 text-to-cad 的 `cad` 命令；3D 預覽需要網路。介面執行時可用 `python test_gui.py` 測試。

## 其他尺寸

先用游標卡尺量實機，把尺寸填入 `params.toml`。試配件的長框套 Kindle、短框套行動電源，各有兩個：沒有缺口的是目前槽寬，一端有缺口的寬 0.5 mm。另外兩小塊測試滑軌。太緊就把對應的 gap 加 0.1 到 0.2，太鬆就減，再重建：

```powershell
cad run dock.py
```

輸出的 `clash` 表示裝置與支架重疊的體積（mm³）。除了 Home 鍵的手指空間，其他都應接近 0。預覽圖以 `blender -b -P render.py` 重建。
