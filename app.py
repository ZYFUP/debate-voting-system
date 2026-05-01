# -*- coding: utf-8 -*-
"""
辩论赛投票系统 - 经济学院
"""

from flask import Flask, render_template, request, jsonify, session
import sqlite3
from datetime import datetime
import os
import random
import io
import hashlib
import time
from collections import defaultdict
from PIL import Image, ImageDraw, ImageFont

# ============================================================
# 应用初始化
# ============================================================

app = Flask(__name__)
# 密钥从环境变量读取，未设置则使用默认值
app.secret_key = os.environ.get('FLASK_SECRET_KEY', 'change-me-in-production')

# ============================================================
# 管理员配置
# ============================================================

# 管理员密码，优先从环境变量读取
ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD', 'jingjibls')

# 管理员会话有效期（秒），默认30分钟
ADMIN_SESSION_TIMEOUT = 30 * 60

# ============================================================
# 数据库配置
# ============================================================

DB_PATH = os.environ.get('DB_PATH', 'jingjibls.db')

# ============================================================
# 速率限制配置
# ============================================================

# 投票限制：同一IP在60秒内最多投5票
VOTE_RATE_LIMIT_SECONDS = 60
VOTE_RATE_LIMIT_MAX = 5

# API请求限制：同一IP在10秒内最多30次
API_RATE_LIMIT_SECONDS = 10
API_RATE_LIMIT_MAX = 30

# 速率限制存储 {IP: [时间戳列表]}
rate_limit_store = defaultdict(list)

# ============================================================
# 验证码配置
# ============================================================

# 字符集（排除易混淆字符：0/O, 1/l/I）
CAPTCHA_CHARS = 'ABCDEFGHJKLMNPQRSTUVWXYZabcdefghjkmnpqrstuvwxyz23456789'


def generate_captcha():
    """生成验证码图片，返回 (验证码文本, 图片字节流)"""
    code = ''.join(random.sample(CAPTCHA_CHARS, 4))

    width, height = 120, 40
    image = Image.new('RGB', (width, height), color=(255, 255, 255))
    draw = ImageDraw.Draw(image)

    # 干扰线
    for _ in range(3):
        x1, y1 = random.randint(0, width), random.randint(0, height)
        x2, y2 = random.randint(0, width), random.randint(0, height)
        draw.line([(x1, y1), (x2, y2)],
                  fill=(random.randint(180, 220), random.randint(180, 220), random.randint(180, 220)))

    # 绘制字符
    try:
        font = ImageFont.truetype("arial.ttf", 28)
    except:
        font = ImageFont.load_default()

    for i, char in enumerate(code):
        x = 20 + i * 25 + random.randint(-3, 3)
        y = random.randint(5, 10)
        draw.text((x, y), char, font=font,
                  fill=(random.randint(0, 100), random.randint(0, 100), random.randint(150, 200)))

    # 干扰点
    for _ in range(30):
        x, y = random.randint(0, width), random.randint(0, height)
        draw.point((x, y), fill=(random.randint(150, 200), random.randint(150, 200), random.randint(150, 200)))

    output = io.BytesIO()
    image.save(output, format='PNG')
    output.seek(0)

    return code, output


# ============================================================
# 工具函数
# ============================================================

def get_db_connection():
    """获取数据库连接，失败返回None"""
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        return conn
    except Exception as e:
        print(f"[数据库错误] {e}")
        return None


def check_rate_limit(key, max_requests, time_window):
    """
    检查速率限制
    返回: True=允许, False=超限
    """
    now = time.time()
    # 清理过期记录
    rate_limit_store[key] = [ts for ts in rate_limit_store[key] if now - ts < time_window]

    if len(rate_limit_store[key]) >= max_requests:
        return False

    rate_limit_store[key].append(now)
    return True


def get_client_ip():
    """获取客户端真实IP（支持反向代理）"""
    if request.headers.get('X-Forwarded-For'):
        return request.headers.get('X-Forwarded-For').split(',')[0].strip()
    return request.remote_addr


def is_admin():
    """检查当前会话是否为已认证的管理员"""
    admin_login_time = session.get('admin_login_time')
    if not admin_login_time:
        return False

    # 检查会话是否过期
    if time.time() - admin_login_time > ADMIN_SESSION_TIMEOUT:
        session.pop('admin_login_time', None)
        return False

    return True


