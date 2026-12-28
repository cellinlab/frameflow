<!-- bip:project:start -->
# FrameFlow

[English](README.en.md) · [操作手册](docs/workflow.md) · [制作 Skill](.agents/skills/produce-video/SKILL.md)

一条口播只剪一次。先在同一根进度条看三竖三横，再决定改哪一处字幕、哪一张封面。所有导出都在本地。

[下载六屏审片示例](https://github.com/cellinlab/frameflow/releases/download/v0.3.0/frameflow-demo.zip) · 下载后解压，打开 demo/index.html，无需安装即可审片。

## v0.3.0

FrameFlow v0.3.0 支持单个视频、独立音频审片与六屏批注，JSON 需手动导出导入。把 `framefit-notes.json` 交给 `studio.py bench`，可匹配同一原片并对照时间线，保护片段节奏，回退生成新版本。用 `studio.py compose` 按句子或时间插入录屏和图，叠加鼠标、推近、可选动作声与小窗。可试渲一段并导出预览或剪映草稿，草稿仍需在客户端检查。截图与合成需安装 Pillow。

[审片与局部试渲](docs/workbench.md) · [交接与验证](specs/v0.3.md)

## v0.2.0

FrameFit 专注开拍前的取景，FrameFlow 负责后续的后期处理，v0.2.0 支持通过 `init --fit` 使用 FrameFit 导出的构图 JSON。你可以给口播标记保护词段并分段变速，按原词定位试听两个版本、跳到剪口复听和六屏审片，也能按区间选封面候选、整理随片音轨和章节、做分平台文件校验以及选用剪映草稿。想先离线看看效果，可以下载 `frameflow-demo.zip`，解压后打开 `demo/index.html`，里面只包含测试图和测试音，没有人声。

[操作与参数](docs/studio.md) · `python3 studio.py demo out`

## 在电脑上试一次

需要 Python 3.10+、带 libass 和 libx264 的 FFmpeg、FFprobe 和中文字体。macOS 可用 `brew install ffmpeg-full`。在本仓库根目录运行以下命令。

```sh
python3 frameflow.py doctor
python3 frameflow.py demo demo
```

打开 `demo/index.html`。试着拖到 1.5 秒，检查剪掉一个语气词后下一句的位置。点平台名看文案，切换封面检查标题。示例是色块、提示音与模拟词表，无需账号或 API。重复运行请换一个新输出目录。

## 换成自己的视频

让编程助手在仓库内读取制作 Skill。试着说“先试剪十秒，列出拟删口癖和拿不准的人名，给我六屏审片页”。按 [逐词输入和渲染步骤](docs/workflow.md) 放入原片与同源词表。也可手工填写 [计划](examples/demo.json)。

- Agent 负责剪辑判断、双语断句、标题和配文。CLI 导入豆包或 Whisper 逐词 JSON，校验计划并用 FFmpeg 渲染。没有内置收费转写或发帖服务。
- 视频号、抖音、小红书默认竖屏。B 站、YouTube 和 X 默认横屏。后四路含英文。[平台配置](context/platforms.json) 可以按栏目调整。
- 输出包含六条 MP4、ASS 字幕、独立标题 JPG、文案 JSON、剪辑时间映射和本地审片页。正式版默认短边 1080。先试低清，检查裁头、缺字和声音再导出。
- [创作者 Context](context/creator.example.md) 保存长期偏好。[热词样例](context/hotwords.txt) 提供 Vibe Coding 相关词。建议从用户确认的反馈中一次只更新一条规则，保留上一期计划。

X 视频默认将标题图写入首帧，第二帧恢复口播。自选图用 [`--x-cover`](docs/workflow.md#x-视频首帧) 重新渲染。

## FrameFit · 拍摄前检查取景

[打开 FrameFit](https://framefit.zaowujuzhen.com/) · [使用说明](https://zaowujuzhen.com/tools/framefit) · [FrameFit 源码](https://github.com/cellinlab/framefit)

拍摄前坐直再向前倾，看竖屏会不会切到头。FrameFlow 可以调整裁切位置，画面以外的肩膀得在拍摄时留出来。

## 真人 IP 与封面

[角色参考模板](context/identity.example.md) · [我用 17 张生活照，做了一套可复用的真人 IP 母版](https://zaowujuzhen.com/articles/wo-yong-17-zhang-sheng-huo-zhao-zuo-le-yi-tao-ke-fu-yong-de-zhen-ren-ip) · [从真人母版到内容封面](https://zaowujuzhen.com/articles/cong-zhen-ren-mu-ban-dao-nei-rong-feng-mian-rang-biao-qing-dong-zuo-he)

## 验证安装与项目配置

```sh
python3 -m pip install "Pillow>=10"
python3 -m unittest discover -s tests
python3 scripts/check_template.py --project
```

本地命令行工具 · [BIP 模板](https://github.com/cellinlab/vibecoding-bip-template) · [设计与限制](specs/VISION.md)

## 鸣谢

FrameFit 与 FrameFlow 的共同工作流特别鸣谢 Paidax01 的 [FrameGo](https://github.com/Paidax01/framego-skill)（批注与修订思路），以及守拙 Shouzhuo03 的 [Shouzhuo Cursor](https://github.com/Shouzhuo03/Shouzhuo-Cursor-Skill)（光标路径与回弹）和 [Shouzhuo SFX](https://github.com/Shouzhuo03/Shouzhuo-SFX-skill)（动作声设计）。以上三项均为方法参考，相关功能均独立实现。FrameFit 只负责取景与标注，光标与音效在 FrameFlow。

这一版工作流梳理中，特别感谢 [lishanglong90/koubou-video-edit](https://github.com/lishanglong90/koubou-video-edit) 在剪口、变速与时间换算上带来的参考，也感谢 [oil-oil/oil-media-skills](https://github.com/oil-oil/oil-media-skills) 及其关联项目在口语、选帧与复核思路上的启发。这些项目是整条工作流的方法参考，并非本项目的软件依赖。其他参考项目另有完整表格供查阅。

| [学习来源与版本](specs/v0.2.md) | 借鉴的方法 |
| --- | --- |
| [lishanglong90/koubou-video-edit](https://github.com/lishanglong90/koubou-video-edit/tree/b62cc1a6594522e7d8ec23d82d0753d6178ed836) | 剪口与停顿、变速后的时间换算 |
| [oil-oil/oil-media-skills](https://github.com/oil-oil/oil-media-skills/tree/c7d154a8cd96dbceab933ace010f7690160c472d) | oil-content-plan 同周期选题对照、oil-video-script 口语样本 |
| [oil-oil/video-editor](https://github.com/oil-oil/video-editor/tree/c3176ce97c9ab2f356bc51a88194630808d89ad7) | 重说时保留后一次有效表达 |
| [oil-oil/oil-studio-skill](https://github.com/oil-oil/oil-studio-skill/tree/2fa3023be2616a0417113a2c1f92421e1a48a019) | 保护录屏里唯一一次操作 |
| [oil-oil/oil-cover](https://github.com/oil-oil/oil-cover/tree/8fdff94fba434d114502c4ee9fd02c5c07f279ab) | 按区间选帧，分别检查横竖构图 |
| [oil-oil/oil-subtitle](https://github.com/oil-oil/oil-subtitle/tree/1186fa618bbaf5fcf5898fee5cd6dfe79240403d) | 从字幕修订提出词表候选 |
| [oil-oil/oil-slide](https://github.com/oil-oil/oil-slide/tree/1485b3a35adc04247ac9552d37e85e53cec6df70) | 连看相邻画面 |
| [oil-oil/oil-video](https://github.com/oil-oil/oil-video/tree/7b18f479b2c28b884164eed27eb1979488b21f2a) | 带声预览，复核节奏 |
| [oil-oil/xhs-check](https://github.com/oil-oil/xhs-check/tree/c3a781dbfe632dbd0d80e6f0ec6138211bc659b3) | 抽样复核画面隐私 |
| [oil-oil/video-publisher-skill](https://github.com/oil-oil/video-publisher-skill/tree/b615eacfbd41dde0e268e7e2a52fe6bd69011409) | 逐平台核对交付版本 |

[pyJianYingDraft](https://github.com/GuanYixuan/pyJianYingDraft) · 仅导出剪映草稿时需要。


感谢金尘马和得否开源这些项目，给我们的多平台口播工作流提供了参考。

- 字幕断句时保留完整的词组，并逐个检查不同画幅里的字幕位置。参考了 [金尘马 AI 视频剪辑](https://github.com/jinchenma94/jinchenma-ai-video-editing)。
- 把同一条内容的素材放在一起，按平台匹配视频和封面。参考了 [马上发](https://github.com/jinchenma94/jinchenma-social-publisher)。
- 为不同平台试做引导关注的片尾时，参考了 [click-follow（点开就关注）](https://github.com/wangdefou-dev/click-follow)。

拍摄前可以用 [FrameFit](https://github.com/cellinlab/framefit) 检查横竖屏取景。FrameFlow 从 [Vibe Coding / BIP 模板](https://github.com/cellinlab/vibecoding-bip-template) 初始化，用 [FFmpeg](https://ffmpeg.org/) 在本地渲染，也支持导入 [Whisper](https://github.com/openai/whisper) 导出的逐词时间戳。

## 造物矩阵

[来造物矩阵分享你的实践](https://zaowujuzhen.com/about) · [GitHub 读者月度会员礼物](https://zaowujuzhen.com/prime?plan=monthly&discount=GITHUB)，每个账号限一次，实际权益以页面为准。

<!-- bip:project:end -->

<!-- bip:creator:start -->
## 关于作者

你好，我是 **Cell 细胞**。我写代码，也写文章，把好奇心做成作品，探索更自主的工作与生活。

- [个人站 · cellinlab.com](https://cellinlab.com/)：作品、文章与联系入口。
- [造物矩阵](https://zaowujuzhen.com/about)：连接正在创造的人、作品与实践；公开创作记录、会员内容与交流是其中的一部分。
- [X · @cellinlab](https://x.com/cellinlab)：公开探索和开发进展。

扫码加我微信，备注 **GitHub** 就行。点击图片可查看原图。

<table>
  <tr>
    <td align="center" width="33%"><a href="public/wetouch/wechat.webp"><img src="public/wetouch/wechat.webp" alt="Cell 细胞个人微信二维码" width="180"></a><br>个人微信</td>
    <td align="center" width="33%"><a href="public/wetouch/wechat-channels.webp"><img src="public/wetouch/wechat-channels.webp" alt="Cell 细胞视频号二维码" width="180"></a><br>视频号</td>
    <td align="center" width="33%"><a href="public/wetouch/wechat-official.webp"><img src="public/wetouch/wechat-official.webp" alt="Cell 细胞呀微信公众号二维码" width="180"></a><br>公众号 · Cell 细胞呀</td>
  </tr>
</table>

## 赞助

如果这些项目对你有帮助，也欢迎支持我的持续探索。

<table>
  <tr>
    <td align="center" width="50%"><img src="public/sponsor/zfb.webp" alt="支付宝赞助二维码" width="180"><br>支付宝</td>
    <td align="center" width="50%"><img src="public/sponsor/wx.webp" alt="微信赞赏二维码" width="180"><br>微信赞赏</td>
  </tr>
</table>
<!-- bip:creator:end -->

## 许可证

[MIT](LICENSE)。使用模板请保留原许可证中的版权和许可声明。作者介绍、联系与赞助区是可配置内容，不是额外的授权条件。
