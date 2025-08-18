# 智能提醒器 API 对接清单

## 🎯 快速对接要点

### 必需实现的接口（5个）
```
✅ GET  /api/health           - 健康检查
✅ POST /api/reminders        - 创建提醒
✅ GET  /api/reminders        - 获取提醒列表
✅ PUT  /api/reminders/{id}   - 更新提醒
✅ DELETE /api/reminders/{id} - 删除提醒
```

### 认证方式
```
请求头: X-API-Key: {用户密钥}
请求头: X-Device-ID: {设备标识}
```

### 数据格式示例

#### 创建提醒请求
```json
{
  "id": "client-uuid-here",
  "title": "会议提醒", 
  "content": "产品评审会议",
  "priority": "HIGH",
  "trigger_at": "2025-08-19T09:00:00Z",
  "device_id": "windows-xxx",
  "device_name": "张三的电脑",
  "created_at": "2025-08-18T11:30:00Z",
  "updated_at": "2025-08-18T11:30:00Z"
}
```

#### 创建提醒响应
```json
{
  "success": true,
  "remote_id": "server-generated-id"
}
```

#### 获取提醒列表
```
GET /api/reminders?exclude_device=windows-xxx&since=2025-08-18T00:00:00Z
```

```json
{
  "success": true,
  "reminders": [
    {
      "id": "server-id-123",
      "title": "团队会议",
      "trigger_at": "2025-08-19T14:00:00Z",
      "device_id": "mobile-app-456",
      "updated_at": "2025-08-18T10:30:00Z"
    }
  ]
}
```

## 🔧 快速测试

### 启动测试服务器（Python Flask）
```python
# 保存为 test_server.py
from flask import Flask, request, jsonify
import time

app = Flask(__name__)
reminders = {}

@app.route('/api/health')
def health():
    return {"status": "ok", "server": "Test Server"}

@app.route('/api/reminders', methods=['POST'])
def create():
    data = request.json
    remote_id = f"srv_{len(reminders)+1}"
    reminders[remote_id] = data
    return {"success": True, "remote_id": remote_id}

@app.route('/api/reminders')
def list_reminders():
    exclude = request.args.get('exclude_device')
    result = []
    for rid, reminder in reminders.items():
        if exclude and reminder.get('device_id') == exclude:
            continue
        result.append({**reminder, 'id': rid})
    return {"success": True, "reminders": result}

@app.route('/api/reminders/<rid>', methods=['PUT'])
def update(rid):
    if rid in reminders:
        reminders[rid].update(request.json)
        return {"success": True}
    return {"error": "Not found"}, 404

@app.route('/api/reminders/<rid>', methods=['DELETE'])
def delete(rid):
    if rid in reminders:
        del reminders[rid]
        return {"success": True}
    return {"error": "Not found"}, 404

if __name__ == '__main__':
    app.run(port=8000, debug=True)
```

### 运行测试
```bash
# 1. 启动服务器
python test_server.py

# 2. 测试客户端连接
python main.py webhook test

# 3. 手动同步测试
python main.py webhook sync
```

## 📋 对接检查清单

- [ ] 服务器可访问性测试
- [ ] 健康检查接口 (/api/health)
- [ ] API Key 认证机制
- [ ] 创建提醒接口
- [ ] 获取提醒列表接口  
- [ ] 更新提醒接口
- [ ] 删除提醒接口
- [ ] 设备过滤功能 (exclude_device)
- [ ] 时间过滤功能 (since 参数)
- [ ] 错误处理和状态码
- [ ] 数据格式验证

## 🚨 重要注意事项

1. **时间格式**: 统一使用 UTC 时间，ISO 8601 格式
2. **设备过滤**: 获取列表时必须支持 exclude_device 参数
3. **ID映射**: 客户端ID → 服务器ID 的映射关系
4. **字符编码**: UTF-8
5. **请求大小**: 单个提醒数据约1-2KB

## 📞 联系方式

**如有疑问请联系:**
- 技术对接人: [您的姓名]
- 微信/QQ: [联系方式]  
- 邮箱: [您的邮箱]

**完整接口文档**: 参见 `API_INTERFACE_SPECIFICATION.md`
