---
name: transcribe-speech
description: 准备 FrameFlow 的豆包、Whisper 或标准逐词记录，初始化计划。
---

# transcribe-speech

检查私有目录中的原片和音轨。参考 [热词](../../../context/hotwords.txt)，按当期增减，识别结果才是校对起点。外部转写先确认服务、计费、传出的内容。不要索要聊天中的凭据。无网络时用已有本地记录或已装好的本地识别模型。

按 [输入格式](../../../docs/workflow.md) 执行 init。抽查开头、长停顿和结尾的音画时间，分清秒与毫秒。只有句级时间时停在转录稿，不能虚构逐词记录。交付原始响应位置、未改词表、疑似专名和计划位置。
