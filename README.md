# MyOldPhone · 个人工作屏

把闲置的安卓手机或平板放在显示器旁，随时查看工作摘要。Mac（苹果电脑）或 Windows（视窗系统）电脑负责采集数据，手机负责显示。工作屏只读，不提供远程控制或审批入口。

当前版本为 **0.9.1**。工作屏默认打开「工作」页，左右滑动切换四页，支持横竖屏、自动轮播和夜间时钟。

| 页面 | 显示内容 |
| --- | --- |
| 额度 | Codex（编程助手）的 5 小时和每周剩余额度，以及近 24 小时词元用量。缺失的额度窗口不会用词元数推算 |
| 工作 | 时钟、Claude Code（编程助手）待处理数、近期安排或用量摘要 |
| 通知与桌宠 | 键鼠联动的桌宠。Mac 还可显示微信和 Teams（协作应用）的程序坞角标，不读取聊天正文 |
| 安排 | 月历。Mac 可选读已授权的指定日历，显示本周安排和下一项日程，默认关闭 |

## 获取源码

工作屏依赖 [PhoneBox（手机信息面板）v0.13.3](https://github.com/ersinkoc/phonebox/tree/v0.13.3) 的网页和许可文件。首次使用时先克隆本项目，再把独立的上游仓库克隆到 `phonebox/`，与 `desk/` 同级。

```sh
git clone https://github.com/maclaylq/myoldphone.git
cd myoldphone
git clone --origin upstream --depth 1 --branch v0.13.3 https://github.com/ersinkoc/phonebox.git phonebox
git -C phonebox rev-parse HEAD
```

最后一条命令应输出 `00c0459f4ae510ac7f793fd7a192f2b12f5a86f4`。已有上游目录时只需核对提交。

## 连接手机

- **Mac** 首次通过数据线安装和配对，之后可用无线局域网。环境要求和启动命令见 [Mac 配对与运行](desk/README.md#mac-配对与运行)。
- **Windows** 在电脑和安卓设备上分别安装工作屏，连接同一局域网，选择电脑并在两端核对配对码。桌面窗口使用 WebView2（内嵌网页运行环境），安装包由 Inno Setup（安装包制作工具）生成。详见[安装与构建说明](desk/README.md)。

仓库仅保留源码、素材和调研记录。安装包和真机截图保存在本机的 `desk/out/`，签名材料、证书和配对凭据保存在 `desk/.private/`，这两个目录均排除在版本控制之外。

> **仅在可信网络启用 Mac 的 `--wifi`。** 该选项也会在端口 `18766` 开放免登录的明文网页。同一子网内能打开网页的人可看到工作摘要和桌宠联动时的实时键帽状态。省略此选项可只使用有线连接和本机网页。

## 使用的开源项目

| 项目 | 在工作屏中的用途 |
| --- | --- |
| [PhoneBox](https://github.com/ersinkoc/phonebox) · [MIT（麻省理工学院许可证）](https://github.com/ersinkoc/phonebox/blob/v0.13.3/LICENSE) | 复用网页组件注册表、网格布局、翻页、月历和夜间模式。[面板发布程序](desk/webfiles.py)在内存中加入本项目的组件与布局。电脑数据服务、安卓外壳和配对流程由本项目实现 |
| [PyObjC（苹果系统接口桥）](https://github.com/ronaldoussoren/pyobjc) | 在 Mac 上读取程序坞角标、日历、锁屏状态和桌宠动作所需的键鼠状态 |
| [cryptography（密码学工具库）](https://github.com/pyca/cryptography) · [psutil（系统信息库）](https://github.com/giampaolo/psutil) | 前者用于电脑端生成和读取服务证书，后者用于 Windows 端选择网卡、判断会话进程是否存活 |
| [Microsoft Fluent Emoji（微软开源表情集）](https://github.com/microsoft/fluentui-emoji) · [MIT](desk/panel/media/fluent-emoji-LICENSE.txt) | 赤狐、熊猫和月兔的面部矢量图形。工作屏单独绘制身体、前爪和联动动作 |
| [Oxanium（数字字体）](https://github.com/sevmeyer/oxanium) · [SIL OFL 1.1（开放字体许可证）](desk/panel/media/oxanium-OFL.txt) | 面板数字排版 |
| [PyInstaller（程序打包工具）](https://github.com/pyinstaller/pyinstaller) | 打包 Windows 数据服务。固定版本见[依赖清单](desk/windows/requirements.txt) |
| [Playwright（浏览器自动化工具）](https://github.com/microsoft/playwright-python)、[Pillow（图像处理库）](https://github.com/python-pillow/Pillow)、[esbuild（网页打包工具）](https://github.com/evanw/esbuild)、[FFmpeg（多媒体工具）](https://ffmpeg.org/) | 分别用于网页回归、对比度分析、离线预览打包和生成壁纸测试视频 |

PhoneBox 网页还包含 [Lucide（界面图标集）](https://lucide.dev/)、[backlit（歌词样式参考）](https://github.com/VedSoni-dev/backlit) 以及 [JetBrains Mono、Share Tech Mono 和 VT323 字体](https://github.com/ersinkoc/phonebox/tree/v0.13.3/android/app/src/main/assets/www/fonts)。打包时保留上游许可和[第三方声明](https://github.com/ersinkoc/phonebox/blob/v0.13.3/agent/PhoneBox.Agent/THIRD-PARTY-NOTICES.txt)。工作屏没有集成 PhoneBox 官方电脑服务。

## 素材和其他说明

旧版舱门壁纸来自 [AI Wallpapers（人工智能生成壁纸集）](https://github.com/Schneegans/ai-wallpapers)，采用 CC BY 4.0（知识共享署名 4.0 国际许可）。太空画作、角色参考图和在线壁纸各有来源及使用条件，详见[素材署名](desk/panel/media/CREDITS.md)。上述许可仅适用于各自的代码或素材。

[工作屏使用与构建](desk/README.md) · [四页布局](desk/panel/layout.json) · [早期三页原型与调研记录](research/README.md)