def safe_error_message(error):
    """返回安全的错误信息（不泄露内部细节）"""
    print(f"[错误] {type(error).__name__}: {error}")
    return "服务器内部错误，请稍后重试"


def init_db():
    """初始化数据库表结构"""
    conn = get_db_connection()
    if conn:
        cursor = conn.cursor()

        # 辩论赛主表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS jingjibls (
                marks TEXT PRIMARY KEY,
                zhengscore INTEGER DEFAULT 0,
                fanscore INTEGER DEFAULT 0,
                totalques TEXT,
                status TEXT DEFAULT 'pending'
            )
        ''')

        # 投票记录表（防重复投票）
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS vote_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                marks TEXT NOT NULL,
                voter_hash TEXT NOT NULL,
                voted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(marks, voter_hash)
            )
        ''')

        # 兼容旧数据库：添加status字段
        try:
            cursor.execute("ALTER TABLE jingjibls ADD COLUMN status TEXT DEFAULT 'pending'")
        except:
            pass

        conn.commit()
        conn.close()


# 启动时初始化数据库
init_db()


# ============================================================
# 页面路由
# ============================================================

@app.route('/')
def index():
    """展示页面"""
    return render_template('display.html')


@app.route('/vote')
def vote():
    """投票页面"""
    return render_template('vote.html')


@app.route('/admin')
def admin():
    """管理页面"""
    return render_template('admin.html')


# ============================================================
# 验证码接口
# ============================================================

@app.route('/api/captcha')
def get_captcha():
    """获取验证码图片"""
    code, output = generate_captcha()
    # 存储验证码哈希（比明文更安全）
    session['captcha_hash'] = hashlib.md5(code.lower().encode()).hexdigest()
    session['captcha_time'] = time.time()
    return output.getvalue(), 200, {'Content-Type': 'image/png'}


# ============================================================
# 管理员认证接口
# ============================================================

@app.route('/api/verify_password', methods=['POST'])
def verify_password():
    """验证管理员密码和验证码"""
    data = request.json
    password = data.get('password', '')
    captcha = data.get('captcha', '')

    # 速率限制
    client_ip = get_client_ip()
    if not check_rate_limit(f'login:{client_ip}', max_requests=5, time_window=60):
        return jsonify({'success': False, 'error': '登录尝试过于频繁，请稍后再试'}), 429

    # 验证码检查
    stored_hash = session.get('captcha_hash', '')
    captcha_time = session.get('captcha_time', 0)

    if not stored_hash:
        return jsonify({'success': False, 'error': '验证码已过期，请刷新'}), 400

    # 验证码有效期2分钟
    if time.time() - captcha_time > 120:
        session.pop('captcha_hash', None)
        session.pop('captcha_time', None)
        return jsonify({'success': False, 'error': '验证码已过期，请刷新'}), 400

    # 比对验证码哈希
    input_hash = hashlib.md5(captcha.lower().encode()).hexdigest()
    if input_hash != stored_hash:
        return jsonify({'success': False, 'error': '验证码错误'}), 400

    # 验证码一次性使用
    session.pop('captcha_hash', None)
    session.pop('captcha_time', None)

    # 验证密码
    if password == ADMIN_PASSWORD:
        session['admin_login_time'] = time.time()
        return jsonify({'success': True})
    else:
        return jsonify({'success': False, 'error': '密码错误'}), 401


@app.route('/api/check_admin')
def check_admin():
    """检查管理员登录状态"""
    return jsonify({'is_admin': is_admin()})


# ============================================================
# 辩论赛数据接口
# ============================================================

@app.route('/api/get_debates')
def get_debates():
    """获取所有辩论赛数据"""
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': '数据库连接失败'}), 500

    try:
        cursor = conn.cursor()
        cursor.execute("SELECT zhengscore, fanscore, totalques, marks, status FROM jingjibls ORDER BY marks DESC")
        data_list = [dict(row) for row in cursor.fetchall()]
        return jsonify({'success': True, 'data': data_list})
    except Exception as e:
        return jsonify({'error': safe_error_message(e)}), 500
    finally:
        conn.close()


