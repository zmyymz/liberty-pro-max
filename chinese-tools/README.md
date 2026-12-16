# Liberty Pro Max：GTA IV 简体中文与 macOS 15 适配笔记

本文记录基于 [Liberty Pro Max](https://github.com/Awis13/liberty-pro-max) 的个人定制，供有同样需求的玩家和开发者参考。不是上游官方发行版。本说明不提供 GTA IV 游戏本体、第三方汉化资源或 Apple 字体文件。请使用自己合法取得的游戏数据，并以所选上游版本的要求为准。

## 改动概览

| 改动 | 实现方式 |
| --- | --- |
| 简体中文 | 在启动器增加「简体中文」选项（`0x0804`），由游戏数据目录提供中文文本和字库。未安装 Windows 汉化补丁里的 `.asi` 或 DLL。 |
| 中文字体 | 本机实验将苹方简体常规转换为游戏使用的字库纹理（4096 × 4096、DXT5），保留旧字库以便回退。此处仅记录做法，不分发字体图集。 |
| 启动声明乱码 | 仅将主游戏简体中文文本中的 `LEGAL_PC` 和 `LEGAL_PC_2` 换为英文 ASCII，避免启动声明阶段的乱码；其它中文文本保持不变。这是局部规避，并非修复了该画面的中文字形渲染。 |
| macOS 15 | 以 `15.0` 为部署目标重新构建 ARM64 启动器及其原生依赖。只改 `Info.plist` 的最低系统版本不足以让原本面向 macOS 26 的二进制兼容 macOS 15。 |
| 窗口与图标 | 自定义图标是可选外观修改；窗口模式下可用 `commandline.txt` 设置启动分辨率，例如 `-width 1280` 和 `-height 720`。 |

## 使用与资源布局

如果你已经有包含上述中文改动的 Liberty 构建：打开启动器，点 **Choose…** 选择自己的 GTA IV 数据目录，再选 **Language → 简体中文 → Play**。如果跳过了启动器，可以在启动时按住 **Option**。本 README 本身不会为上游发行版添加中文支持。

相关文件均相对于游戏数据目录：

```text
GTA IV/
├── GTAIV.exe
├── commandline.txt                 # 可选：启动分辨率等参数
├── common/text/schinese.gxt        # 主游戏中文文本
├── pc/textures/fonts_sc.wtd        # 简体中文字库
├── TLAD/common/text/schinese.gxt   # The Lost and Damned
└── TBoGT/common/text/schinese.gxt  # The Ballad of Gay Tony
```

不要把这个示意树当成完整游戏目录。使用 Liberty 仍需要兼容的原版游戏数据，且不要删掉 `GTAIV.exe`：即使实际运行的是预重编译的 ARM64 代码，运行时仍会读取原 EXE 的布局。

## 构建与验证范围

- 本次实验基于 Liberty 提交 `ea436ae404d9a4ea5cee10af29c562ba33b5a751`，x86recomp 固定在 `94d677cb5347886ca95f2a0b63f505468d90b2ab`。
- macOS 15 构建使用面向低版本系统的依赖，不带入面向 macOS 26 的 Homebrew 二进制。检查构建结果时，应逐个查看 App 内 Mach-O 的最低系统版本（例如 `vtool -show-build <binary>`），不仅检查应用包的 `Info.plist`。
- 本机已验证中文版本能进入游戏；单独的 macOS 15 构建通过 ZIP 完整性、签名和本机加载器冒烟检查。**尚未在 macOS 15.6.1 实机确认可以进入游戏**，也不支持 Intel Mac。这是实现笔记，不是完整构建教程。

## 排障与分享

- 进游戏仍是英文：先核对启动器指向的数据目录，再核对语言选项和对应的 `schinese.gxt` 是否存在。可检查 `~/Library/Logs/gtaiv.log`。
- 开场声明英文但游戏内中文：是上述乱码规避的预期结果。如果重新生成或覆盖主游戏中文 GXT，可能需要重做这项修改。
- 如果把实现代码一并公开，建议提交自己编写的源码、补丁和转换工具，保留上游许可证及署名；不要提交游戏 EXE、游戏数据、第三方汉化包、字体图集或授权不明的图标。是否能公开分发构建产物，应另行核对其中每项内容的授权。

## 自行准备输入并复现

**游戏源文件和中文补丁均由使用者自行准备，本仓库不提供下载或镜像。** 准备与上游构建匹配的 GTA IV 数据（包含 `pc/textures/fonts_j.wtd`；若要修复启动声明，还需本篇原版英文 `common/text/american.gxt`）。另准备含本篇、TLAD 和 TBoGT 文本的兼容简体中文补丁。脚本假定补丁解包后能找到 `common/text/american.gxt`、`TLAD/common/text/american.gxt`、`TBoGT/common/text/american.gxt`，且文本为该转换器支持的 UTF-16LE GXT 格式。路径以补丁实际内容为准，不能用原版英文文件替代补丁输入。不需要执行补丁 EXE 或装入其 DLL / ASI。

1. 在独立的 Liberty 源码检出目录切到上文指定的基线，运行 `git apply /path/to/this-repo/patches/0001-launcher-simplified-chinese.patch`，再按上游流程构建。此仓库不含上游完整源码，也不含 macOS 15 构建脚本；上文的 macOS 15 部分只记录方案和验证范围。
2. 从本仓库根目录执行（替换示例路径，先生成到暂存目录，不覆盖游戏）：

   ```sh
   python3 -m venv .venv
   . .venv/bin/activate
   python -m pip install -r requirements.txt
   python scripts/convert-liberty-chinese.py \
     '/path/to/extracted/chinese-patch/update' '/path/to/GTA IV' staging
   ```

   若要使用本机苹方，转换命令的最后可追加你自己准备的 `PingFang.ttc` 路径。该脚本的字体变体选择假定 TTC 索引 3；不同字体包未必适用。
3. 确认暂存文件符合上面的目录树，先备份，再按相对路径复制到游戏目录。如果需要修复启动声明，在游戏目录已有原版英文和新生成的中文文本后，执行：

   ```sh
   python scripts/fix-liberty-legal-gxt.py '/path/to/GTA IV/common/text' staging/schinese-legal-fixed.gxt
   ```

   输出文件必须尚不存在。脚本检查只改动目标两条文本；确认后再备份并用输出替换游戏里的本篇 `common/text/schinese.gxt`。

`preview-liberty-fonts.py` 是可选的历史对比工具，参数依次是 `PATCH_ROOT ATLAS_PNG PINGFANG_TTC OUTPUT_PNG`。它依赖从旧字库提取的预览 PNG，并采用当时的字形布局；不用于安装汉化，也不作为最终字库验证工具。
