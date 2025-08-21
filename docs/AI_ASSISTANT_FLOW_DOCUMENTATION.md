# 智能提醒器 AI 助手调用逻辑完整文档

## 概述

智能提醒器的AI助手通过自然语言处理，让用户能够用日常语言创建和管理提醒。支持两种运行模式：
- **非交互模式（-i 未设置）**：单次命令执行，自动确认
- **交互模式（-i 设置）**：多轮对话，用户确认每个操作

## 核心架构

### 主要组件
1. **CLI入口**：`reminder/cli.py` - `handle_ai_command()`
2. **AI助手**：`reminder/ai_assistant.py` - `ReminderAIAssistant`
3. **对话状态**：`ConversationState` - 管理会话上下文
4. **LLM接口**：`reminder/utils.py` - `Responsor` 类

### 关键数据结构

```python
@dataclass
class ConversationState:
    session_id: str                    # 会话ID
    intent: Optional[str]              # 用户意图
    collected_params: Dict[str, Any]   # 已收集的参数
    missing_params: List[str]          # 缺失的参数
    pending_confirmation: Dict[str, Any] # 待确认的操作
    step: str                          # 当前步骤
    auto_execute: bool                 # 是否自动执行
    conversation_history: List[Dict]   # 对话历史
```

## 完整处理流程

### Phase 1: 入口处理 (`cli.py`)

#### 1.1 非交互模式 (`python main.py ai "用户输入"`)

```mermaid
graph TD
    A[用户执行命令] --> B[handle_ai_command]
    B --> C{检查-i参数}
    C -->|否| D[单次模式]
    D --> E[生成唯一session_id]
    E --> F[调用process_input with auto_execute=True]
    F --> G[输出结果并退出]
```

**代码路径**：
```python
# cli.py:2180
result = self.ai_assistant.process_input(user_input, session_id, auto_execute=True)
print(result)
```

#### 1.2 交互模式 (`python main.py ai -i`)

```mermaid
graph TD
    A[用户执行命令] --> B[handle_ai_command]
    B --> C{检查-i参数}
    C -->|是| D[交互模式]
    D --> E[_start_interactive_ai_mode]
    E --> F[生成session_id]
    F --> G[进入对话循环]
    G --> H[等待用户输入]
    H --> I[调用process_input with auto_execute=False]
    I --> J[显示AI回复]
    J --> K{用户是否退出}
    K -->|否| H
    K -->|是| L[结束对话]
```

**代码路径**：
```python
# cli.py:2212
result = self.ai_assistant.process_input(user_input, session_id)
print(f"\n🤖 助手> {result}\n")
```

### Phase 2: AI助手核心处理 (`ai_assistant.py`)

#### 2.1 process_input() - 主要入口

```mermaid
graph TD
    A[process_input] --> B[获取/创建ConversationState]
    B --> C[设置auto_execute标志]
    C --> D[增强消息上下文]
    D --> E{检查当前步骤}
    E -->|intent_detection| F[_handle_intent_detection]
    E -->|collecting_params| G[_handle_param_collection]
    E -->|awaiting_confirmation| H[_handle_confirmation]
```

**详细步骤**：

1. **会话管理**：
   ```python
   if session_id not in self.conversation_states:
       self.conversation_states[session_id] = ConversationState(session_id=session_id)
   state = self.conversation_states[session_id]
   state.auto_execute = auto_execute
   ```

2. **上下文增强**：
   ```python
   context_message = self._enhance_message_with_context(user_input)
   ```

#### 2.2 _enhance_message_with_context() - 上下文增强

**功能**：为用户输入添加时间上下文和夜猫子提醒

```mermaid
graph TD
    A[用户输入] --> B[获取当前时间信息]
    B --> C[检查夜猫子时间]
    C --> D{是否夜猫子时间+相对时间词}
    D -->|是| E[添加夜猫子警告到消息头部]
    D -->|否| F[仅添加时间信息]
    E --> G[构建完整上下文消息]
    F --> G
```

**生成的上下文格式**：
```
⚠️ 重要提醒：[夜猫子警告]

当前时间信息：
- 现在：2025年08月19日 21:22:41 (星期一)
- 今天：2025-08-19
- 明天：2025-08-20
- 下周一：2025-08-26

用户输入：[原始输入]

请特别注意上述时间提醒，在处理用户请求时务必考虑这个重要信息。
```

### Phase 3: 意图识别阶段

#### 3.1 _handle_intent_detection() - 意图识别核心

```mermaid
graph TD
    A[意图识别开始] --> B[构建消息列表]
    B --> C[添加对话历史]
    C --> D[添加当前用户消息]
    D --> E[智能工具调用判断]
    E --> F{是否包含提醒关键词+参数完整}
    F -->|是+完整| G[强制工具调用 retry=3]
    F -->|是+不完整| H[普通对话 retry=0]
    F -->|否| I[普通对话 retry=0]
    G --> J[调用LLM]
    H --> J
    I --> J
    J --> K{LLM是否返回tool_calls}
    K -->|是| L[处理工具调用]
    K -->|否| M[返回普通回复]
```

