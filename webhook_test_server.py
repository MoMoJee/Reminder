"""
智能提醒器 API 测试服务器
用于开发阶段的接口测试和对接验证

运行方式:
pip install flask
python webhook_test_server.py

测试地址: http://127.0.0.1:8000
"""

from flask import Flask, request, jsonify
import time
import uuid
import json
from datetime import datetime

app = Flask(__name__)

# 内存数据库（仅用于测试）
reminders_db = {}
api_keys = {
    "test123": "测试用户A",
    "demo456": "测试用户B"
}

def verify_api_key():
    """验证API密钥"""
    api_key = request.headers.get('X-API-Key')
    if not api_key or api_key not in api_keys:
        return False, jsonify({
            "success": False,
            "error": {
                "code": "INVALID_API_KEY",
                "message": "API密钥无效或缺失"
            }
        }), 401
    return True, None, None

def get_current_timestamp():
    """获取当前时间戳"""
    return datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')

@app.route('/api/health', methods=['GET'])
def health_check():
    """健康检查接口"""
    return jsonify({
        "status": "ok",
        "server": "智能提醒器测试服务器",
        "version": "1.0.0",
        "timestamp": get_current_timestamp(),
        "maintenance": False,
        "total_reminders": len(reminders_db)
    })

@app.route('/api/reminders', methods=['POST'])
def create_reminder():
    """创建提醒接口"""
    # 验证API密钥
    valid, error_response, status_code = verify_api_key()
    if not valid:
        return error_response, status_code
    
    try:
        data = request.json
        if not data:
            return jsonify({
                "success": False,
                "error": {
                    "code": "VALIDATION_ERROR", 
                    "message": "请求体不能为空"
                }
            }), 400
        
        # 验证必需字段
        required_fields = ['id', 'title', 'device_id', 'created_at', 'updated_at']
        for field in required_fields:
            if field not in data:
                return jsonify({
                    "success": False,
                    "error": {
                        "code": "VALIDATION_ERROR",
                        "message": f"缺少必需字段: {field}"
                    }
                }), 400
        
        # 检查ID是否重复
        client_id = data['id']
        for existing_reminder in reminders_db.values():
            if existing_reminder.get('client_id') == client_id:
                return jsonify({
                    "success": False,
                    "error": {
                        "code": "DUPLICATE_ID",
                        "message": f"提醒ID已存在: {client_id}"
                    }
                }), 409
        
        # 生成服务器端ID
        remote_id = f"srv_rem_{int(time.time())}_{len(reminders_db)+1}"
        
        # 保存提醒
        reminder_data = {
            **data,
            'remote_id': remote_id,
            'client_id': client_id,
            'server_created_at': get_current_timestamp(),
            'last_synced': get_current_timestamp()
        }
        reminders_db[remote_id] = reminder_data
        
        print(f"[CREATE] 创建提醒成功: {data.get('title')} (ID: {remote_id})")
        
        return jsonify({
            "success": True,
            "remote_id": remote_id,
            "message": "提醒创建成功",
            "created_at": get_current_timestamp()
        }), 201
        
    except Exception as e:
        print(f"[ERROR] 创建提醒失败: {str(e)}")
        return jsonify({
            "success": False,
            "error": {
                "code": "INTERNAL_ERROR",
                "message": f"服务器内部错误: {str(e)}"
            }
        }), 500

@app.route('/api/reminders', methods=['GET'])
def get_reminders():
    """获取提醒列表接口"""
    # 验证API密钥
    valid, error_response, status_code = verify_api_key()
    if not valid:
        return error_response, status_code
    
    try:
        # 获取查询参数
        since = request.args.get('since')
        exclude_device = request.args.get('exclude_device')
        status_filter = request.args.get('status')
        limit = int(request.args.get('limit', 100))
        offset = int(request.args.get('offset', 0))
        
        # 过滤提醒
        filtered_reminders = []
        for remote_id, reminder in reminders_db.items():
            # 排除指定设备
            if exclude_device and reminder.get('device_id') == exclude_device:
                continue
            
            # 状态过滤
            if status_filter and reminder.get('status') != status_filter:
                continue
            
            # 时间过滤（简化实现）
            if since:
                try:
                    since_time = datetime.fromisoformat(since.replace('Z', '+00:00'))
                    updated_time = datetime.fromisoformat(reminder.get('updated_at', '').replace('Z', '+00:00'))
                    if updated_time <= since_time:
                        continue
                except:
                    pass
            
            # 构造返回数据
            result_reminder = {
                'id': remote_id,
                'original_client_id': reminder.get('client_id'),
                'title': reminder.get('title'),
                'content': reminder.get('content', ''),
                'tags': reminder.get('tags', []),
                'priority': reminder.get('priority', 'NORMAL'),
                'status': reminder.get('status', 'active'),
                'trigger_at': reminder.get('trigger_at'),
                'rrule': reminder.get('rrule'),
                'device_id': reminder.get('device_id'),
                'device_name': reminder.get('device_name'),
                'created_at': reminder.get('created_at'),
                'updated_at': reminder.get('updated_at'),
                'sync_timestamp': reminder.get('last_synced')
            }
            filtered_reminders.append(result_reminder)
        
        # 分页
        total = len(filtered_reminders)
        start = offset
        end = offset + limit
        page_reminders = filtered_reminders[start:end]
        
        print(f"[GET] 返回提醒列表: {len(page_reminders)}/{total} (设备过滤: {exclude_device})")
        
        return jsonify({
            "success": True,
            "reminders": page_reminders,
            "pagination": {
                "total": total,
                "limit": limit,
                "offset": offset,
                "has_more": end < total
            },
            "sync_info": {
                "server_timestamp": get_current_timestamp(),
                "last_modified": get_current_timestamp()
            }
        })
        
    except Exception as e:
        print(f"[ERROR] 获取提醒列表失败: {str(e)}")
        return jsonify({
            "success": False,
            "error": {
                "code": "INTERNAL_ERROR",
                "message": f"服务器内部错误: {str(e)}"
            }
        }), 500

