# Kindle Touch 與 e-Power QI10000 支架

目前建議先檢視 [第五版 STL](builtin/Kindle-QI10000-builtin.stl) 和 [CAD 原始碼](builtin/dock.py)。尺寸單位為 mm，底座 104 × 114，穿線孔 24 × 70。這是尚未試印的原型，內建線出線點及接頭尺寸為估算，請在列印前核對實機。約 79 mm 是模擬路徑長度。

![正面](builtin/front.png)
![走線剖面](builtin/route.png)
![底部](builtin/under.png)

## 重建第五版

在本目錄下執行下列命令。需要 text-to-cad 的 cad 命令及 uv。

```powershell
cd builtin
cad run dock.py
uv run --python 3.11 --with bpy==4.3.0 --with "numpy<2" render.py
```

列印用檔案為 Kindle-QI10000-builtin.stl。section.stl 是渲染剖視圖用的半座模型。

## 歷代模型

1. [原版](Kindle-QI10000.stl)
2. [降低版](low/Kindle-QI10000-low.stl)
3. [纖細版](slim/Kindle-QI10000-slim.stl)
4. [弧形遮線版](curved/Kindle-QI10000-curve.stl)
5. [內建線版](builtin/Kindle-QI10000-builtin.stl)
