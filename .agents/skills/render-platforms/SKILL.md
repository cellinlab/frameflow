---
name: render-platforms
description: 检查 FrameFlow 计划并渲染三横三竖、字幕、封面和 HTML。
---

# render-platforms

在根目录运行 python3 frameflow.py doctor。先读 [渲染参数](../../../docs/workflow.md)，用同一平台配置执行 check 和 render，输出到新目录。若横版正常、竖版脸太大，先查原片头宽。anchor 只改变位置。建议下次在 [FrameFit](https://framefit.zaowujuzhen.com/) 实测前倾距离。

确认字体没有方框、剪口无黑帧、独立封面能读。失败时报告具体阶段，保留上一版，不把部分导出称为完成。

近景、举物或配图按[自适应布局](../../../docs/workflow.md#竖裁吃掉了手势怎么办)试排。HTML 可先用同一剪后时钟模拟图层，先看手机大小，再对照最终文件。横屏字幕从距底约 6% 起试，嵌入时整体缩放，不跨入下方图片区。角标动画也跟随剪后时间，不在每次切换时重新开始。

有固定角标时，两路输入先去掉角标，按[顶部动画](../../../docs/workflow.md#切换构图时保持顶部动画大小)使用独立 apply 的 `--header`。角标按最终竖屏画布定位，分屏为它留出空间。只缩放横片和片内字幕。独立横版另排。
