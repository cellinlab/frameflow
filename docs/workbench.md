# 本机批注、修订和试片 · v0.3.0

## 先试半分钟

在仓库根目录运行。使用 Python 3.10+、FFmpeg 和 ffprobe。六屏示例的依赖见[安装说明](../README.md)。批注截图和合成用 Pillow。建议放在虚拟环境。中文绘制可用环境变量 `FRAMEFLOW_VIDEO_FONT` 指向已授权的本地字体。

```sh
python3 -m pip install "Pillow>=10"
python3 studio.py demo out/demo
```

打开 `out/demo/index.html` 第四项。定位到 2.3 秒，展开历史版本并按原片位置对照，原版对应 3 秒。修改放大倍数，导出手调 JSON。批注在另一个按钮中，已调整但未导入的画面不能作为新批注依据。关闭前保存下载文件。刷新页面不会提交修改。

## 一条视频也能用

将有权处理的素材放在 `private/`。可直接传 MP4、独立音轨或完整计划。输出在仓库内仅放 `private/`、`out/`、`demo/`，也可以放在仓库外的新目录。浏览器要能直接播放媒体。勿导入来源不明的计划、HTML 或工程。

```sh
python3 studio.py bench private/take.mp4 --out private/desk
```

打开 `private/desk/index.html`。暂停后选「＋ 批注」，拖框、填意见。单点留空止点，保护原段或锁定节奏必须填结束秒数。保存一条后还要导出 JSON。批注单可能含截图和文字。导入后在本机重建证据帧。纯音频只记时间。版本号用页面显示或命令打印的完整值，以下变量先替换成当前版。

```sh
BASE=$(basename "$(ls -d private/desk/v*/ | sort | tail -1)")
python3 studio.py bench --out private/desk --base "$BASE" --notes private/notes.json
```

- [FrameFit](https://github.com/cellinlab/framefit) 导出的 `framefit-notes.json` 直接配同一横拍原视频，首版可用 `python3 studio.py bench private/take.mp4 --notes private/framefit-notes.json --out private/fit-review`。取景参数仍用 `init --fit`。改码或换片后请重新定位。
- 六屏的批注单可能含多路。为每路分别指定对应导出文件。只接收本片 SHA-256 匹配的行。要跨版，计划中写入对应导出的 `timeline.json`。当前工具按素材和源片时间定位，换机位或改画幅后需重新检查框的位置。
- 续版提供 `--base`。完整新计划可以替换上一份建议，`--manual` 单独导入手调差异。对同一时间点的人工处理优先。保留动作 ID，批注与手调均在当前版本上操作。单次手调表形如 `{"base":"版本号","locks":{"pointer":{"zoom":1.6}}}`。可选 `layout` 锁定 `focus`、`pip`、`size` 等，`captions` 用逗号连接的原词组号作为键来锁定中文。
- `--unlock pointer` 撤下对应手调。保护段消失或改变锁定速度时，工作台拒绝接受新版。仅在确认后用 `--release 批注ID --message "解除理由"`，将该条降为普通意见。`--restore 旧版本号` 从历史配置生成新版本，沿用已有批注保护。工作台不会自动修改原片、翻译、发布或替你选择删段。
- 工作台引用本机文件，保留所有输入和相对目录。版本目录是只读快照。变更文件内容时请用新文件，勿原位覆盖。公开交付只选已核验的导出物。

## 完整计划

路径相对于 JSON。下面对应上方示例的 `out/demo/edit-review.json` 所在位置。原片直接建台时项目名默认是去掉扩展名的文件名，续版保持 `project` 和原片指纹相同。已烧录字幕的画面不会因修改字幕表而擦除原文字。

```json
{
  "project": "demo",
  "title": "Edit",
  "media": "edit/yt.mp4",
  "timeline": "edit/timeline.json",
  "size": [640, 360],
  "fps": 30,
  "actions": [
    {
      "id": "pointer", "kind": "click",
      "start": {"word": 3}, "hit": 2.3, "end": 3.3,
      "target": [0.62, 0.42], "zoom": 1.5, "bend": 0.15, "sound": true
    }
  ]
}
```

| 字段 | 约定 |
| --- | --- |
| 时间依据 | 新版 FrameFlow 的 `timeline` 自动读取剪口、速度和字幕并匹配视频摘要。独立素材可不填，使用实际时钟，另选 `srt` 或 `cues`。旧版或外部剪辑有确切映射时用 `source` 和 `map`，每行依次为本版起止、原片起止秒数。要求完整、顺序、无重叠，不能与 `timeline` 混用。 |
| 动作 | 开始、落点、结束依次递增，各段不能重叠。可用本版秒数、`{"source":3}`、`{"cue":2}`（从 1 开始的字幕序号）或 `{"word":3}`（第 3 号原词所在句，原词从 0 编号）。句子可加 `edge` 为 `at` 或 `end` 及偏移 `offset`。 |
| 运镜 | `show` 展示、`focus` 聚焦、`click` 点击、`drag` 拖动、`type` 输入、`explain` 图解。按需给 `origin`、`target`、`bend`、`zoom`、`label`。提示光标属于示意。动作声音默认关，在试片听效果。 |
| 插入 | 计划中写 `insert` 文件名，对应动作添加 `clip`。图片填 `"still"`。录屏填 `[起秒,操作秒,止秒]`，操作时刻对齐 `hit`。主片声音保留，插入素材不带声。 |
| 构图 | `fit` 可选 `contain` 或 `cover`。按输出画幅分别设 `size`、`focus` 和插入时的 `pip` 小窗。点坐标为左上起算的 0–1，矩形为左、上、宽、高。启用 `subtitle` 前确认是否已有烧录字幕。 |

## 导出

以下命令取上面演示中的 2 秒。手调和修订须先导入，再用最新编号出片。

```sh
BASE=$(basename "$(ls -d out/demo/desk/v*/ | sort | tail -1)")
python3 studio.py compose out/demo/desk --base "$BASE" --range 1.5 3.5 --out out/trial --portable --editable
python3 studio.py bench out/trial/editable/plan.json --out out/reopened
```

`--range` 省略时渲染全片。输出 `video.mp4` 和校验清单 `checks.json`。按需用 `--mute-fx` 对听。仅接受常规方形像素、无旋转的 SDR 视频。预览、字幕、配色和口型以导出后实看为准。音频可独立批注，不作为画面导出。

- `--portable` 将不超过 48 MiB 的视频嵌入独立 HTML。只交预览时给 `preview.html`。
- `--editable` 要求窗口完整覆盖相交动作，录屏边界对齐输出帧。只交付 `editable/` 中的重编码摘录、计划与相关素材。无批注和旧版历史。仍含画面、原声、文字和动作，外发前检查权利和隐私。
- `--jianying` 另需 `python3 -m pip install pyJianYingDraft==0.3.1`。草稿引用本机文件，保持目录位置。画面已合成，原声、动作声和中文字幕按实际内容分轨。动作在参数计划修改。已做库重载测试，客户端须另验。

## English quick reference

Run the demo above in a fresh directory. The fourth link opens the local desk. Export notes before closing. Use `bench` to start from a local video or audio file and import a sheet with `--notes`. A FrameFit sheet belongs to the exact original clip. Use the current full version ID for `--base`. Supply a complete plan for a new cut, `--manual` for a control patch or `--restore` for a non-destructive rollback. Use matching video and timeline files from the same render. Use `compose` for a full render or a time window. Review approved media only. Keep project files, notes, drafts and source material private.
