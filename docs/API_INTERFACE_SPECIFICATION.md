# 智能提醒器 - 服务端API接口需求文档

## 📋 文档信息

- **文档版本**: v1.0
- **创建日期**: 2025-08-18
- **项目名称**: 智能提醒器 HTTP Webhook 集成
- **客户端**: Windows 桌面应用程序
- **协议**: HTTP/HTTPS RESTful API
- **数据格式**: JSON

## 🎯 业务需求概述

智能提醒器是一个 Windows 桌面应用，需要与远程服务实现提醒数据的双向同步，支持多设备间的提醒共享。用户可以在不同设备上创建、修改、删除提醒，所有变更都会自动同步到其他设备。

### 核心功能
- 📤 **上传同步**: 将本地创建/修改的提醒推送到服务器
- 📥 **下载同步**: 从服务器获取其他设备的提醒变更
- 🔄 **冲突解决**: 处理多设备间的数据冲突
- 🔐 **安全认证**: API Key + 可选 HMAC 签名验证

## 🌐 接口规范

### Base URL
```
生产环境: https://your-domain.com
测试环境: http://127.0.0.1:8000
```

### 通用请求头
```http
Content-Type: application/json
X-API-Key: {用户的API密钥}
X-Device-ID: {设备唯一标识}
User-Agent: Smart-Reminder/2.0.0 ({设备名称})
```

### 可选安全头（推荐）
```http
X-Signature: {时间戳}.{HMAC签名}
```

## 📡 API 接口详细规范

### 1. 健康检查接口

#### `GET /api/health`

**功能**: 检查服务可用性，用于连接测试

**请求参数**: 无

**响应示例**:
```json
{
  "status": "ok",
  "server": "Calendar API Server",
  "version": "1.0.0",
  "timestamp": "2025-08-18T11:30:00Z",
  "maintenance": false
}
```

**状态码**:
- `200`: 服务正常
- `503`: 服务维护中

---

### 2. 创建提醒接口

#### `POST /api/reminders`

**功能**: 创建新提醒，客户端向服务器推送本地创建的提醒

**请求体结构**:
```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "title": "团队会议",
  "content": "讨论Q3项目规划",
  "tags": ["工作", "会议", "重要"],
  "priority": "HIGH",
  "status": "active",
  
  // 时间相关
  "trigger_at": "2025-08-19T09:00:00Z",
  "duration_seconds": 3600,
  "countdown_start": "2025-08-19T08:00:00Z",
  
  // 重复规则
  "rrule": "FREQ=WEEKLY;BYDAY=MO",
  "rrule_info": {
    "rule_string": "FREQ=WEEKLY;BYDAY=MO",
    "complexity": "SIMPLE",
    "estimated_occurrences": 52,
    "next_occurrences_cache": [
      "2025-08-26T09:00:00Z",
      "2025-09-02T09:00:00Z"
    ],
    "cache_expires_at": "2025-08-19T09:00:00Z",
    "parse_errors": []
  },
  
  // 时区处理
  "timezone_handling": "LOCAL",
  "specific_timezone": "Asia/Shanghai",
  
  // 设备信息
  "device_id": "windows-12a326ad9941ea0f",
  "device_name": "张三的电脑",
  "sync_timestamp": "2025-08-18T11:30:00Z",
  
  // 行为配置
  "miss_policy": "LATEST_ONLY",
  "quiet_hours_behavior": "DEFER_TO_NEXT_ACTIVE",
  "max_retries": 3,
  
  // 时间戳
  "created_at": "2025-08-18T11:30:00Z",
  "updated_at": "2025-08-18T11:30:00Z",
  
  // 扩展数据
  "metadata": {
    "source": "desktop_app",
    "import_source": "outlook_calendar"
  }
}
```

