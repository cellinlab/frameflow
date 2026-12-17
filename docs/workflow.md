# 从一个剪口开始

## 第一次使用

在项目根目录运行 `python3 frameflow.py demo demo`。打开 demo/index.html，拖到 1.5 秒。原素材 1.5 到 2 秒之间的“嗯”在计划里被排除。下一句从剪后 1.5 秒开始。测试画面是活动色块，音轨是提示音，字幕是虚构的例句。需要 Python 3.10+、FFmpeg 与 FFprobe，FFmpeg 需含 libass 和 libx264。安装支持中文的字体，缺字时指定 `FRAMEFLOW_FONT` 为字体家族名。

在支持仓库 Skill 的编程助手中打开此目录。也可以直接让助手阅读 [制作入口](../.agents/skills/produce-video/SKILL.md)。先给它一小段素材。

> 读我的偏好和逐词记录。先试剪十秒，告诉我删了哪些词、保留了哪些停顿，列出拿不准的人名。只在本地生成审片包，封面分开，不发布。

## 给自己的原片建计划

在 private/ 放一份有声音的视频和它对应的逐词 JSON。使用原文件的完整时间轴，不能拿上一版视频的词表套用。任选其一。

- 豆包导出。读取 result.utterances[].words[] 中的 text、start_time 和 end_time，时间为毫秒。也接受顶层 utterances。请在识别端打开词时间并保留口语。仅支持导入，程序不会向云端发起任务。
- Whisper 的 segments[].words[]，字段为 word、start、end，单位秒。已安装 openai-whisper 的用户可在本机运行下面的可选命令。模型首次可能下载权重。热词按本期实际用词删减。
- 直接准备 JSON 数组，例如 `[["今天",0.3,0.7],["开工",0.8,1.3]]`。词号从 0 开始。零时长、重叠或只有整句时间时先修正识别记录，别猜每个字的时间。

```sh
mkdir -p private
cp context/platforms.json private/platforms.json
cp context/creator.example.md private/creator.md
# 可选，已有同源逐词 JSON 时跳过这一行
whisper private/take.mp4 --word_timestamps True --output_format json --output_dir private --initial_prompt "$(paste -sd, context/hotwords.txt)"
python3 frameflow.py init private/take.mp4 private/take.json private/plan.json
```

参考 [完整样例](../examples/demo.json) 填好计划，保留原始 JSON。init 会绑定视频 SHA-256。它无法证明交给它的识别结果来自该视频，先抽查开头、中间和结尾。

| 字段 | 含义 |
|---|---|
| words | 原词和起止秒。保留识别错误作对照 |
| keep | 保留段的首尾词号，包含两端。段内保留词间停顿，段外裁掉。停顿处留意呼吸和尾音 |
| captions | 每行是首词号、末词号、中文、英文。按顺序覆盖所有保留词各一次，跨删词处拆行 |
| anchor | 水平剩余宽度中从左边裁掉的比例，0.5 居中。竖向居中。没有自动跟脸 |
| posts | 六个键各放标题和配文，标题同时用于独立 JPG |
| cover_times | 可选，如 {"x": 5.4}，单位为剪后秒。默认取中点和 5.1 秒的较小值 |

```sh
python3 frameflow.py check private/take.mp4 private/plan.json --platforms private/platforms.json
python3 frameflow.py render private/take.mp4 private/plan.json private/v1 --short 360 --platforms private/platforms.json
python3 frameflow.py render private/take.mp4 private/plan.json private/v2 --short 1080 --platforms private/platforms.json
```

先打开 v1/index.html 检查。确认后再执行最后一行。新目录可避免覆盖上次成片。字幕烧录在 MP4 里，同时保留 ASS。封面单独输出，替换同名 JPG、刷新即可试图。配文改计划再渲染，HTML 内嵌的是当次快照。不要公开分享整个审片文件夹，时间表和文案也可能有隐私。

## Skill 和 Context 怎么配合

Skill 记录动作和验收。Context 记录具体创作者的决定。机器实际读取的是平台 JSON、计划与视频，偏好 Markdown 由 Agent 阅读再应用。

比如你说“以后 X 加英文”。让 Agent 把适用栏目和日期写入 private/creator.md，并将 private/platforms.json 的 x 第三个值设为 zh+en。下一期用同一份配置，抽查 X 最长一句有没有英文、中文是否被顶上去。若只说“这期去掉英文”，另存本期配置，保留长期默认。不要将项目共享示例改成个人资料。

建议始终保留三层材料。原片和识别响应只读。本期计划记录剪口、专名和文案。长期偏好只放复用的选择。改动剪口后重算封面秒数，改动单个专名时保留原词和证据。首轮先把可疑点给人听，不靠错误的字幕掩盖原声。

## 验收与限制

