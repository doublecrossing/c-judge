# C 语言在线评测（云端版）

这是 `judge/` 的可部署副本：只用 Python 标准库，编译运行交给 Judge0 公共接口。

## 一键部署

### Render（推荐，免费）
1. 把这个目录推到 GitHub 仓库；
2. 打开 https://render.com → New → Blueprint → 选择该仓库；
3. Render 会读取 `render.yaml` 自动创建 Web Service，点 Apply 即可；
4. 部署完成后得到 `https://<name>.onrender.com`，手机/任何设备直接打开。

> Render 免费实例 15 分钟无人访问会休眠，首次打开需要等 20~40 秒唤醒。

### Railway（免费额度）
1. 推到 GitHub；
2. https://railway.app → New Project → Deploy from GitHub repo；
3. 会自动识别 `Procfile`，无需其他配置。

### Docker（任何支持容器的平台）
```bash
docker build -t c-judge .
docker run -p 8760:8760 -e PORT=8760 c-judge
```

## 本地模拟云端
```bash
python judge/server.py --host 0.0.0.0 --port 8770 --no-browser
# 然后访问 http://<本机 IP>:8770
```

## 说明
- 公开地址任何人拿到都能用；服务内置全局限流（10 分钟 60 次提交）。
- 代码只会发送到 Judge0 运行，本服务不执行任何本机编译。
