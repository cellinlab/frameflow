<!-- bip:project:start -->
# FrameFlow

[简体中文](README.md) · [Agent entry](.agents/skills/produce-video/SKILL.md) · [Example plan](examples/demo.json)

Cut one talking-head recording and compare six full-length exports on one timeline. Inspect a bilingual line, a portrait crop and the corresponding landscape shot at the same moment. Keep posters and copy separate until review.

## v0.3.0

FrameFlow v0.3.0 adds single-video, standalone audio, and six-screen review with manual JSON export and import. `studio.py bench` matches FrameFit `framefit-notes.json` to the source video, compares source and edit timelines, protects clips and pacing, and creates rollback versions. `studio.py compose` inserts screen recordings and images by sentence, source position, or time with cursor, zoom, optional action SFX, and person PiP, supporting test segments, landscape or vertical framing, editable excerpts, offline preview, or Jianying drafts needing client checks. Screenshots and compositing require Pillow.

[Workbench CLI](docs/workbench.md) · [Checks](specs/v0.3.md)

## v0.2.0

FrameFit focuses on framing before you shoot, while FrameFlow handles post-production, and v0.2.0 lets you use FrameFit's exported framing JSON via `init --fit`. For talking-head post-production, you can mark protected word segments for segmented speed adjustments, audition two versions by original word position, jump to cuts for re-listening, and review in a six-screen view, alongside range-based cover candidates, companion audio tracks and chapters, per-platform file checks, and optional Jianying drafts. To try the offline demo first, download `frameflow-demo.zip`, unzip it, and open `demo/index.html`, which contains only test images and test audio with no human voice.

[CLI reference](docs/studio.md) · `python3 studio.py demo out`

## Try it offline

Use Python 3.10+, FFmpeg with libass and libx264, FFprobe and a CJK font. On macOS try `brew install ffmpeg-full`. Run from the repository root.

```sh
python3 frameflow.py doctor
python3 frameflow.py demo demo
```

Open `demo/index.html`. The synthetic clip uses color bars, a tone and a sample word list. Scrub to 1.5 seconds, expand a platform name for copy or switch to posters. No account or API key is needed. Use a fresh output directory for each run.

## Your recording

Give a coding agent the [producer skill](.agents/skills/produce-video/SKILL.md) and your [creator preferences](context/creator.example.md), or edit the plan by hand. Keep private files under `private/`. The agent proposes cuts, captions, translations and copy. The CLI imports word timings, checks the plan and renders it locally. It does not call a hosted model or publish.

```sh
python3 frameflow.py init private/take.mp4 private/words.json private/plan.json
# Fill keep, captions and posts using examples/demo.json before continuing.
python3 frameflow.py check private/take.mp4 private/plan.json
python3 frameflow.py render private/take.mp4 private/plan.json private/v1 --short 360
```

Use a normalized array of [word, start seconds, end seconds] rows, Whisper word JSON or Doubao utterances with millisecond word timings. Keep ranges and caption ranges use inclusive zero-based word indices. Set anchor to 0.5 for a centered crop. Set cover_times by platform in edited seconds. Omit --short for 1080. See the [Chinese workflow guide](docs/workflow.md) and [Vibe Coding vocabulary](context/hotwords.txt).

[Platform presets](context/platforms.json) produce portrait videos for WeChat Channels, Douyin and Xiaohongshu, plus landscape for Bilibili, YouTube and X. The last four use bilingual captions. Outputs include MP4s, ASS captions, JPG posters, post copy, a source time map and a local Chinese review UI. Check framing and font support on a short clip first. Preview sync is approximate and depends on device decoding capacity.

X exports use the poster for frame one and return to the original timeline on frame two. To change it, render again with `--x-cover` and a JPEG matching the output dimensions.

## FrameFit · 拍摄前检查取景