@app.route('/api/get_debate/<string:debate_id>')
def get_debate(debate_id):
    """获取单个辩论赛数据"""
    conn = get_db_connection()
    if not conn:
        return jsonify({'error': '数据库连接失败'}), 500

    try:
        cursor = conn.cursor()
        cursor.execute("SELECT zhengscore, fanscore, totalques, marks, status FROM jingjibls WHERE marks = ?", (debate_id,))
        debate = cursor.fetchone()

        if debate:
            return jsonify({'success': True, 'data': dict(debate)})
        else:
            return jsonify({'error': '未找到辩论赛数据'}), 404
    except Exception as e:
        return jsonify({'error': safe_error_message(e)}), 500
    finally:
        conn.close()


# ============================================================
# 投票接口
# ============================================================

@app.route('/api/vote', methods=['POST'])
def submit_vote():
    """
    提交投票
    后端验证：状态检查、重复投票检查、速率限制、原子更新
    """
    data = request.json
    side = data.get('side')
    marks = data.get('marks')
    fingerprint = data.get('fingerprint', '')

    # 参数验证
    if not side or side not in ['zheng', 'fan']:
        return jsonify({'error': '无效的投票选项'}), 400
    if not marks:
        return jsonify({'error': '缺少辩论赛标识'}), 400

    # 速率限制
    client_ip = get_client_ip()
    if not check_rate_limit(f'vote:{client_ip}', VOTE_RATE_LIMIT_MAX, VOTE_RATE_LIMIT_SECONDS):
        return jsonify({'error': '投票过于频繁，请稍后再试'}), 429

    # 生成投票者唯一哈希
    voter_hash = hashlib.sha256(f"{client_ip}:{fingerprint}:{marks}".encode()).hexdigest()

    conn = get_db_connection()
    if not conn:
        return jsonify({'error': '数据库连接失败'}), 500

    try:
        cursor = conn.cursor()

        # 检查辩论赛状态
        cursor.execute("SELECT marks, status FROM jingjibls WHERE marks = ?", (marks,))
        debate = cursor.fetchone()

        if not debate:
            return jsonify({'error': '未找到辩论赛数据'}), 404

        if debate['status'] != 'voting':
            return jsonify({'error': '投票未开始或已结束'}), 403

        # 插入投票记录（UNIQUE约束防重复）
        try:
            cursor.execute("INSERT INTO vote_records (marks, voter_hash) VALUES (?, ?)", (marks, voter_hash))
        except sqlite3.IntegrityError:
            return jsonify({'error': '您已经投过票了'}), 409

        # 原子更新票数
        if side == 'zheng':
            cursor.execute("UPDATE jingjibls SET zhengscore = COALESCE(zhengscore, 0) + 1 WHERE marks = ?", (marks,))
        else:
            cursor.execute("UPDATE jingjibls SET fanscore = COALESCE(fanscore, 0) + 1 WHERE marks = ?", (marks,))

        conn.commit()

        # 返回更新后的票数
        cursor.execute("SELECT zhengscore, fanscore FROM jingjibls WHERE marks = ?", (marks,))
        result = cursor.fetchone()

        return jsonify({
            'success': True,
            'message': '投票成功',
            'zhengscore': result['zhengscore'] or 0,
            'fanscore': result['fanscore'] or 0
        })

    except Exception as e:
        conn.rollback()
        return jsonify({'error': safe_error_message(e)}), 500
    finally:
        conn.close()


# ============================================================
# 管理员操作接口（需要认证）
# ============================================================

@app.route('/api/create_debate', methods=['POST'])
def create_debate():
    """创建新辩论赛"""
    if not is_admin():
        return jsonify({'error': '需要管理员权限'}), 403

    data = request.json
    if not data.get('totalques'):
        return jsonify({'error': '辩论题目不能为空'}), 400

    conn = get_db_connection()
    if not conn:
        return jsonify({'error': '数据库连接失败'}), 500

    try:
        cursor = conn.cursor()
        marks = data.get('marks') or datetime.now().strftime('%Y%m%d%H%M%S')
        cursor.execute(
            "INSERT INTO jingjibls (zhengscore, fanscore, totalques, marks) VALUES (?, ?, ?, ?)",
            (0, 0, data.get('totalques', ''), marks)
        )
        conn.commit()
        return jsonify({'success': True, 'message': '创建成功'})
    except Exception as e:
        conn.rollback()
        return jsonify({'error': safe_error_message(e)}), 500
    finally:
        conn.close()


