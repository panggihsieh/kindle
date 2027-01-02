# Kindle Touch 與 e-Power QI10000 支架

## 打字機版（可調尺寸）

正式版 v3 有閱讀器座、充電座、滾筒三件，充電座可以往上抽出分開，也有一體成形的備選版本 v1，可以加裝筆筒。另有可調裝置厚度、凹槽深度與膨脹係數及下載 STL 的 CAD 介面。見 [typewriter](typewriter/README.md)。

![打字機支架](typewriter/front.png)

## 加長底座版 Stable 117

[列印用 STL](builtin/stable117/Kindle-QI10000-usb25-stable117.stl) · [完整組裝 GLB](builtin/stable117/Kindle-kit.glb) · [CAD 原始碼](builtin/stable117/dock.py)

![組裝背面與底部凹槽](builtin/stable117/preview.png)

支架外形為 104 × 117 × 84 mm。底座從 102 mm 向後延伸 15 mm，採圓弧後緣。Kindle 傾角 12°，槽底最低點距底面 25 mm。前擋板中央留出按鍵缺口。底面四個凹槽直徑 12.4 mm、深 1 mm，適用直徑 12 mm、厚 2 mm 的自黏防滑墊。

此版尚未試印。列印時只需使用上方的支架 STL。組裝圖中的裝置、L 型接頭和線材為示意，請先核對實機尺寸及彎線空間。

在 rack/builtin/stable117 目錄執行 `cad run dock.py` 重建 STL，再以 `blender -b -P side_view.py` 輸出 GLB、背面圖及底視圖。

## 第五版

[第五版 STL](builtin/Kindle-QI10000-builtin.stl) 和 [CAD 原始碼](builtin/dock.py)。尺寸單位為 mm，底座 104 × 114，穿線孔 24 × 70。這是尚未試印的原型，內建線出線點及接頭尺寸為估算，請在列印前核對實機。約 79 mm 是模擬路徑長度。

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
