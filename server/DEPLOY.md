# Self-Hosted Dynamic Observatory Server (`server/`)

零第三方依赖的轻量动态主页服务（仅 Python 3.12 标准库，常驻内存 ~25 MB），提供：

- **南京天文日出日落四时段精准切换**：通过 Open-Meteo 获取南京每日真实日出/日落时间（15 分钟本地缓存，断网自动回退至 `05:00 / 09:00 / 17:00 / 20:00 CST`），0 延迟切换 `Dawn / Day / Dusk / Night` 四套 48 帧动效水彩头图。
- **实时南京时钟 + 实时天气联动标语**：`GET /tagline.svg?theme=dark|light` 实时渲染精确到分钟的南京时间与真实温度/天象（例如 `NANJING · 10:30 CST · 14°C CLEAR`），并附带 GitHub Camo `no-cache` 刷新头。
- **零 4 次/日 bot commit**：切到服务模式后，GitHub Actions 仅每天凌晨刷新一次年度统计与贪吃蛇。

---

## 3 步快速部署（推荐 Docker + Caddy/Nginx）

### 第 1 步：拉取仓库并启动服务

```bash
git clone https://github.com/r-y-ren/r-y-ren.git
cd r-y-ren/server
docker compose up -d --build
```

> 若服务器不想用 Docker，也可以直接裸跑 Python 3.11+：
> ```bash
> PORT=8080 python3 server/app.py
> ```

本地自检：

```bash
curl -s http://127.0.0.1:8080/status.json
```

### 第 2 步：绑定 HTTPS 二级域名（如 `gh.renyxin.cc`）

1. 在你的域名 DNS 解析中为 `gh.renyxin.cc` 添加一条 `A` 记录指向你的公网服务器 IP。
2. 用 **Caddy**（自动申请 HTTPS 证书，参考 `Caddyfile.example`）或 **Nginx**（参考 `nginx.conf.example`）反代到 `127.0.0.1:8080`。
3. 浏览器打开 `https://gh.renyxin.cc/preview`，确认四时段头图、Dark/Light 标语和实时南京天气都正常显示。

### 第 3 步：一键切换 GitHub 主页接入实时服务

确认 `https://gh.renyxin.cc/healthz` 返回 `{"ok": true, ...}` 后，在仓库根目录执行：

```bash
python3 scripts/switch_endpoint.py --base-url https://gh.renyxin.cc
git commit -am "feat: switch profile banner & tagline to live observatory server"
git push
```

> 随时想退回纯 GitHub Actions 无服务器模式？只需执行：
> ```bash
> python3 scripts/switch_endpoint.py --static
> git commit -am "chore: switch back to static Actions mode" && git push
> ```

---

## 接口一览

| 路径 | 说明 |
| :--- | :--- |
| `GET /banner.webp` | 按南京真实天文时段返回动效水彩全景图（支持 `?phase=dawn\|day\|dusk\|night` 预览） |
| `GET /tagline.svg?theme=dark\|light` | 返回含实时南京时钟、温度天气与轮播角色的动态 SVG |
| `GET /status.json` | 查看当前判定时段、南京时间、日出日落与缓存天气 |
| `GET /preview` | 内置可视化调试页（一键切换 4 时段与 Dark/Light） |
| `GET /healthz` | 健康检查端点 |