**字段说明**:

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| id | string | ✅ | 客户端生成的UUID |
| title | string | ✅ | 提醒标题，最大200字符 |
| content | string | ❌ | 提醒内容，最大2000字符 |
| tags | array | ❌ | 标签数组 |
| priority | string | ✅ | 优先级: CRITICAL/HIGH/NORMAL/LOW/DEBUG |
| status | string | ✅ | 状态: active/paused/completed/expired/deleted |
| trigger_at | string | ✅ | 触发时间(ISO 8601 UTC) |
| duration_seconds | number | ❌ | 持续时间（秒） |
| rrule | string | ❌ | iCal RRULE 重复规则 |
| device_id | string | ✅ | 设备唯一标识 |
| device_name | string | ✅ | 设备显示名称 |
| timezone_handling | string | ❌ | 时区处理方式 |
| created_at | string | ✅ | 创建时间(ISO 8601 UTC) |
| updated_at | string | ✅ | 更新时间(ISO 8601 UTC) |

**响应示例**:
```json
{
  "success": true,
  "remote_id": "srv_rem_12345678",
  "message": "提醒创建成功",
  "created_at": "2025-08-18T11:30:15Z"
}
```

**状态码**:
- `201`: 创建成功
- `400`: 请求参数错误
- `401`: 认证失败
- `409`: 提醒ID已存在
- `422`: 数据验证失败

---

### 3. 获取提醒列表接口

#### `GET /api/reminders`

**功能**: 获取提醒列表，支持时间范围和设备过滤

**查询参数**:

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| since | string | ❌ | 获取此时间后的更新(ISO 8601) |
| until | string | ❌ | 获取此时间前的更新(ISO 8601) |
| exclude_device | string | ❌ | 排除指定设备ID的提醒 |
| status | string | ❌ | 过滤状态: active/paused/completed |
| limit | number | ❌ | 限制返回数量，默认100，最大1000 |
| offset | number | ❌ | 分页偏移量，默认0 |

**请求示例**:
```http
GET /api/reminders?since=2025-08-18T00:00:00Z&exclude_device=windows-12a326ad9941ea0f&limit=50
```

**响应示例**:
```json
{
  "success": true,
  "reminders": [
    {
      "id": "srv_rem_12345678",
      "original_client_id": "550e8400-e29b-41d4-a716-446655440000",
      "title": "产品评审会议",
      "content": "评审新功能设计方案",
      "tags": ["工作", "产品"],
      "priority": "HIGH",
      "status": "active",
      "trigger_at": "2025-08-19T14:00:00Z",
      "rrule": null,
      "device_id": "mobile_app_987654321",
      "device_name": "张三的iPhone",
      "created_at": "2025-08-18T10:00:00Z",
      "updated_at": "2025-08-18T10:30:00Z",
      "sync_timestamp": "2025-08-18T10:30:15Z"
    }
  ],
  "pagination": {
    "total": 156,
    "limit": 50,
    "offset": 0,
    "has_more": true
  },
  "sync_info": {
    "server_timestamp": "2025-08-18T11:30:00Z",
    "last_modified": "2025-08-18T11:25:30Z"
  }
}
```

**状态码**:
- `200`: 获取成功
- `400`: 参数错误
- `401`: 认证失败

---

### 4. 更新提醒接口

#### `PUT /api/reminders/{remote_id}`

**功能**: 更新已存在的提醒

**路径参数**:
- `remote_id`: 服务器端提醒ID

**请求体**: 与创建接口相同，但所有字段都是可选的（只更新提供的字段）

**响应示例**:
```json
{
  "success": true,
  "message": "提醒更新成功",
  "updated_at": "2025-08-18T11:35:00Z",
  "conflicts": []
}
```

**状态码**:
- `200`: 更新成功
- `400`: 参数错误
- `401`: 认证失败
- `404`: 提醒不存在
- `409`: 更新冲突

---

### 5. 删除提醒接口

#### `DELETE /api/reminders/{remote_id}`

**功能**: 删除指定提醒

**路径参数**:
- `remote_id`: 服务器端提醒ID

**响应示例**:
```json
{
  "success": true,
  "message": "提醒删除成功",
  "deleted_at": "2025-08-18T11:40:00Z"
}
```

**状态码**:
- `200`: 删除成功
- `401`: 认证失败
- `404`: 提醒不存在

---

### 6. 批量操作接口（可选）

#### `POST /api/reminders/batch`

**功能**: 批量创建、更新、删除提醒，提高同步效率

