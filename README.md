# 辩论赛投票系统

一个基于 Flask 的实时辩论赛投票系统，支持观众投票、实时计分、管理员后台管理等功能。

## 功能展示

### 管理后台
![管理后台](screenshots/admin.png)

### 投票页面
![投票页面](screenshots/vote.png)

### 展示页面
![展示页面](screenshots/display.png)

## 功能特性

### 前台功能
- **实时投票**：观众可以选择支持正方或反方
- **实时计分**：票数每3秒自动刷新，带动画效果
- **对抗条**：直观显示双方票数比例
- **多辩论赛支持**：可同时管理多场辩论赛
- **投票状态**：支持未开始、进行中、已结束三种状态

### 后台管理
- **密码保护**：管理员需输入密码+验证码登录
- **会话管理**：登录状态30分钟自动过期
- **辩论赛管理**：创建、编辑、删除辩论赛
- **投票控制**：开始/结束投票、重置票数
- **权限验证**：所有敏感操作需管理员权限

### 安全特性
- **验证码**：防止暴力破解
- **速率限制**：防止刷票和DDoS攻击
- **投票去重**：基于IP+浏览器指纹的唯一标识
- **SQL注入防护**：参数化查询
- **XSS防护**：输出转义
- **错误信息保护**：不泄露内部细节

## 系统要求

- Python 3.8+
- Flask 2.0+
- Pillow 9.0+

## 快速开始

### 1. 克隆项目

```bash
git clone https://github.com/ZYFUP/debate-voting-system.git
cd debate-voting-system
```

### 2. 创建虚拟环境（推荐）

```bash
python3 -m venv venv
source venv/bin/activate  # Linux/Mac
# 或
venv\Scripts\activate  # Windows
```

### 3. 安装依赖

```bash
pip install -r requirements.txt
```

### 4. 配置环境变量（可选）

```bash
# 管理员密码（默认：jingjibls）
export ADMIN_PASSWORD="your-secure-password"

# Flask密钥（生产环境必须修改）
export FLASK_SECRET_KEY="your-random-secret-key"

# 数据库路径（默认：jingjibls.db）
export DB_PATH="path/to/your/database.db"
```

### 5. 运行应用

```bash
python app.py
```

应用将在 `http://localhost:50004` 启动。

## 项目结构

```
debate-voting-system/
├── app.py                 # 主应用文件
├── requirements.txt       # Python依赖
├── .env.example          # 环境变量示例
├── .gitignore            # Git忽略文件
├── README.md             # 项目说明
├── screenshots/          # 项目截图
│   ├── admin.png
│   ├── vote.png
│   └── display.png
├── static/
│   └── style.css         # 样式文件
└── templates/
    ├── admin.html        # 管理后台页面
    ├── display.html      # 展示页面
    └── vote.html         # 投票页面
```

## 页面说明

| 页面 | 路径 | 说明 |
|------|------|------|
| 展示页 | `/` | 大屏展示投票结果，带对抗条动画 |
| 投票页 | `/vote` | 观众投票界面 |
| 管理页 | `/admin` | 管理员后台（需登录） |

## API 接口

### 公开接口

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/captcha` | GET | 获取验证码图片 |
| `/api/get_debates` | GET | 获取所有辩论赛 |
| `/api/get_debate/<id>` | GET | 获取单个辩论赛 |
| `/api/vote` | POST | 提交投票 |

### 管理接口（需登录）

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/verify_password` | POST | 管理员登录 |
| `/api/check_admin` | GET | 检查登录状态 |
| `/api/create_debate` | POST | 创建辩论赛 |
| `/api/update_debate` | POST | 更新辩论赛 |
| `/api/delete_debate` | POST | 删除辩论赛 |
| `/api/reset_votes` | POST | 重置票数 |
| `/api/set_voting_status` | POST | 设置投票状态 |

## 配置说明

### 环境变量

| 变量名 | 默认值 | 说明 |
|--------|--------|------|
| `ADMIN_PASSWORD` | `jingjibls` | 管理员密码 |
| `FLASK_SECRET_KEY` | `change-me-in-production` | Flask会话密钥 |
| `DB_PATH` | `jingjibls.db` | SQLite数据库路径 |

### 速率限制

| 类型 | 限制 |
|------|------|
| 登录尝试 | 5次/分钟 |
| 投票 | 5次/分钟 |
| API请求 | 30次/10秒 |

### 会话管理

- 管理员会话有效期：30分钟
- 验证码有效期：2分钟
- 验证码使用后立即失效

## 部署建议

### 生产环境部署

1. **关闭调试模式**
   ```python
   # app.py
   app.run(debug=False, host='0.0.0.0', port=50004)
   ```

2. **使用 Gunicorn**
   ```bash
   pip install gunicorn
   gunicorn -w 4 -b 0.0.0.0:50004 app:app
   ```

3. **配置 Nginx 反向代理**
   ```nginx
   server {
       listen 80;
       server_name your-domain.com;

       location / {
           proxy_pass http://127.0.0.1:50004;
           proxy_set_header Host $host;
           proxy_set_header X-Real-IP $remote_addr;
           proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
       }
   }
   ```

4. **设置环境变量**
   ```bash
   export ADMIN_PASSWORD="strong-password-here"
   export FLASK_SECRET_KEY="random-secret-key-here"
   ```

### Docker 部署

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 50004
CMD ["gunicorn", "-w", "4", "-b", "0.0.0.0:50004", "app:app"]
```

```bash
docker build -t debate-voting .
docker run -p 50004:50004 -e ADMIN_PASSWORD="your-password" debate-voting
```

## 使用说明

### 管理员操作

1. 访问 `/admin` 页面
2. 输入管理密码和验证码
3. 创建辩论赛，设置辩题
4. 点击"开始投票"启动投票
5. 投票结束后点击"结束投票"

### 观众投票

1. 访问 `/vote` 页面
2. 选择要投票的辩论赛
3. 点击"支持正方"或"支持反方"
4. 投票成功后可实时查看票数变化

### 大屏展示

1. 访问 `/` 页面
2. 选择要展示的辩论赛
3. 全屏显示，适合投影仪展示

## 常见问题

### Q: 忘记管理员密码怎么办？

A: 设置环境变量 `ADMIN_PASSWORD` 重启应用，或直接修改 `app.py` 中的默认值。

### Q: 如何清除所有投票数据？

A: 删除 `jingjibls.db` 文件，重启应用会自动重建。

### Q: 如何修改端口？

A: 修改 `app.py` 最后一行的 `port` 参数。

### Q: 投票记录存在哪里？

A: 存储在 SQLite 数据库的 `vote_records` 表中。

## 开发说明

### 数据库表结构

**辩论赛表 (jingjibls)**
- `marks`: 主键，辩论赛标识
- `zhengscore`: 正方票数
- `fanscore`: 反方票数
- `totalques`: 辩论题目
- `status`: 状态（pending/voting/closed）

**投票记录表 (vote_records)**
- `id`: 自增主键
- `marks`: 辩论赛标识
- `voter_hash`: 投票者哈希（IP+指纹）
- `voted_at`: 投票时间

## 许可证

MIT License

## 作者

ZYFUP

## 致谢

- Flask 框架
- Pillow 图像处理库