@app.route('/api/reminders/<remote_id>', methods=['PUT'])
def update_reminder(remote_id):
    """更新提醒接口"""
    # 验证API密钥
    valid, error_response, status_code = verify_api_key()
    if not valid:
        return error_response, status_code
    
    try:
        if remote_id not in reminders_db:
            return jsonify({
                "success": False,
                "error": {
                    "code": "REMINDER_NOT_FOUND",
                    "message": f"提醒不存在: {remote_id}"
                }
            }), 404
        
        data = request.json
        if not data:
            return jsonify({
                "success": False,
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "请求体不能为空"
                }
            }), 400
        
        # 更新提醒数据
        reminders_db[remote_id].update(data)
        reminders_db[remote_id]['updated_at'] = get_current_timestamp()
        reminders_db[remote_id]['last_synced'] = get_current_timestamp()
        
        print(f"[UPDATE] 更新提醒成功: {reminders_db[remote_id].get('title')} (ID: {remote_id})")
        
        return jsonify({
            "success": True,
            "message": "提醒更新成功",
            "updated_at": get_current_timestamp(),
            "conflicts": []
        })
        
    except Exception as e:
        print(f"[ERROR] 更新提醒失败: {str(e)}")
        return jsonify({
            "success": False,
            "error": {
                "code": "INTERNAL_ERROR",
                "message": f"服务器内部错误: {str(e)}"
            }
        }), 500

@app.route('/api/reminders/<remote_id>', methods=['DELETE'])
def delete_reminder(remote_id):
    """删除提醒接口"""
    # 验证API密钥
    valid, error_response, status_code = verify_api_key()
    if not valid:
        return error_response, status_code
    
    try:
        if remote_id not in reminders_db:
            return jsonify({
                "success": False,
                "error": {
                    "code": "REMINDER_NOT_FOUND",
                    "message": f"提醒不存在: {remote_id}"
                }
            }), 404
        
        reminder_title = reminders_db[remote_id].get('title', 'Unknown')
        del reminders_db[remote_id]
        
        print(f"[DELETE] 删除提醒成功: {reminder_title} (ID: {remote_id})")
        
        return jsonify({
            "success": True,
            "message": "提醒删除成功",
            "deleted_at": get_current_timestamp()
        })
        
    except Exception as e:
        print(f"[ERROR] 删除提醒失败: {str(e)}")
        return jsonify({
            "success": False,
            "error": {
                "code": "INTERNAL_ERROR",
                "message": f"服务器内部错误: {str(e)}"
            }
        }), 500

@app.route('/api/debug/reminders', methods=['GET'])
def debug_reminders():
    """调试接口：查看所有提醒数据"""
    return jsonify({
        "total_reminders": len(reminders_db),
        "reminders": reminders_db,
        "api_keys": list(api_keys.keys())
    })

@app.route('/api/debug/clear', methods=['POST'])
def debug_clear():
    """调试接口：清空所有数据"""
    global reminders_db
    count = len(reminders_db)
    reminders_db = {}
    return jsonify({
        "message": f"已清空 {count} 个提醒",
        "timestamp": get_current_timestamp()
    })

@app.errorhandler(404)
def not_found(error):
    return jsonify({
        "success": False,
        "error": {
            "code": "NOT_FOUND",
            "message": "接口不存在"
        }
    }), 404

@app.errorhandler(405)
def method_not_allowed(error):
    return jsonify({
        "success": False,
        "error": {
            "code": "METHOD_NOT_ALLOWED",
            "message": "HTTP方法不允许"
        }
    }), 405

if __name__ == '__main__':
    print("=" * 60)
    print("🚀 智能提醒器 API 测试服务器启动")
    print("=" * 60)
    print(f"📡 服务地址: http://127.0.0.1:8000")
    print(f"📋 健康检查: http://127.0.0.1:8000/api/health")
    print(f"🔑 测试API Key: test123, demo456")
    print(f"🛠️ 调试接口: http://127.0.0.1:8000/api/debug/reminders")
    print("=" * 60)
    print("📚 接口列表:")
    print("  GET    /api/health")
    print("  POST   /api/reminders")
    print("  GET    /api/reminders")
    print("  PUT    /api/reminders/{id}")
    print("  DELETE /api/reminders/{id}")
    print("  GET    /api/debug/reminders")
    print("  POST   /api/debug/clear")
    print("=" * 60)
    print("🧪 测试命令:")
    print("  python main.py webhook test")
    print("  python main.py webhook sync")
    print("=" * 60)
    
    try:
        app.run(host='127.0.0.1', port=8000, debug=True)
    except KeyboardInterrupt:
        print("\n👋 服务器已停止")