**请求体**:
```json
{
  "operations": [
    {
      "action": "create",
      "data": { /* 提醒数据 */ }
    },
    {
      "action": "update",
      "remote_id": "srv_rem_12345678",
      "data": { "title": "新标题" }
    },
    {
      "action": "delete",
      "remote_id": "srv_rem_87654321"
    }
  ]
}
```

**响应示例**:
```json
{
  "success": true,
  "results": [
    {
      "action": "create",
      "success": true,
      "remote_id": "srv_rem_99999999"
    },
    {
      "action": "update",
      "success": true,
      "remote_id": "srv_rem_12345678"
    },
    {
      "action": "delete",
      "success": false,
      "error": "提醒不存在"
    }
  ],
  "summary": {
    "total": 3,
    "success": 2,
    "failed": 1
  }
}
```

## 🔐 认证和安全

### API Key 认证（必需）

1. **获取API Key**: 用户注册后分配唯一的API Key
2. **请求头携带**: 每个请求都需要在 `X-API-Key` 头中携带
3. **设备标识**: `X-Device-ID` 用于标识不同设备，避免同步循环

### HMAC 签名认证（推荐）

**签名算法**: HMAC-SHA256

**签名内容**:
```
message = "{HTTP_METHOD}|{REQUEST_PATH}|{REQUEST_BODY}|{TIMESTAMP}"
signature = HMAC-SHA256(secret_key, message)
```

**请求头**:
```http
X-Signature: {timestamp}.{signature}
```

**验证步骤**:
1. 提取时间戳和签名
2. 检查时间戳有效性（5分钟内）
3. 重建消息内容
4. 计算预期签名
5. 比较签名是否匹配

**示例代码（Python）**:
```python
import hmac
import hashlib
import time

def verify_signature(request, secret_key):
    signature_header = request.headers.get('X-Signature', '')
    if not signature_header:
        return False
    
    try:
        timestamp_str, expected_sig = signature_header.split('.', 1)
        timestamp = int(timestamp_str)
        
        # 检查时间戳（5分钟内有效）
        if abs(time.time() - timestamp) > 300:
            return False
        
        # 重建消息
        message = f"{request.method}|{request.path}|{request.body}|{timestamp_str}"
        
        # 计算签名
        actual_sig = hmac.new(
            secret_key.encode(),
            message.encode(),
            hashlib.sha256
        ).hexdigest()
        
        return hmac.compare_digest(expected_sig, actual_sig)
    except:
        return False
```

## 🗄️ 数据库设计建议

### 提醒表 (reminders)
```sql
CREATE TABLE reminders (
    -- 主键和标识
    id VARCHAR(50) PRIMARY KEY,                    -- 服务器端ID
    client_id VARCHAR(50),                         -- 客户端原始ID
    user_id VARCHAR(50) NOT NULL,                  -- 用户ID
    
    -- 基本信息
    title VARCHAR(200) NOT NULL,
    content TEXT,
    tags JSON,
    priority ENUM('CRITICAL','HIGH','NORMAL','LOW','DEBUG') DEFAULT 'NORMAL',
    status ENUM('active','paused','completed','expired','deleted') DEFAULT 'active',
    
    -- 时间相关
    trigger_at TIMESTAMP,
    duration_seconds INT,
    countdown_start TIMESTAMP,
    
    -- 重复规则
    rrule TEXT,
    rrule_info JSON,
    
    -- 时区处理
    timezone_handling VARCHAR(20) DEFAULT 'LOCAL',
    specific_timezone VARCHAR(50),
    
    -- 设备信息
    device_id VARCHAR(50) NOT NULL,
    device_name VARCHAR(100),
    
    -- 行为配置
    miss_policy VARCHAR(20) DEFAULT 'LATEST_ONLY',
    quiet_hours_behavior VARCHAR(30) DEFAULT 'DEFER_TO_NEXT_ACTIVE',
    max_retries INT DEFAULT 3,
    
    -- 扩展数据
    metadata JSON,
    
    -- 时间戳
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    sync_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    -- 索引
    INDEX idx_user_device (user_id, device_id),
    INDEX idx_updated_at (updated_at),
    INDEX idx_trigger_at (trigger_at),
    INDEX idx_status (status)
);
```

