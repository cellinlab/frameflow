<!-- bip:project:start -->
# FrameFlow

[简体中文](README.md) · [Agent entry](.agents/skills/produce-video/SKILL.md) · [Example plan](examples/demo.json)

Cut one talking-head recording and compare six full-length exports on one timeline. Inspect a bilingual line, a portrait crop and the corresponding landscape shot at the same moment. Keep posters and copy separate until review.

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

[Download the offline demo](https://github.com/cellinlab/frameflow/releases/download/v0.1.0/frameflow-demo.zip) · 下载后解压，打开 demo/index.html，无需安装即可审片。

## Checks

```sh
python3 -m unittest discover -s tests
python3 scripts/check_template.py --project
```

Local CLI · [BIP template](https://github.com/cellinlab/vibecoding-bip-template) · [Design and limits](specs/VISION.md)

## Acknowledgments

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