[打开 FrameFit](https://framefit.zaowujuzhen.com/) · [使用说明](https://zaowujuzhen.com/tools/framefit) · [FrameFit 源码](https://github.com/cellinlab/framefit)

拍摄前坐直再向前倾，看竖屏会不会切到头。FrameFlow 可以调整裁切位置，画面以外的肩膀得在拍摄时留出来。

## 真人 IP 与封面

[角色参考模板](context/identity.example.md) · [我用 17 张生活照，做了一套可复用的真人 IP 母版](https://zaowujuzhen.com/articles/wo-yong-17-zhang-sheng-huo-zhao-zuo-le-yi-tao-ke-fu-yong-de-zhen-ren-ip) · [从真人母版到内容封面](https://zaowujuzhen.com/articles/cong-zhen-ren-mu-ban-dao-nei-rong-feng-mian-rang-biao-qing-dong-zuo-he)

[Download the offline demo](https://github.com/cellinlab/frameflow/releases/download/v0.3.0/frameflow-demo.zip) · 下载后解压，打开 demo/index.html，无需安装即可审片。

## Checks

```sh
python3 -m pip install "Pillow>=10"
python3 -m unittest discover -s tests
python3 scripts/check_template.py --project
```

Local CLI · [BIP template](https://github.com/cellinlab/vibecoding-bip-template) · [Design and limits](specs/VISION.md)

## Acknowledgments

For the shared workflow across FrameFit and FrameFlow, special thanks to Paidax01 for [FrameGo](https://github.com/Paidax01/framego-skill) on annotation and revision ideas, and to Shouzhuo03 (守拙) for [Shouzhuo Cursor](https://github.com/Shouzhuo03/Shouzhuo-Cursor-Skill) on cursor paths and rebound and [Shouzhuo SFX](https://github.com/Shouzhuo03/Shouzhuo-SFX-skill) on action sound design. All three are method references with independent implementations. FrameFit handles framing and annotation only, while cursor and sound effects live in FrameFlow.

Special thanks to [lishanglong90/koubou-video-edit](https://github.com/lishanglong90/koubou-video-edit) for method references on cuts, speed changes, and time conversion, and to [oil-oil/oil-media-skills](https://github.com/oil-oil/oil-media-skills) along with its related projects for ideas on spoken-language handling, frame selection, and review. These projects served as workflow method references for FrameFlow and are not software dependencies. Other referenced projects are listed separately in a full table.

| [Sources and revisions](specs/v0.2.md) | Method reviewed |
| --- | --- |
| [lishanglong90/koubou-video-edit](https://github.com/lishanglong90/koubou-video-edit/tree/b62cc1a6594522e7d8ec23d82d0753d6178ed836) | Pause review and retimed cuts |
| [oil-oil/oil-media-skills](https://github.com/oil-oil/oil-media-skills/tree/c7d154a8cd96dbceab933ace010f7690160c472d) | Same-window topic comparisons and spoken phrasing |
| [oil-oil/video-editor](https://github.com/oil-oil/video-editor/tree/c3176ce97c9ab2f356bc51a88194630808d89ad7) | Protect the usable retake |
| [oil-oil/oil-studio-skill](https://github.com/oil-oil/oil-studio-skill/tree/2fa3023be2616a0417113a2c1f92421e1a48a019) | Check for one-off screen actions |
| [oil-oil/oil-cover](https://github.com/oil-oil/oil-cover/tree/8fdff94fba434d114502c4ee9fd02c5c07f279ab) | Sample by interval and inspect both crops |
| [oil-oil/oil-subtitle](https://github.com/oil-oil/oil-subtitle/tree/1186fa618bbaf5fcf5898fee5cd6dfe79240403d) | Propose glossary entries from corrections |
| [oil-oil/oil-slide](https://github.com/oil-oil/oil-slide/tree/1485b3a35adc04247ac9552d37e85e53cec6df70) | Inspect adjacent frames in sequence |
| [oil-oil/oil-video](https://github.com/oil-oil/oil-video/tree/7b18f479b2c28b884164eed27eb1979488b21f2a) | Review pacing with sound |
| [oil-oil/xhs-check](https://github.com/oil-oil/xhs-check/tree/c3a781dbfe632dbd0d80e6f0ec6138211bc659b3) | Spot-check frames for private details |
| [oil-oil/video-publisher-skill](https://github.com/oil-oil/video-publisher-skill/tree/b615eacfbd41dde0e268e7e2a52fe6bd69011409) | Check delivery fingerprints by platform |

[pyJianYingDraft](https://github.com/GuanYixuan/pyJianYingDraft) · Optional Jianying draft export.


Thanks to JinchenMa and Defou for sharing the projects that informed our multiplatform talking-head video workflow.

- We took cues on keeping phrases together in captions and checking caption placement in each aspect ratio from [JinchenMa AI Video Editing](https://github.com/jinchenma94/jinchenma-ai-video-editing).
- We took the idea of keeping a video's assets in one folder and matching exports and covers to each platform from [JinchenMa Social Publisher](https://github.com/jinchenma94/jinchenma-social-publisher).
- Our experiments with platform-specific end cards that invite viewers to follow drew on [click-follow](https://github.com/wangdefou-dev/click-follow).

Use [FrameFit](https://github.com/cellinlab/framefit) to check landscape and portrait framing before recording. FrameFlow started from the [Vibe Coding / BIP template](https://github.com/cellinlab/vibecoding-bip-template), renders locally with [FFmpeg](https://ffmpeg.org/), and can import word-level timestamps from [Whisper](https://github.com/openai/whisper).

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

## License

[MIT](LICENSE)。使用模板请保留原许可证中的版权和许可声明。作者介绍、联系与赞助区是可配置内容，不是额外的授权条件。
