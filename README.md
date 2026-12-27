# 金韭菜实验室｜同一个 AI 角色，换衣服、换场景、换镜头

给 AI 短剧、固定 IP、虚拟演员创作者的非商业实测复现笔记。这不是 SleepyZone 官方项目，也不是我们开发的角色工坊。

## 原作者与来源
- **SleepyZone — SleepyZone Character Studio / 角色工坊**：[源码及文档](https://github.com/sleepy-zone/sleepy-character-lab)。
- [角色工坊方法技能](https://github.com/sleepy-zone/sleepy-character-lab/tree/main/skills/sleepy-character-studio)；[独立 360° 转台技能](https://github.com/sleepy-zone/sleepy-character-lab/tree/main/skills/sleepy-character-orbit)。
- [Lightricks LTX 2.5](https://huggingface.co/Lightricks/LTX-2.5)；[ComfyUI 官方教程](https://docs.comfy.org/tutorials/video/ltx/ltx-2-5)；[Practical-RIFE](https://github.com/hzwer/Practical-RIFE)。

角色工坊源码采用 PolyForm Noncommercial 1.0.0，商业使用需另行向原作者获得许可：[许可](https://github.com/sleepy-zone/sleepy-character-lab/blob/main/LICENSE)、[商用说明](https://github.com/sleepy-zone/sleepy-character-lab/blob/main/COMMERCIAL-LICENSE.md)。LTX 2.5 模型也有自己的许可与下载条件。请自行阅读遵守。这里不重新分发原作者源码、模型、原始图片、声音或凭证，只分享我们整理的测试步骤、原创提示词和 API 参数。这是学习/评测记录，不代表商业使用已获授权。

## 最简单的复现路径（不用先学建模）

### 1. 给角色建档
先用支持参考图的图片模型生成一张自己有权使用的清晰、单人完整母图。选定人物后，不再让模型重新设计脸。用母图请求六格表（正面、侧面、背面、四分之三、两个脸部近景）。检查脸型、眉眼、发型、体型、衣服和鞋是否一致。另存母图与角色卡。我们用的是 Gemini Neon 高；你可选择自己能合法使用的参考图模型。

### 2. 旋转台不是三维模型
按照作者独立 skill 文档，让助手生成四组相邻方向的视角图，各组首尾匹配、每张五个角度，去掉重合之后共有16个锚点。只变观察方向，不变人物、服装、姿态。按文档运行 setup_runtime、orbit init、prepare、render。用 prepare 的 review.png 检查正、左、背、右、正的闭环，确认人物没被裁掉。不能把左侧图镜像冒充右侧图。原作者提供本地 RIFE 插帧及离线 HTML viewer。我们的试验输出是 8 秒 × 48fps = 384 帧，另有 HTML 和 ZIP；侧后角度由 AI 推测，不是真3D。中间角度有跳跃，网页在我们电脑上未完成交互验收。

### 3. 给每个剧情镜头生成关键帧
每次都用同一张母图与角色卡作为身份参照，只改变剧情所需的衣服、背景、动作和镜头。把角色图当参考，不是每个镜头重新抽一张脸。先画出明确的起始画面和结束画面（需要换地点、开门、拿东西时尤其重要）。在关键帧阶段纠正脸、手、穿帮。见 prompts.md。

### 4. 用视频模型让关键帧动起来
我们用本地 ComfyUI 0.46.3 和 LTX 2.5 distilled BF16，视频模型独立于角色工坊。普通用户从 ComfyUI 官方 First & Last Frame to Video (LTX-2.5) 模板开始，指定自己的首尾图；单首帧也可以做短动作。先按小尺寸短视频验证（例如 448×768 或 640×384、97帧/24fps），再增大尺寸。小显存配置请优先参考官方低精度模型及教程，我们未实测它们，不能保证某张卡可跑。

实测配置：
- 官方 BF16 distilled transformer、Gemma4 编码器、video/audio VAE（四个核心文件合计约70.12GB）。不必为单次测试下载122GB完整包。
- 864×1536、24fps；第一幕/第三幕各97帧，第二幕121帧；总计13.125秒315帧。
- FLF：LTXVAddGuide 首帧0、尾帧-1，strength 0.7；LTXVPreprocess img_compression 18；DualCFG video/audio = 1/1；Euler ancestral eta=0；八步 distilled sigmas；VAE tiled decode。
- 96GB卡实测推门约84秒，总显存采样峰值约72740MiB；其他尺寸、精度、GPU和驱动会改变结果。不是最低硬件要求。
- first-last.api.json 与 first-frame.api.json 为实测 API 图整理版：将自己的首帧命名为 first.png、尾帧命名为 last.png 放入 ComfyUI input，修改 CLIPTextEncode 正负向提示词，确认对应权重已在模型目录。API JSON 不是可直接拖进画布的可视化工作流；新手建议官方模板，技术用户可用 run_workflow.py 调用本机已运行的 ComfyUI（不安装模型、不下载权重、不上传至外网）。

### 5. 真实效果和验收
脸型和发型总体稳定，换装与换场景后仍能认出同一个人；笑容较自然。开门成功，但迈步动作不足。未做严格有/无角色卡对照，不能给出改善百分比或保证永远不变脸。
每个镜头看首帧、中段、尾帧、手与物体接触、脸和发型；关注换装前后是否仍像同一人；完整解码输出，检查帧数和时长。

## 文件
- prompts.md：可复用的原创提示词框架。
- first-frame.api.json：单首帧流程 API 参数。
- first-last.api.json：首尾帧流程 API 参数。
- run_workflow.py：本机 ComfyUI 提交器。
- crypto金韭菜 · 自己的复现实测笔记，2026-12-28。SleepyZone、Lightricks、ComfyUI 与 RIFE 的贡献均归各自原作者。

### API 用户运行示例
先在自己的电脑上安装、启动 ComfyUI，确认队列空闲，再在本目录的终端运行以下命令（技术用户可按脚本帮助设置自己电脑的服务地址；这不是在线演示网站）：
python run_workflow.py first-last.api.json
用于复现实测节点组合。修改 prompts 和输入图后再提交；公开版已做语法和节点引用校验，未另起完整GPU生成。


