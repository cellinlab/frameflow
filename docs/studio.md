# FrameFlow v0.2 · 复剪和交付

Python 3.10+，FFmpeg 含 libass、libx264，FFprobe，中文字体。命令从仓库根目录执行。示例只使用测试图与单音。生成的页面离线使用，请保留整个目录。

~~~sh
python3 frameflow.py doctor
python3 studio.py demo out/practice
~~~

打开 `out/practice/index.html`。先点两版对听的「三竖三横」，再看「对一下字幕」。前一句从 2 秒移到 1.5 秒。后一句从 3.5 秒移到 2.7 秒，既有半秒的删除，又有前一小段的变速。两版计划、原视频和分站校验表均可检查。

## 自有视频

~~~sh
python3 frameflow.py init take.mp4 words.json private/v1.json --fit framefit.json
# Review the plan before rendering. Keep private/ and out/ local.
python3 frameflow.py check take.mp4 private/v1.json
python3 studio.py inspect take.mp4 private/v1.json out/v1-report.json
python3 frameflow.py render take.mp4 private/v1.json out/first --short 360
~~~

先建好 private 和 out。词表和平台字段见[基础流程](workflow.md)。可选 `--fit` 从 [FrameFit](https://github.com/cellinlab/framefit) v1 JSON 只读竖裁位置 anchor。要求同画幅、无旋转、方形像素的横片。它不能修正机位或推断镜头没变。换了机位请重测。

- 可选 `init --join-shared` 把相邻且起止时间完全相同的字按原顺序拼成一个词。原始文件不变，后续按新计划词号工作。局部重叠仍需复核。
- keep 和 captions 的词号从零开始，包含两个端点。保留原始 words。只在 captions 里校正识别错误。
- 可选 `"protect": [[3,4,"保留前后对照"]]`。每组必须完整留在一个 keep 区间中。先听懂为什么转念，再决定保护什么。停顿、重复或跑题都不能自动判删。
- 可选 `"rates": [1,1.25]`。每个保留区间对应一个 1 至 2 的倍速，默认原速。字幕、封面和章节按剪后秒数复核。字幕不得跨过已删除的词。先确认原速剪口，不能为了压时间自动加速。
- inspect 输出各处省略的原词号和原声区间、字幕修订候选、超过每秒 9 个中文字符或 21 个英文字符的提醒。字符含标点。断句、翻译和口误均需人工确认，不能批量回写词表。

## 对照两次导出

复制计划为 v2，改 keep、rates、captions、posts 或 cover_times，再渲染到 out/second。保留原片和第一版。

~~~sh
python3 studio.py compare out/first out/second out/pair
python3 studio.py frames out/second out/frames --groups 6
python3 studio.py audit out/first out/a.json
python3 studio.py audit out/second out/b.json --previous out/a.json
~~~

- compare 仅比较同一源文件与相同词表。打开 pair/index.html。按两边的字幕边界拆行，显示各自所在整句。跳转用共有原词号，单边缺词时只播放有它的一版。剪口按钮从前 0.6 秒开始。EN ↑ 标出新超过参考读速的英文。只复制两版 bili.mp4。
- frames/index.html 每个时段取三帧，时间在剪后轴上。候选含烧录字幕。回看片源、隐私和横竖构图，把选定秒数填入 cover_times 后另出新目录。空缺可以保留。
- audit 逐站检查视频时长、音频负载、封面尺寸及画幅，记录视频、字幕、封面和文案的 SHA-256。第二份报告的 changed 按站列出变动项。逐帧隐私、授权、标题事实和远端发布状态需另查。报告不执行上传。
- 使用自定义平台时，check、inspect、render 都传入同一份 `--platforms`。

## 听版和剪映

~~~sh
python3 studio.py podcast out/second out/listen --chapters private/chapters.json
# Optional, in an isolated environment
python3 -m pip install pyJianYingDraft==0.3.1
python3 studio.py draft take.mp4 out/second out/editable
~~~

章节格式为 `[[0,"开头"],[3,"方法"]]`，按递增保留词号排列。省略参数时按字幕生成定位表。听版从 bili.mp4 复制 AAC 并核对负载，视频播客沿用该横版。square-proof.jpg 只是居中试裁，另审文字和脸。独立重剪的音频需重建章节，不沿用这份时间表。

剪映基础草稿含原片分段、目标速度和可编辑中文字幕。输出到新目录，保存后由库重新载入。它引用原片绝对路径，不含成片特效、独立封面或账号信息。勿公开工程，勿覆盖客户端项目，导入副本后再复核画面和声音。

## English quick reference

Run the demo command above and open the local index. Word ranges are zero-based and inclusive. Optional protect ranges must stay inside a single keep range. Rates map one-to-one to keep ranges. Compare uses the same original word list across edits. Inspect suggests corrections for human review. Frame candidates and chapter times follow the edited clock. Audit compares local delivery hashes. Podcast copies the landscape audio. Draft export requires the optional Python library and retains absolute local source paths. Keep all personal exports private.