### API密钥表 (api_keys)
```sql
CREATE TABLE api_keys (
    api_key VARCHAR(100) PRIMARY KEY,
    user_id VARCHAR(50) NOT NULL,
    device_name VARCHAR(100),
    secret_key VARCHAR(100),                       -- HMAC密钥
    permissions JSON,                              -- 权限配置
    rate_limit INT DEFAULT 1000,                   -- 速率限制
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_used TIMESTAMP,
    expires_at TIMESTAMP,
    is_active BOOLEAN DEFAULT TRUE,
    
    INDEX idx_user_id (user_id)
);
```

## 📊 错误响应格式

### 标准错误响应
```json
{
  "success": false,
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "请求参数验证失败",
    "details": {
      "field": "title",
      "reason": "标题不能为空"
    }
  },
  "timestamp": "2025-08-18T11:30:00Z",
  "request_id": "req_12345678"
}
```

### 常见错误码

| 错误码 | HTTP状态码 | 说明 |
|--------|------------|------|
| INVALID_API_KEY | 401 | API密钥无效或过期 |
| INVALID_SIGNATURE | 401 | HMAC签名验证失败 |
| VALIDATION_ERROR | 400 | 请求参数验证失败 |
| REMINDER_NOT_FOUND | 404 | 提醒不存在 |
| DUPLICATE_ID | 409 | 提醒ID重复 |
| RATE_LIMIT_EXCEEDED | 429 | 请求频率超限 |
| INTERNAL_ERROR | 500 | 服务器内部错误 |

## 🚀 性能和限制

### 请求频率限制
- **默认限制**: 每分钟1000次请求
- **突发限制**: 每秒10次请求
- **批量操作**: 单次最多100个操作

### 数据限制
- **提醒标题**: 最大200字符
- **提醒内容**: 最大2000字符
- **标签数量**: 最多20个
- **单次查询**: 最多返回1000条记录

### 响应时间要求
- **健康检查**: < 100ms
- **CRUD操作**: < 500ms
- **批量操作**: < 2000ms

## 🧪 测试用例

### 基础功能测试
```bash
# 1. 健康检查
curl -X GET "http://127.0.0.1:8000/api/health"

# 2. 创建提醒
curl -X POST "http://127.0.0.1:8000/api/reminders" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: test123" \
  -H "X-Device-ID: windows-test" \
  -d '{
    "id": "test-reminder-001",
    "title": "测试提醒",
    "priority": "NORMAL",
    "trigger_at": "2025-08-19T09:00:00Z",
    "device_id": "windows-test",
    "device_name": "测试设备",
    "created_at": "2025-08-18T11:30:00Z",
    "updated_at": "2025-08-18T11:30:00Z"
  }'

# 3. 获取提醒列表
curl -X GET "http://127.0.0.1:8000/api/reminders?exclude_device=windows-test" \
  -H "X-API-Key: test123"

# 4. 更新提醒
curl -X PUT "http://127.0.0.1:8000/api/reminders/srv_rem_12345678" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: test123" \
  -d '{"title": "更新后的标题"}'

# 5. 删除提醒
curl -X DELETE "http://127.0.0.1:8000/api/reminders/srv_rem_12345678" \
  -H "X-API-Key: test123"
```

## 📞 技术对接信息

### 开发环境
- **测试地址**: `http://127.0.0.1:8000`
- **API Key**: `test123`
- **设备ID**: `windows-test`

### 联系方式
- **技术对接人**: [您的姓名]
- **邮箱**: [您的邮箱]
- **电话**: [您的电话]
- **微信**: [您的微信]

### 开发计划
- **需求确认**: 2025-08-18
- **接口开发**: 预计3-5个工作日
- **联调测试**: 预计2-3个工作日
- **上线部署**: 待定

## 📝 备注

1. **时间格式**: 所有时间都使用 ISO 8601 格式的 UTC 时间
2. **字符编码**: 统一使用 UTF-8 编码
3. **数据压缩**: 建议支持 gzip 压缩以减少传输量
4. **日志记录**: 请记录所有API调用日志，便于问题排查
5. **监控告警**: 建议添加接口可用性和响应时间监控

---

**文档版本**: v1.0  
**最后更新**: 2025-08-18  
**更新人**: 智能提醒器开发团队
