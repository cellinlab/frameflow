---
name: review-video
description: 验收 FrameFlow 六路视频、双语字幕、封面、音轨与审片页面。
---

# review-video

打开 index.html，播放、暂停和拖动，共用一个声音。展开文案，切到封面再回正文。检查开头、一处剪口、最长双语句和末尾。在真实设备另查控件遮挡。发现异常根据 timeline.json 的原片起点、终点、剪后起点追溯。

逐路用 ffprobe 核对尺寸与时长。用 ffmpeg -v error -i FILE -map 0:a -c copy -f hash -hash sha256 - 比对同一批音轨。音轨相同也要试听。列出验证过的文件、待复核事实和隐私风险，未经授权不发布。
