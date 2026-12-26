**Peanuts Native 中文版**（本仓库 `pisce188/peanuts-native-CN`）

[Peanuts Native](https://github.com/igawa6/peanuts-native) 的简体中文分支：在 Android 双屏掌机与手机上原生运行你自己转储的 Switch 游戏，副屏显示伴侣（地图、队伍、道具、任务等）。本版本基于上游 **Peanuts Native 0.2.3**，第四段版本号是本分支的构建号（`0.2.3.1`），其余与上游 0.2.3 相同。

> 这是社区简体中文分支的发布，不是上游官方发布。中文版用本分支自己的密钥签名，与官方包**签名不同**：装了官方版的手机会提示「签名不同、无法更新」，需要先卸载官方版再装中文版（卸载会清掉应用内的 `prod.keys`、固件字体与应用设置，装好后请在应用里重新选一次）。使用 Windows 构建器时可让它自动完成切换：它会把设备上该应用的 `Android/data` 备份到电脑 → 卸载官方版 → 安装中文版 → 把存档和包放回设备。

## 本版更新（相对上游 0.2.3）

- **界面简体中文**：不改上游英文原文，英文始终是查找键；运行时由 `dev.peanuts.app.Tr` 从 APK 里的 `assets/l10n/zh_CN.tsv`（精确词条）与 `zh_CN.patterns.tsv`（整串正则规则）查表替换，跟随手机语言（中文显示中文、其他语言仍是英文），未命中时回退英文。全部 `TextView` / `Button` / `EditText` / `CheckBox` / `Switch` / `RadioButton` 换成 `Tr*` 子类，`Sheet` 弹窗与各页面一并覆盖：主页与库、游戏页、构建日志与步骤、套件、存档、联机、作弊与模组、GPU 驱动页、开发者与高级页（含 `DM_*` 环境变量说明）等。
- **游戏中文名按 Title ID**：`release/zh-names.tsv`（281 条 Title ID → 中文名）合并进 `release/games.json` 与 `app/src/main/res/raw/peanuts_games.json`，游戏在哪一处显示都按 Title ID 取名，因此韩版、日版转储也显示同一个中文名（例如 `01008D7016438000` → 十三机兵防卫圈）。
- **构建与发布**：新增工作流 [`.github/workflows/android-cn.yml`](https://github.com/pisce188/peanuts-native-CN/blob/main/.github/workflows/android-cn.yml)。
- **本地化工具与测试**：`l10n/`、`tools/l10n/`、`tests/test_l10n.py`，用法见 [l10n/README.md](https://github.com/pisce188/peanuts-native-CN/blob/main/l10n/README.md)。

## 下载与安装

| 文件 | 说明 |
|---|---|
| **PeanutsNative-0.2.3.1.apk** | 简体中文版 APK（Android 13 及以上，arm64）。 |

配套的电脑端构建器是 [Peanuts Native Builder 中文版](https://github.com/pisce188/peanuts-native-builder-CN/releases/latest)：它负责把游戏打包、复制到设备、备份与还原存档，并可在安装中文版时自动处理与官方版的签名冲突。

应用内自带更新检查会读取本仓库的 Releases，所以之后的更新直接在本页下载即可。
