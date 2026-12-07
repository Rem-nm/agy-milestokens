<div align="center">

# 🐾 agy-milestokens

**把你在 Antigravity (`agy`) CLI 中消耗的 Token，变成 GitHub 主页上的像素风动画卡片。**

支持**自定义任意图片一键转为 64×64 复古像素风动画精灵**，自动跟随 GitHub 浅色 / 深色模式切换。

<p>
  <img src="examples/stats.svg" alt="AGY Pixel-Art Stats Card" width="820" />
</p>

<p>
  <img src="examples/daily.svg" alt="AGY Daily Tokens Card" width="820" />
</p>

</div>

---

## ✨ 特性

- **原生解析 Antigravity (`agy`) 日志**：自动扫描 `~/.gemini/antigravity-cli/brain/*/.system_generated/logs/transcript.jsonl` 中的 `PLANNER_RESPONSE` 记录，精确统计 `input`、`cache_read`、`output` 与调用次数。
- **任意图片一键转像素精灵**：内置 `make_sprite.py`，自动抠除白底并使用 `libimagequant` 量化为 crisp-edges 像素矢量图，叠加反重力上下悬浮与四芒星粒子动画。
- **只增不减的历史账本**：沿用 [Milestokens](https://github.com/0xcathiefish/Milestokens) 的 `<device>.jsonl` 按 UTC 日合并规则，本机历史日志清理后已上报数据不会回退，支持多设备合并。
- **零外部依赖渲染**：`sync_agy_tokens.py` 仅使用 Python 3 标准库 + 本机 `git` 即可完成统计、SVG 渲染与 SSH 自动推送（不接触明文 GitHub Token）。
- **深浅色主题自适应**：采用 Ivory（象牙纸）/ Espresso（复古深棕）双色板，随系统 `prefers-color-scheme` 自动切换。

---

## 🚀 快速开始

### 1. 准备你的 GitHub 主页仓库

在 GitHub 上创建一个与用户名同名的公开仓库（例如 `yourname/yourname`），克隆到本地：

```bash
git clone https://github.com/Rem-nm/agy-milestokens.git
cd agy-milestokens
git clone git@github.com:yourname/yourname.git repo
```

在你的主页仓库 `repo/README.md` 中添加卡片引用：

```markdown
![AGY Token Stats](milestokens/stats.svg)
![AGY Daily Tokens](milestokens/daily.svg)
```

### 2. （可选）替换成你自己的像素风角色 / 猫咪

安装 Pillow 后，传入任意 `.jpg` / `.png` 即可生成专属像素精灵：

```bash
# Debian / Ubuntu
sudo apt install -y python3-pil
# 或 pip install pillow

python3 make_sprite.py your_avatar.jpg --out-dir sprite --preview preview.png
```

常用参数：
- `--grid 64`：像素网格尺寸（默认 `64`）
- `--colors 40`：调色板颜色数（默认 `40`）
- `--crop-bottom 0.62`：从顶部截取高度比例（全身图取上半身头像时很有用，完整原图可设为 `1.0`）
- `--no-remove-bg`：保留原图背景不抠白底

### 3. 运行同步并推送

```bash
export MILESTOKENS_REPO_DIR="$PWD/repo"
export MILESTOKENS_CURR_DEVICE="my-server"
python3 sync_agy_tokens.py
```

脚本会自动汇总本机 `agy` 日志 → 合并账本 `milestokens/data/<device>.jsonl` → 渲染 `stats.svg` & `daily.svg` → 有更新时自动提交并 `git push`。

---

## ⏰ 配置每日自动推送（systemd）

仓库 `systemd/` 目录提供了开箱即用的每日定时任务模板（每天 `UTC 00:15` / 北京时间 `08:15` 执行一次）：

```bash
# 按需修改 systemd/agy-milestokens.service 中的路径与设备名后安装
sudo cp systemd/agy-milestokens.service systemd/agy-milestokens.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now agy-milestokens.timer
```

---

## ⚙️ 环境变量

| 变量名 | 说明 | 默认值 |
| --- | --- | --- |
| `AGY_TRANSCRIPT_GLOB` | `agy` 日志匹配路径 | `~/.gemini/antigravity-cli/brain/*/.system_generated/logs/transcript.jsonl` |
| `MILESTOKENS_REPO_DIR` | 目标 GitHub 主页仓库本地目录 | `./repo` |
| `MILESTOKENS_CURR_DEVICE` | 当前设备名（账本文件名，不含隐私信息） | `my-device` |
| `SPRITE_DIR` | 像素精灵碎片目录 | `./sprite` |

---

## 🙏 致谢

- 灵感、卡片尺寸与 Ivory / Espresso 复古像素色板体系致敬 [0xcathiefish/Milestokens](https://github.com/0xcathiefish/Milestokens)（Apache-2.0）。

## 📄 许可证

[Apache License 2.0](LICENSE)
