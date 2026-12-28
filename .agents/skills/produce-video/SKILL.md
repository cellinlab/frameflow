---
name: produce-video
description: 用 FrameFlow 制作多平台视频，或为单条视频、录屏、独立音频建立本机批注工作台。
---

# produce-video

[本机审片与试片](../../../docs/workbench.md)　单片审阅直接用 bench。需要复剪时先和当前版对齐。只做审片不要求填六路文案或生成多路成片。制作新的六屏口播按下方步骤开展。

在仓库根目录工作。读 [操作手册](../../../docs/workflow.md) 和存在的 private/creator.md。确认当期源文件、受众、语言和授权，不需要个人材料也可以先跑 demo。保护原片与上一版输出。只有用户指明外部服务和范围时才传出素材。

1. [逐词准备](../transcribe-speech/SKILL.md) 交出同源词表和带哈希的计划。已有同源词表就复用。
2. [口播精剪](../edit-speech/SKILL.md) 填写 keep、captions。先在短样上核对原声，疑难点留给人判断。
3. [文案](../package-content/SKILL.md) 和 [封面](../generate-covers/SKILL.md) 读取同一份核实过的口播，写入 posts 与 cover_times。
4. [渲染](../render-platforms/SKILL.md) 先用 360 短边出审片版。按请求决定是否再出高清。
5. [验收](../review-video/SKILL.md) 返回实际路径、删改清单、待核点和测试范围。不要代发。只在用户明确长期适用时更新私人偏好。

Agent 在会话中完成判断和填表。CLI 不会替你生成文案或调用模型。

需要归档时按[归档公开版本](../../../docs/workflow.md#归档公开版本)核实实际采用的版本。保留原件，区分已公开内容和未公开素材，不把个人资料写入共享示例。

## [复剪与交付](../../../docs/studio.md)

先确定这是日记、教程还是访谈。日记看转念过程，教程看操作是否可复现，访谈看提问和回答是否接得上。用原速保守版作基准，另存紧凑候选。两版都交给审片，不用时长给候选排名。