@app.route('/api/update_debate', methods=['POST'])
def update_debate():
    """更新辩论赛信息"""
    if not is_admin():
        return jsonify({'error': '需要管理员权限'}), 403

    data = request.json
    marks = data.get('marks')

    if not marks:
        return jsonify({'error': '缺少辩论赛标识'}), 400

    conn = get_db_connection()
    if not conn:
        return jsonify({'error': '数据库连接失败'}), 500

    try:
        cursor = conn.cursor()
        cursor.execute("UPDATE jingjibls SET totalques = ? WHERE marks = ?", (data.get('totalques', ''), marks))
        conn.commit()
        return jsonify({'success': True, 'message': '更新成功'})
    except Exception as e:
        conn.rollback()
        return jsonify({'error': safe_error_message(e)}), 500
    finally:
        conn.close()


@app.route('/api/delete_debate', methods=['POST'])
def delete_debate():
    """删除辩论赛"""
    if not is_admin():
        return jsonify({'error': '需要管理员权限'}), 403

    data = request.json
    marks = data.get('marks')

    if not marks:
        return jsonify({'error': '缺少辩论赛标识'}), 400

    conn = get_db_connection()
    if not conn:
        return jsonify({'error': '数据库连接失败'}), 500

    try:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM vote_records WHERE marks = ?", (marks,))
        cursor.execute("DELETE FROM jingjibls WHERE marks = ?", (marks,))
        conn.commit()
        return jsonify({'success': True, 'message': '删除成功'})
    except Exception as e:
        conn.rollback()
        return jsonify({'error': safe_error_message(e)}), 500
    finally:
        conn.close()


@app.route('/api/reset_votes', methods=['POST'])
def reset_votes():
    """重置票数（同时清除投票记录）"""
    if not is_admin():
        return jsonify({'error': '需要管理员权限'}), 403

    data = request.json
    marks = data.get('marks')

    if not marks:
        return jsonify({'error': '缺少辩论赛标识'}), 400

    conn = get_db_connection()
    if not conn:
        return jsonify({'error': '数据库连接失败'}), 500

    try:
        cursor = conn.cursor()
        cursor.execute("SELECT marks FROM jingjibls WHERE marks = ?", (marks,))
        if not cursor.fetchone():
            return jsonify({'error': '未找到辩论赛数据'}), 404

        cursor.execute("DELETE FROM vote_records WHERE marks = ?", (marks,))
        cursor.execute("UPDATE jingjibls SET zhengscore = 0, fanscore = 0, status = 'pending' WHERE marks = ?", (marks,))
        conn.commit()
        return jsonify({'success': True, 'message': '票数已重置，投票已设为未开始'})
    except Exception as e:
        conn.rollback()
        return jsonify({'error': safe_error_message(e)}), 500
    finally:
        conn.close()


@app.route('/api/set_voting_status', methods=['POST'])
def set_voting_status():
    """设置投票状态（pending/voting/closed）"""
    if not is_admin():
        return jsonify({'error': '需要管理员权限'}), 403

    data = request.json
    marks = data.get('marks')
    status = data.get('status')

    if not marks:
        return jsonify({'error': '缺少辩论赛标识'}), 400
    if status not in ['pending', 'voting', 'closed']:
        return jsonify({'error': '无效的投票状态'}), 400

    conn = get_db_connection()
    if not conn:
        return jsonify({'error': '数据库连接失败'}), 500

    try:
        cursor = conn.cursor()
        cursor.execute("SELECT marks FROM jingjibls WHERE marks = ?", (marks,))
        if not cursor.fetchone():
            return jsonify({'error': '未找到辩论赛数据'}), 404

        cursor.execute("UPDATE jingjibls SET status = ? WHERE marks = ?", (status, marks))
        conn.commit()

        status_text = {'pending': '未开始', 'voting': '进行中', 'closed': '已结束'}.get(status, status)
        return jsonify({'success': True, 'message': f'投票已{status_text}'})
    except Exception as e:
        conn.rollback()
        return jsonify({'error': safe_error_message(e)}), 500
    finally:
        conn.close()


# ============================================================
# 启动入口
# ============================================================

if __name__ == '__main__':
    # 生产环境请关闭debug模式
    app.run(debug=True, host='0.0.0.0', port=50004)