浏览器联播用第一路声音和时间，其他路静音，播放中偏移超过约 120 毫秒会尝试追齐。六路解码吃资源，先审低清版。逐帧验收请检查导出文件。裁切预设是创作选择，无法代替手机实测。长片需给临时母版和六份输出留空间。建议先用恒定帧率、方形像素、SDR 素材。没有 HDR 色调映射、语音合成、外部发帖或自动美颜。

## 竖裁吃掉了手势怎么办

先在干净的剪后横片上看动作。讲解截图时，横屏把等比小图放在人物、视线和手势以外的空位，保留引用关系。竖屏可把带完整字幕的横片置顶，原图放下方，二者间留空。人物靠近镜头、展示实物时，改为竖屏里居中放完整横片。普通口播恢复满高竖裁。用低对比循环背景填空，不把已贴侧图的横版重复放入。

可选工具独立运行，默认 demo 与 render 不会自动套用。准备同一剪口的 30 fps 横片和竖片，分别烧好对应字幕，不含贴图、角标或额外片头。横片 16:9，竖片 1080×1920，像素为方形。先确认两条视频相位一致，时长一致不足以证明同步。输出沿用竖片音轨。将自己的无缝 9:16 视频放在 private/portrait-background.mp4，图片与计划同目录。

```sh
python3 scripts/portrait_layout.py scan private/clean.mp4 > private/layout.json
# 校对 center、review_seconds 并按需填写 cards 后再执行
python3 scripts/portrait_layout.py apply private/layout.json private/vertical.mp4 private/wide.mp4 private/composite.mp4
```

scan 用 macOS Vision、swiftc 和 FFmpeg，每秒测四次。针对居中单人，估算脸框宽占满高竖裁宽度的比例。连续四次达到 68% 进入，连续三次低于 62% 退出。用 --enter 和 --leave 调整。漏检、多人、举物和转身要人工判断。其他系统可跳过 scan，直接手写计划，例如下方假设剪后片长 12 秒。时间区间左闭右开，按剪后秒，配图优先于居中，图与图不能重叠。图片使用英文、数字、短横线或下划线命名。

```json
{"duration":12,"center":[[1,4]],"cards":[{"a":6,"b":10,"image":"diagram.png"}]}
```

apply 把横片连同字幕缩进同一个框，按图高调整留白。转场在各连续区间内做短淡化。检查贴图进出、字幕边界、背景接缝和角标是否重复。独立输出不改原审片页，须另看生成的 MP4。若要平滑推拉，可在净片阶段先用约半秒缓动，再按相同位置和比例绘制字层。

## 切换构图时保持顶部动画大小

把片名、日期或标志排在透明横条上。位置用横条内的透明留白控制。准备 1080 像素宽、偶数高度且最高 640 像素、方形像素、30 fps 的无缝循环视频，例如带透明通道的 QTRLE MOV。先在浅色和深色底上检查透明度。没有动画时省略参数。

```sh
python3 scripts/portrait_layout.py apply private/layout.json private/vertical.mp4 private/wide.mp4 private/branded.mp4 --header private/header.mov
```

工具在竖屏画布顶部按原尺寸叠一次，动画从剪后零点连续循环。横片内只保留随画面缩放的字幕。居中时顶部动画落在背景上，配图时预留横条高度和 16 像素间距，完整图片等比缩小。若文字难读，调整横条高度或拆成多次展示。满高竖裁时横条会覆盖画面，需人工确认不挡脸。独立横版另排。

审片可先模拟位置。交付前打开实际导出，抽查首帧、布局切换前后、第一处循环和片尾。确认动画在动、角标没有重复、字幕完整，复核音轨与时长。此功能只属于独立 apply 命令。

## 归档公开版本

按授权范围分别保管原件、剪辑工程和公开版。先核对作品页、发布身份、期号、画面、时长和字幕，跨午夜时区分录制日期和发布时间。只有明确公开且允许归档的内容才按公开版处理。某一版本已发布，不能据此披露其他版本、私聊、删段或凭据。

需要可检索的副本时，从核实过的成片提取声音，配合同版字幕。保留字幕原件、成片时间、文件哈希及来源链接。只有剪后字幕就标为句级，缺少剪辑映射时不推算原声时间。检查末句是否超出音轨，轻微帧差仅在派生索引里修正并记录。若需备份，先确认目标和范围，逐件核对大小和哈希，验证可恢复后再清理重复缓存。以上由操作者执行，工具不会联网归档。

## X 视频首帧

默认使用本次生成的 x.jpg 替换 x.mp4 第一帧，第二帧回到原时间点，音频不移位。其他五路保留原开场。预览时换 JPG 只会改变网页显示。确认自制封面后，用新目录重新渲染。

```sh
python3 frameflow.py render private/source.mp4 private/plan.json private/final-x --x-cover private/approved.jpg
```

传入与 X 输出尺寸一致、方向已校正的 JPEG。默认横版高清用 1920×1080，短边 360 的横版试样用 640×360。逐帧查看前两帧，复核小字、描边、字幕和音轨。封面写入视频不保证平台选用它作为缩略图。工具只导出本地文件。
