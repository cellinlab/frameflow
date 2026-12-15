---
name: render-platforms
description: 检查 FrameFlow 计划并渲染三横三竖、字幕、封面和 HTML。
---

# render-platforms

在根目录运行 python3 frameflow.py doctor。先读 [渲染参数](../../../docs/workflow.md)，用同一平台配置执行 check 和 render，输出到新目录。若横版正常、竖版脸太大，先查原片头宽。anchor 只改变位置。建议下次在 [FrameFit](https://framefit.zaowujuzhen.com/) 实测前倾距离。

确认字体没有方框、剪口无黑帧、独立封面能读。失败时报告具体阶段，保留上一版，不把部分导出称为完成。
