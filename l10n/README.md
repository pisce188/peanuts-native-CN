# Peanuts Native 简体中文层

本目录是这个 fork 的简体中文覆盖层与维护工具。目标是：

- 不改上游 `app/src/main/java` 里的英文原文：英文始终是查找键，界面文案本来就是英文；
- 运行时跟随系统语言：手机语言是中文（`zh` 任意地区）时显示中文，其他语言显示英文；
- 词典之外（或规则没匹配到）的文本原样显示英文，不会出现空白或报错；
- 上游更新后，用工具重新扫描新增文案，补进 TSV，再同步到 APK 资源。

## 运行时结构

```
app/src/main/java/dev/peanuts/app/
  Tr.java                 运行时翻译：精确词条 + 全匹配正则规则，从 assets 读词典
  TrTextView.java         显示中文、getText() 仍返回英文的 TextView（Button / EditText / CheckBox / Switch / RadioButton 各有一份同款子类）
  TrButton.java ……        同上，供直接 new 这些控件的界面使用
app/src/main/assets/l10n/ 由 tools/l10n/sync.py 从 l10n/ 复制的词典（不要手改）
l10n/
  zh_CN.tsv               精确词条：英文原文 <TAB> 中文
  zh_CN.patterns.tsv      动态句子规则：全匹配正则 <TAB> 替换文本
  patterns_test.tsv       动态规则的回归用例：英文 <TAB> 应显示的中文
tools/l10n/
  dict.py                 TSV 解析/校验与 Python 侧翻译（与 Tr 同一套语义）
  scan.py                 从 Java 源码里挑出像界面文案的字符串（审阅清单）
  sync.py                 校验规则、复制词典进 app 的 assets（--check 供 CI）
tests/test_l10n.py        词典格式、规则回归、assets 同步与接入点的测试
```

### 翻译是怎么接进去的

- **控件**：`app/src/main` 里所有 `new TextView(` / `new Button(` / `new EditText(` / `new CheckBox(` /
  `new Switch(` / `new RadioButton(` 都换成了上面的 `Tr*` 子类。`setText`、`setHint`、
  `setContentDescription` 把文本交给 `Tr.t`，所以 `PUi`、`Ui` 这些辅助方法以及任何直接 `setText("…")`
  的地方都会自动翻译。
- **`getText()` 仍是英文**：设置页、游戏页是按「读回来的标签文本」把一行归到分区、找图标、找控件的
  （`SettingsPage.title`、`SettingsSections.place`、`GamePage.title`、`GameAreas.icon` 等）。`TrTextView`
  把收到的英文留在 `given`，`super.getText()` 仍是刚才显示的中文时 `getText()` 返回英文；一旦内容被改过
  （例如输入框里用户打的字）就返回当前内容，所以这些按文本查找的逻辑不受影响。
- **弹窗**：`dev.peanuts.ui.Sheet`（全应用的对话框都是它）在 `setTitle` / `setMessage` /
  `setPositiveButton` / `setNegativeButton` / `setNeutralButton` / `setItems` / `setSingleChoiceItems` /
  `setMultiChoiceItems` 以及静态的 `title()` / `message()` 里翻译。
- **提示条**：`dev.peanuts.ui.Toasts.makeText` 翻译。
- **不会二次翻译**：`Tr.t` 见到已经含汉字（U+4E00–U+9FFF）的文本直接原样返回，
  所以同一个标签经过 `Sheet` 再进 `TrTextView` 也不会被再改一次。
- **动态句子**：字符串是按最终显示的样子匹配的，带可变部分的句子写在 `zh_CN.patterns.tsv`。
  规则是全匹配（对应 Java 的 `Matcher.matches()`），`$1`..`$9` 是捕获组，捕获组里的英文还会递归
  查一遍词典/规则（最多两层），`$$` 表示字面 `$`。

### 未覆盖的部分（仍是英文）

- 用 Canvas 直接画的文字（统计图、屏幕控制器标签等）；
- 已经带 Span 样式的 `Spannable` 文本（`Tr.t` 直接返回，避免丢样式）；
- 拼接出来的半截句子（例如 `" has no " + name + …`）里那半截英文；
- 还没翻译的词条（游戏内面板、模组、在线功能等），见下面「补齐」。

## 工具用法

需要 Python 3.9+，只用标准库，在仓库根目录运行：

```sh
python3 -m tools.l10n.scan app/src/main/java/dev/peanuts/ui/GamePage.java   # 列出某文件的候选文案
python3 -m tools.l10n.scan --missing app/src/main/java/dev/peanuts/ui        # 只看还没翻译的
python3 -m tools.l10n.sync           # 校验规则并复制词典到 app/src/main/assets/l10n/
python3 -m tools.l10n.sync --check   # 只检查（CI 用）
python3 tests/test_l10n.py           # 词典与接入点测试
```

新增文案的流程：`scan --missing` 列出候选 → 挑出真正的界面文案，把 `英文 <TAB> 中文` 追加进
`l10n/zh_CN.tsv`（带可变部分的写进 `zh_CN.patterns.tsv` 并在 `patterns_test.tsv` 加一行用例）→
`python3 -m tools.l10n.sync` → `python3 tests/test_l10n.py`。
