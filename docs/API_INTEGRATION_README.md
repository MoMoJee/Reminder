# 📋 服务端API对接文档包

## 📂 文档结构

```
docs/
├── API_INTERFACE_SPECIFICATION.md    # 详细接口规范文档
├── API_QUICK_CHECKLIST.md            # 快速对接清单
└── API_INTEGRATION_README.md         # 本文件

webhook_test_server.py                 # 测试服务器（可直接运行）
```

## 🎯 对接流程

### 1. 需求理解阶段
📖 **阅读文档**: `API_INTERFACE_SPECIFICATION.md`
- 完整的业务需求说明
- 详细的接口规范
- 数据库设计建议
- 安全认证方案

### 2. 快速开发阶段  
📋 **参考清单**: `API_QUICK_CHECKLIST.md`
- 5个核心接口
- 最小可用实现
- 测试用例

### 3. 联调测试阶段
🧪 **使用测试服务器**: `webhook_test_server.py`
```bash
# 安装依赖
pip install flask

# 启动测试服务器
python webhook_test_server.py

# 测试客户端连接
python main.py webhook test
python main.py webhook sync
```

## 🔧 核心接口概览

| 接口 | 方法 | 路径 | 功能 |
|------|------|------|------|
| 健康检查 | GET | `/api/health` | 服务状态检查 |
| 创建提醒 | POST | `/api/reminders` | 客户端推送提醒 |
| 获取列表 | GET | `/api/reminders` | 客户端拉取提醒 |
| 更新提醒 | PUT | `/api/reminders/{id}` | 修改现有提醒 |
| 删除提醒 | DELETE | `/api/reminders/{id}` | 删除指定提醒 |

## 🔐 认证要求

### 基础认证（必需）
```http
X-API-Key: {用户API密钥}
X-Device-ID: {设备唯一标识}
```

### HMAC签名（推荐）
```http
X-Signature: {时间戳}.{HMAC-SHA256签名}
```

## 📊 数据格式示例

### 提醒对象结构
```json
{
  "id": "客户端UUID",
  "title": "提醒标题",
  "content": "详细内容",
  "priority": "HIGH|NORMAL|LOW",
  "trigger_at": "2025-08-19T09:00:00Z",
  "device_id": "设备标识",
  "device_name": "设备名称",
  "created_at": "2025-08-18T11:30:00Z",
  "updated_at": "2025-08-18T11:30:00Z"
}
```

## 🚨 关键注意事项

1. **时间格式**: 统一使用UTC时间，ISO 8601格式
2. **设备过滤**: 获取列表时必须支持`exclude_device`参数，避免同步循环
3. **ID映射**: 客户端ID需要映射到服务器端ID
4. **错误处理**: 返回标准HTTP状态码和JSON错误信息

## 🧪 测试验证

### 自动化测试
```bash
# 配置测试环境
python main.py webhook config --url "http://127.0.0.1:8000" --api-key "test123" --enable

# 连接测试
python main.py webhook test

# 创建测试提醒
python main.py create "测试提醒" -t "2025-08-19 15:00:00"

# 同步测试
python main.py webhook sync

# 查看同步状态
python main.py webhook status
```

### 手动测试
```bash
# 健康检查
curl http://127.0.0.1:8000/api/health

# 创建提醒
curl -X POST http://127.0.0.1:8000/api/reminders \
  -H "Content-Type: application/json" \
  -H "X-API-Key: test123" \
  -d '{"id":"test-001","title":"测试","device_id":"test","created_at":"2025-08-18T11:30:00Z","updated_at":"2025-08-18T11:30:00Z"}'

# 获取列表
curl "http://127.0.0.1:8000/api/reminders?exclude_device=test" \
  -H "X-API-Key: test123"
```

## 📞 技术支持

### 开发期间
- **测试环境**: http://127.0.0.1:8000
- **测试API Key**: `test123`
- **调试接口**: `/api/debug/reminders`

### 问题反馈
- **文档问题**: 接口规范不清楚或遗漏
- **技术问题**: 实现过程中的技术难题  
- **测试问题**: 联调过程中的错误

### 联系方式
- **技术对接人**: [您的姓名]
- **联系方式**: [微信/QQ/邮箱]
- **响应时间**: 工作日内4小时响应

## 📈 开发建议

### 最小可用产品(MVP)
1. 实现5个核心接口
2. 支持API Key认证
3. 基础的错误处理
4. 简单的数据存储

### 生产环境优化
1. 添加HMAC签名验证
2. 实现请求频率限制
3. 添加日志和监控
4. 数据库索引优化
5. 支持批量操作

### 扩展功能
1. 多用户支持
2. 权限管理
3. 数据备份
4. 实时通知推送

## 📝 版本历史

- **v1.0** (2025-08-18): 初始版本，包含完整接口规范
- 后续版本将根据对接过程中的反馈进行优化

---

**祝开发顺利！有任何问题随时联系 🚀**