**关键逻辑**：
```python
# 智能判断是否强制工具调用
reminder_keywords = ["提醒", "提醒我", "设置", "创建", "添加", "删除", "查看", "列出", "静默", "过滤"]
has_keywords = any(keyword in context_message for keyword in reminder_keywords)
params_complete = self._check_params_completeness(context_message)
force_tool_call = has_keywords and params_complete

# 根据判断设置重试次数
retry_times = 3 if force_tool_call else 0
response = self.responsor.get_response(messages, tool_call_retry_times=retry_times)
```

**保存对话历史**：
```python
# 无论工具调用还是普通对话，都保存到历史
state.add_to_history("user", user_input)
state.add_to_history("assistant", ai_response)
```

### Phase 4: 工具调用处理

#### 4.1 _handle_tool_calls() - 工具调用分派

```mermaid
graph TD
    A[工具调用开始] --> B[遍历每个tool_call]
    B --> C{工具类型判断}
    C -->|create_reminder| D[处理创建提醒]
    C -->|create_rrule_reminder| E[处理创建重复提醒]
    C -->|manage_filter| F[处理过滤器管理]
    C -->|manage_quiet_hours| G[处理静默时段]
    C -->|ask_for_missing_info| H[处理参数缺失询问]
    C -->|get_context_info| I[获取上下文信息]
    C -->|suggest_improvements| J[提供改进建议]
    D --> K[执行工具逻辑]
    E --> K
    F --> K
    G --> K
    H --> L[更新状态为collecting_params]
    I --> K
    J --> K
    K --> M{是否需要确认}
    M -->|是| N[设置awaiting_confirmation状态]
    M -->|否/auto_execute| O[直接执行命令]
    L --> P[返回询问消息]
    N --> Q[返回确认消息]
    O --> R[返回执行结果]
```

#### 4.2 ask_for_missing_info 特殊处理

**参数收集流程**：
```python
# 更新状态
state.step = "collecting_params"
state.missing_params = function_args.get("missing_params", [])

# 返回询问消息
return f"📝 {function_args['question']}"
```

### Phase 5: 参数收集阶段

#### 5.1 _handle_param_collection() - 参数补充

```mermaid
graph TD
    A[参数收集开始] --> B[构建上下文消息]
    B --> C[包含已收集参数]
    C --> D[包含缺失参数列表]
    D --> E[重置状态为intent_detection]
    E --> F[重新调用_handle_intent_detection]
    F --> G[LLM重新分析完整上下文]
```

**关键实现**：
```python
context_info = []
if state.collected_params:
    context_info.append(f"已收集的信息：{state.collected_params}")
if state.missing_params:
    context_info.append(f"还需要的信息：{', '.join(state.missing_params)}")

context_message = f"""用户补充信息：{user_input}

上下文：{' | '.join(context_info) if context_info else '初次收集参数'}

请分析用户提供的信息，如果信息完整则创建提醒，如果仍有缺失则继续询问。"""

# 重置状态让LLM重新分析
state.step = "intent_detection"
return self._handle_intent_detection(context_message, state)
```

### Phase 6: 确认阶段

#### 6.1 _handle_confirmation() - 用户确认处理

```mermaid
graph TD
    A[确认阶段开始] --> B{用户输入判断}
    B -->|确认关键词| C[执行待确认操作]
    B -->|取消关键词| D[取消操作]
    B -->|修改请求| E[参数修改处理]
    C --> F[调用CLI执行命令]
    F --> G[返回执行结果]
    D --> H[清理会话状态]
    H --> I[返回取消消息]
    E --> J[_handle_parameter_modification]
    J --> K[生成新的确认消息]
```

**确认关键词判断**：
```python
confirm_words = ["确认", "是", "是的", "执行", "ok", "好的", "行", "可以"]
cancel_words = ["取消", "否", "不", "不要", "算了", "cancel", "no"]

if any(word in user_input.lower() for word in confirm_words):
    return self._execute_pending_operation(state)
elif any(word in user_input.lower() for word in cancel_words):
    return self._cancel_operation(state)
else:
    return self._handle_parameter_modification(user_input, state)
```

#### 6.2 _handle_parameter_modification() - 参数修改

**关键改进**：保持完整的原始上下文

```mermaid
graph TD
    A[参数修改请求] --> B[构建修改上下文]
    B --> C[包含原始完整参数]
    C --> D[包含当前显示参数]
    D --> E[包含用户修改请求]
    E --> F[调用LLM重新生成]
    F --> G[更新pending_confirmation]
    G --> H[返回新的确认消息]
```

**实现细节**：
```python
# 获取原始完整参数和当前显示参数
original_params = state.pending_confirmation.get('original_params', {})
current_details = state.pending_confirmation.get('description', '')

modification_context = f"""用户请求修改参数：{user_input}

原始完整参数：{json.dumps(original_params, ensure_ascii=False, indent=2)}

当前显示的参数详情：
{current_details}

请根据用户的修改请求，调整相应参数并生成新的操作。注意保持其他未提及的参数不变。"""
```

