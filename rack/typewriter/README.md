# 打字機支架（兩件式，後方附充電座）

造型參考 Artem Novichkov 的 [Typewriter Kindle & E-Reader Stand](https://www.printables.com/model/1886726-typewriter-kindle-e-reader-stand)，模型為 Kindle Touch 與 e-Power QI10000 重新繪製，未使用原作檔案。此版尚未試印。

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

雙擊 `Start-CAD.cmd`，瀏覽器會開啟 http://127.0.0.1:8770/ 。可調整四個數值，按「重建模型」後約 15 秒更新 3D 預覽，再下載機身與滾筒 STL。

| 數值 | 預設 (mm) | 範圍 (mm) |
| --- | --- | --- |
| Kindle 凹槽寬度（前後） | 10 | 7 到 20 |
| Kindle 凹槽深度 | 8 | 4 到 12 |
| 電池凹槽寬度（前後） | 20 | 10 到 40 |
| 電池凹槽深度（護欄高度） | 42 | 15 到 90 |

需要 text-to-cad 的 `cad` 命令；3D 預覽需要網路。介面執行時可用 `python test_gui.py` 測試。

## 其他尺寸

先用游標卡尺量實機，把尺寸填入 `params.toml`。試配件的長框套 Kindle、短框套行動電源，各有兩個：沒有缺口的是目前槽寬，一端有缺口的寬 0.5 mm。另外兩小塊測試滑軌。前後鬆緊改 `slot`，其他太緊就把對應的 gap 加 0.1 到 0.2，太鬆就減，再重建：

```powershell
cad run dock.py
```

輸出的 `clash` 表示裝置與支架重疊的體積（mm³）。預設槽寬等於或略小於裝置標稱厚度，所以 Kindle 與電池會有少量重疊，請以試配件確認。預覽圖以 `blender -b -P render.py` 重建。
