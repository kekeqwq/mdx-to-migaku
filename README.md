# mdx-to-migaku

把本地英汉 MDX 词典转换为适合 Migaku 小窗的纯文本词典。

独立从 OALDPEX 或 LDOCE5++ V2.15 原始 `.mdx` 提取 **词性 + 精选用法标签 + 中文释义**，不需要 Yomitan ZIP。每条前面注明词典来源，即使 Migaku 把多本词典合并显示也能区分：

```text
牛津 · n.〔英式·非正式〕 住处附近的酒吧
朗文 · n.〔英式〕 〔尤指经常光顾的〕住处附近的小酒馆
```

每个义项是独立的 v3 term bank 行，释义数组只含一个没有换行的字符串。音标由 Migaku 提供；包内不重复音标，也不含 CSS、HTML、英文定义、例句、词源和用法面板。内嵌习语不充当主词义项。只保留常用地域和语域标签，不添加语法标签、频率或等级。缺词性时不补造；无中文则跳过。

`@@@LINK=` 在打包时展开，也支持链式重定向、多目标及循环保护。没有可用释义的重定向不输出占位行。朗文词条如果已有中文正文，优先保留正文，避免 `local` 混入 `lo-cal` 的「低热量」。

## 快速开始

需要启用了 flakes 的 Nix，以及你自己的词典源文件。不需要 pip，也不需要安装 Yomitan。

```sh
git clone https://github.com/kekeqwq/mdx-to-migaku.git
cd mdx-to-migaku
```

| 源词典 | `--profile` | 常见文件名 |
| --- | --- | --- |
| 牛津高阶英汉双解第 10 版（OALDPEX） | `oald10`（默认） | `oaldpex.mdx` |
| 朗文当代高级英语辞典（LDOCE5++ V2.15） | `ldoce5` | `LDOCE5++ V 2-15.mdx` |

将命令里的输入路径换成实际位置，保留含空格路径的引号：

```sh
nix shell --impure --expr 'import ./shell.nix' -c python3 -B convert.py \
  -i ~/Downloads/oaldpex.mdx -o build/OALD10-Migaku.zip

nix shell --impure --expr 'import ./shell.nix' -c python3 -B convert.py \
  --profile ldoce5 -i "$HOME/Downloads/LDOCE5++ V 2-15.mdx" -o build/LDOCE5-Migaku.zip
```

朗文版只读取双解词条的中文定义，不从商务英语附录或双语例句补释义；短语动词内的子义项各占一行。

也接受已导出的 UTF-8 `.mdx.txt`。可加 `--word science --word 'computer science' --word art`，仅输出指定查询词；目标词仍从原始源文件中读取。转换过程不会改动源文件或写入提取缓存。

## 导入 Migaku

1. 在 Migaku 浏览器扩展的 **Settings → Dictionaries** 中选择 **Install from file**，选中生成的 ZIP（无需解压）。
2. 如之前导入过旧版，先移除旧版再导入，避免重复显示。
3. 查 `local` 检查来源标签，或查 `computer science` 检查别名。两本一起启用时，Migaku 可能共用一个释义列表；每行开头的「牛津」或「朗文」用于区分。

大包可能在 **Preparing file** 停留一段时间。若一直没有变化，先加 `--word local --word 'computer science'` 生成小包，分辨是导入格式问题还是全量处理耗时。iCloud 等云盘上的源文件需要先下载到本地。

## 支持其他 MDX

- `sources.py` 负责读取 MDX 原始键和正文，不知道词典布局。
- `profiles.py` 的 `oald10`（默认）和 `ldoce5` 分别适配 OALDPEX 与 LDOCE5++ HTML，返回词性、用法标签和中文义项。别的词典可实现相同的 `Profile` 接口，在 `PROFILES` 注册后以 `--profile` 选择，不改 MDX 读取和 ZIP 打包逻辑。
- `convert.py` 展开重定向并输出纯文本词典。

[OALD10-Yomitan-Converter](https://github.com/shoujocyber/OALD10-Yomitan-Converter) 仅作源格式参考，不是构建或运行依赖。

## 测试

```sh
nix shell --impure --expr 'import ./shell.nix' -c python3 -B -m unittest discover -s tests -v
```

测试使用手写小样。仓库只发布转换器和测试，不包含商业词典源文件或转换产物。

转换器代码采用 [AGPL-3.0-or-later](LICENSE)。本项目与 Migaku、Oxford University Press 或 Pearson 无隶属关系。