### Phase 7: 命令执行

#### 7.1 _execute_pending_operation() - 执行CLI命令

```mermaid
graph TD
    A[执行操作] --> B[获取待执行命令]
    B --> C[调用CLI相应方法]
    C --> D{执行是否成功}
    D -->|成功| E[清理会话状态]
    D -->|失败| F[保持状态,返回错误]
    E --> G[返回成功消息]
    F --> H[返回错误消息]
```

**实现机制**：
```python
pending_operation = state.pending_confirmation
command_type = pending_operation['command_type']
params = pending_operation['params']

if command_type == 'create_reminder':
    result = self.cli.handle_reminder_create(params)
elif command_type == 'create_rrule_reminder':
    result = self.cli.handle_rrule_create(params)
# ... 其他命令类型
```

## 模式差异详解

### 非交互模式 (auto_execute=True)

**特点**：
- 单次处理，不等待用户确认
- 参数不足时会询问，但用户需要重新输入完整命令
- 适合脚本调用和快速操作

**流程差异**：
```python
# 工具调用时自动设置确认为False
if state.auto_execute:
    function_args['confirmation'] = False

# 跳过确认直接执行
if not function_args.get('confirmation', True):
    return self._execute_pending_operation(state)
```

### 交互模式 (auto_execute=False)

**特点**：
- 多轮对话支持
- 参数缺失时可以逐步收集
- 操作前必须用户确认
- 支持参数修改
- 完整的会话状态管理

**流程差异**：
```python
# 保持确认机制
state.step = "awaiting_confirmation" 
state.pending_confirmation = {
    'command_type': function_name,
    'params': function_args,
    'description': description,
    'original_params': function_args.copy()
}
```

## 错误处理机制

### 异常处理层级

1. **CLI层异常**：
   ```python
   try:
       result = self.ai_assistant.process_input(user_input, session_id)
   except Exception as e:
       print(f"❌ AI助手执行失败: {e}")
   ```

2. **AI助手层异常**：
   ```python
   try:
       # 处理逻辑
   except Exception as e:
       logger.error(f"处理用户输入时发生错误: {e}")
       self._cleanup_conversation(session_id)
       return f"处理请求时发生错误：{str(e)}，请重新开始"
   ```

3. **LLM调用异常**：
   ```python
   # utils.py 中的重试机制
   for i in range(effective_tool_retries + 1):
       # 尝试调用LLM
       if not tool_calls:
           logger.warning(f"未检测到工具调用，第{i + 1}次工具重试开始")
           continue
   ```

### 状态清理

```python
def _cleanup_conversation(self, session_id: str):
    """清理对话状态"""
    if session_id in self.conversation_states:
        del self.conversation_states[session_id]
```

## 配置与扩展

### AI助手配置 (config.yaml)

```yaml
ai_assistant:
  model_cfg_key: "kimi"
  night_owl_reminder:
    enabled: true
    start_hour: 0
    end_hour: 4
    trigger_words: ["明天", "后天", "明日", "tomorrow"]
  smart_suggestions:
    enabled: true
```

### 工具定义 (toolsCfg.json)

每个工具的定义包含：
- `name`: 工具名称
- `description`: 工具功能描述
- `parameters`: 参数schema定义
- `required`: 必需参数列表

### 扩展新工具

1. **在toolsCfg.json中定义新工具**
2. **在_handle_tool_calls中添加处理逻辑**
3. **实现对应的CLI方法**

## 调试与日志

### 重要日志点

1. **夜猫子检测**：
   ```python
   logger.info(f"熬夜检测: enabled={enabled}, hour={current_hour}")
   ```

2. **工具调用判断**：
   ```python
   logger.info(f"工具调用分析: 强制={force_tool_call}, 不完整={not params_complete}")
   ```

3. **对话状态转换**：
   ```python
   logger.info(f"状态转换: {old_step} -> {new_step}")
   ```

4. **LLM响应**：
   ```python
   logger.debug(f"LLM响应: {response}")
   ```

### 调试建议

1. **启用详细日志**：设置日志级别为DEBUG
2. **跟踪会话状态**：观察ConversationState的变化
3. **检查工具调用**：确认LLM是否正确调用工具
4. **验证参数传递**：检查参数在各阶段的传递是否正确

## 最佳实践

### 用户体验优化

1. **明确的询问**：参数不足时提供具体的询问和示例
2. **智能建议**：基于内容分析提供合理的默认值
3. **错误恢复**：提供友好的错误信息和重试机制
4. **状态保持**：在交互模式下保持完整的对话上下文

### 开发指南

1. **工具设计**：每个工具应该功能单一，参数明确
2. **错误处理**：提供详细的错误信息和恢复建议
3. **状态管理**：正确处理会话状态的创建、更新和清理
4. **性能考虑**：避免过长的对话历史，定期清理状态

这份文档详细描述了智能提醒器AI助手的完整调用逻辑，涵盖了从用户输入到命令执行的每个环节，为后续的开发和维护提供了全面的参考。
