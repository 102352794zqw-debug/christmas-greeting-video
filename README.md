# 圣诞雪橇贺卡模板

打开礼盒，让雪橇带着你的圣诞祝福绕树一圈。720 × 1280，30 fps，约 15 秒。

| 时间 | 画面底片 | 可替换内容 | 留空区域 |
|---|---|---|---|
| 0–1.1 秒 | 绿色礼盒与奶油吊牌 | 收件人 | 吊牌中央 |
| 1.1–5.6 秒 | 开盒、信封、贺卡展开 | 无 | 无 |
| 5.6–15.07 秒 | 水晶球、雪橇与亮灯 | 两行祝福、落款、文字配色 | 酒红卡片下半部中央 |
| 6.8–14.8 秒 | 同上 | 可选录音，最多 8 秒 | 音轨 |

video/base.mp4 是去除原音轨后的 Seedance 底片。展开前奶油卡上的 Merry Christmas 是固定的画面纹理。文字叠加和自定义字段记录在 animation/template.json。音层保留当前视频的原配乐，锁定为默认音轨。用户可以叠加录音，在语音时段将配乐降低 10 dB。preview/ 提供封面、时间线和样片。

## 出片

安装 FFmpeg 和 Python 3，再运行 pip install Pillow。复制 example.json 后修改文本。可选 voice 为本地录音路径。当前附带的 Patrick Hand 字体适用于英文和拉丁字母字段。

```sh
python3 render.py example.json personalized.mp4
```

## 素材与上架

- 字体 Patrick Hand 随附 SIL OFL 1.1 授权。见 animation/fonts/OFL.txt。
- audio/background.m4a 来自 Seedance 成片原音轨；其对外使用权遵循原生成服务条款。
- 生成画面源于用户提供的参考素材和 Seedance；对外商用以原素材权利和生成服务条款为准。
- 售价待定。此包以随附的原配乐运行。本次模板制作没有额外模型生成费。
