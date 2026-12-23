# 云服务器 Web 界面访问指南

默认只在服务器本机提供 Web 管理界面。远程管理可以使用 SSH 隧道，或在完成设密后配置 HTTPS 反向代理。请勿直接开放后端或 Vite 开发端口。

---

## 目录

- [方式一：直接部署（pip + python）](#方式一直接部署pip--python)
- [方式二：Docker Compose](#方式二docker-compose)
- [如何在浏览器里打开界面](#如何在浏览器里打开界面)
- [如何确认 Docker 重建已生效](#如何确认-docker-重建已生效)
- [访问不了？先检查这几项](#访问不了先检查这几项)
- [可选：Nginx HTTPS 反向代理](#可选nginx-https-反向代理)
- [安全建议](#安全建议)

---

## 方式一：直接部署（pip + python）

### 第一步：检查 .env 并设置密码

在项目根目录确认以下设置。已有 `.env` 不会自动更新，尤其要检查旧的 `ADMIN_AUTH_ENABLED=false`。

```env
WEBUI_HOST=127.0.0.1
ADMIN_AUTH_ENABLED=true
```

首次部署时，在服务器执行 `python -m src.auth reset_password`，按提示设置管理密码。也可在本机直接访问后端设置初始密码。来自远程或携带代理转发头的首次设密请求会被拒绝。已有密码无需重新设置。

### 第二步：启动服务

在项目根目录执行：

```bash
# 只启动 Web 界面（不自动执行分析）
python main.py --webui-only

# 或者：启动 Web 界面（启动时执行一次分析；需每日定时分析请加 --schedule 或设 SCHEDULE_ENABLED=true）
python main.py --webui
```

启动成功后，终端会输出类似：

```
FastAPI 服务已启动: http://127.0.0.1:8000
```

如果你想让服务在退出终端后继续运行，可以用 `nohup`：

```bash
nohup python main.py --webui-only > /dev/null 2>&1 &
```

> 日志文件会由程序自动写入 `logs/` 目录，用 `tail -f logs/stock_analysis_*.log` 查看。

### 修改端口（可选）

默认端口是 8000。如果想改用其他端口，在 `.env` 里设置：

```env
WEBUI_PORT=8888
```

然后重启服务。

---

## 方式二：Docker Compose

### 第一步：确认已有 .env 配置

确认宿主机 `.env` 设置了 `ADMIN_AUTH_ENABLED=true`。Compose 在容器内监听 `0.0.0.0`，宿主机只发布到 `127.0.0.1`。请确保容器用户可以写入挂载的 `data` 目录。

### 第二步：启动服务

在项目根目录执行：

```bash
# 同时启动定时分析 + Web 界面（推荐）
docker compose -f ./docker/docker-compose.yml up -d

# 或者只启动 Web 界面服务
docker compose -f ./docker/docker-compose.yml up -d server
```

启动后查看状态：

```bash
docker compose -f ./docker/docker-compose.yml ps
```

首次部署时，在服务运行后通过容器命令设置密码。已有密码无需再次执行。

```bash
docker compose -f ./docker/docker-compose.yml exec server python -m src.auth reset_password
```

### 修改端口（可选）

默认端口是 8000。如果想改用其他端口，在 `.env` 里设置：

```env
API_PORT=8888
```

然后重新启动容器：

```bash
docker compose -f ./docker/docker-compose.yml down
docker compose -f ./docker/docker-compose.yml up -d
```

---

## 如何在浏览器里打开界面

在个人电脑上建立隧道，将 `user@server` 换成自己的 SSH 用户和主机。

```bash
ssh -N -L 127.0.0.1:18000:127.0.0.1:8000 user@server
```

保持连接，在浏览器访问 `http://127.0.0.1:18000` 并登录。服务器防火墙无需开放 8000 端口。

## 如何确认 Docker 重建已生效

先区分两件事：

1. **Docker 镜像发布版本**：看你部署时使用的镜像 tag，例如 `ghcr.io/zhulinsen/daily_stock_analysis:v3.12.0`。仓库的 Docker 发布由 `.github/workflows/docker-publish.yml` 按 `v*.*.*` Git tag 触发，所以 Docker 版本应以镜像 tag / GitHub Releases 为准。
2. **当前页面加载的前端构建**：看 WebUI “系统设置”页里的版本信息卡片，用来确认浏览器拿到的静态资源是否已经更新。

也就是说，**“系统设置”里的版本信息更适合判断前端是否重建成功，不等同于 Docker 镜像发布版本**。

WebUI 现在会在“系统设置”页展示只读的“版本信息”卡片，包含：

- `WebUI 版本`
- `构建标识`
- `构建时间`

如果 `apps/dsa-web/package.json` 里的版本号仍是占位值 `0.0.0`，页面会自动回退展示本次前端构建生成的 `构建标识`，避免你误把占位版本当成真实发布版本。

当你重新执行 `docker compose -f ./docker/docker-compose.yml up -d --build`，或者单独重新执行前端 `npm run build` 后，可以刷新浏览器并进入“系统设置”，优先确认“构建时间”是否已经变化；若变化，通常就说明当前加载的静态资源已经切换到最新构建。

如果你想确认“我现在到底部署的是哪个正式版本”，优先用下面这些方式：

```yaml
# 方式 1：看 docker-compose / 部署脚本里的 image tag
image: ghcr.io/zhulinsen/daily_stock_analysis:v3.12.0
```

```bash
# 方式 2：回看你的拉取命令
docker pull ghcr.io/zhulinsen/daily_stock_analysis:v3.12.0
```

如果你一直使用 `latest`，建议改成显式版本 tag；否则很难仅凭容器内页面信息判断自己是否已经重复更新到同一版本。

在确认本地前端打包链路时，建议执行以下命令用于本次改动的最小验证闭环：

```bash
cd apps/dsa-web
npm ci
npm run lint
npm run build
```

其中 `build` 成功后，`static` 下生成的 `index.html`/JS/CSS 资源会包含本次构建时间与构建版本信息；刷新后在“版本信息”卡片中应能见到变化。

---

## 访问不了？先检查这几项

### 1. 检查服务与隧道

先在服务器上检查 `curl -f http://127.0.0.1:8000/api/health`。若服务正常，检查 SSH 会话是否仍然连接、本地转发端口是否被占用。若登录页提示需要本机设密，请按上面的命令在服务器或容器内完成。

### 2. 端口号对不上

检查访问地址里的端口是否和 `.env` / 启动命令里设置的端口一致。

- 直接部署：默认 8000，可通过 `WEBUI_PORT=xxxx` 修改
- Docker：默认 8000，可通过 `API_PORT=xxxx` 修改

### 3. 页面能打开，但 UI 元素异常变大 / 布局错乱

**症状**：浏览器能访问到 8000 端口，页面有内容，但文字、按钮、卡片尺寸异常大，没有正常布局与配色。

**根因**：`static/index.html` 存在但 CSS/JS 资源缺失（`static/assets/` 为空或不存在），浏览器加载了 HTML 框架但无法拿到样式与脚本，退化为裸 HTML 渲染。

可先用浏览器开发者工具（F12 → Network 标签页）检查是否有 `/assets/index-*.js`、`/assets/index-*.css` 的 **404** 错误。若有，按以下方式修复：

**Docker 用户**：

```bash
docker compose -f ./docker/docker-compose.yml down
docker compose -f ./docker/docker-compose.yml build --no-cache
docker compose -f ./docker/docker-compose.yml up -d
```

重建完成后，用 `Ctrl+Shift+R` 强制刷新浏览器缓存，再访问页面。

**直接部署用户**：先确保已安装 Node.js 18+（推荐 20+），然后手动构建前端：

```bash
cd apps/dsa-web
npm ci
npm run build
cd ../..
python main.py --webui-only
```

---

## 可选：Nginx HTTPS 反向代理

仅在完成管理员设密并取得有效证书后开放 HTTPS 入口。在服务器上只允许受信任的客户端访问 443 端口。

### 安装 Nginx

```bash
# Ubuntu / Debian
sudo apt update && sudo apt install -y nginx

# CentOS
sudo yum install -y nginx
```

### 配置文件示例

新建文件 `/etc/nginx/conf.d/stock-analyzer.conf`，内容如下（替换域名和证书路径）：

```nginx
server {
    listen 443 ssl;
    ssl_certificate /etc/letsencrypt/live/your-domain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/your-domain.com/privkey.pem;
    server_name your-domain.com;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;

        # 支持 WebSocket（Agent 对话页面需要）
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }
}
```

### 启用配置并重启 Nginx

```bash
sudo nginx -t            # 检查配置有没有语法错误
sudo systemctl reload nginx
```

使用 `https://your-domain.com` 访问，确认浏览器证书有效。仅当后端只允许这层可信代理访问时，才设置 `TRUST_X_FORWARDED_FOR=true`。

## 安全建议

保持登录认证开启。请先初始化密码再启动反向代理，确保代理覆盖客户端提供的转发头。只对外提供构建后的 Web 页面。Vite 仅用于本机开发。
