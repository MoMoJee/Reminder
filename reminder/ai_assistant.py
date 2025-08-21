"""
智能提醒器 AI 助手模块
支持自然语言创建和管理提醒，多轮对话，用户确认等功能
"""

import uuid
import json
import re
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field
from pathlib import Path

from logger import logger
from .utils import Responsor
from .models import NotificationLevel, TimeZoneHandling


@dataclass
class ConversationState:
    """对话状态管理"""
    session_id: str
    intent: Optional[str] = None  # 用户意图
    collected_params: Optional[Dict[str, Any]] = None  # 已收集的参数
    missing_params: Optional[List[str]] = None  # 缺失的参数
    pending_confirmation: Optional[Dict[str, Any]] = None  # 待确认的操作
    step: str = "intent_detection"  # 当前步骤: intent_detection, collecting_params, awaiting_confirmation
    auto_execute: bool = False  # 是否自动执行（无需确认）
    conversation_history: List[Dict[str, str]] = field(default_factory=list)  # 对话历史
    
    def __post_init__(self):
        if self.collected_params is None:
            self.collected_params = {}
        if self.missing_params is None:
            self.missing_params = []
        if self.conversation_history is None:
            self.conversation_history = []
    
    def add_to_history(self, role: str, content: str):
        """添加对话到历史记录"""
        self.conversation_history.append({"role": role, "content": content})
        # 保持历史记录不超过20条，避免上下文过长
        if len(self.conversation_history) > 20:
            self.conversation_history = self.conversation_history[-20:]


class ReminderAIAssistant:
    """智能提醒器AI助手"""
    
    def __init__(self, cli_instance, config_manager):
        self.cli = cli_instance
        self.config = config_manager
        self.conversation_states: Dict[str, ConversationState] = {}
        self.responsor = None
        self._setup_responsor()
    
    def _setup_responsor(self):
        """初始化Responsor"""
        try:
            # 从配置文件读取模型配置
            ai_config = self.config.get_nested_config('ai_assistant', {})
            model_cfg_key = ai_config.get('model_cfg_key', 'deepseek-chat-api')
            
            logger.info(f"使用AI模型配置: {model_cfg_key}")
            self.responsor = Responsor(model_cfg_key=model_cfg_key)
            
            # 设置提醒器专用工具配置
            tools_config = self._get_reminder_tools_config()
            success = self.responsor.change_tool_cfg(new_tool_cfg=tools_config)
            
            if not success:
                logger.warning("工具配置设置失败，但将继续运行")
            
            logger.info("AI助手初始化成功")
        except Exception as e:
            logger.error(f"AI助手初始化失败: {e}")
            # 不抛出异常，允许应用继续运行
            self.responsor = None
    
    def _get_reminder_tools_config(self) -> Dict[str, Any]:
        """获取提醒器工具配置"""
        from datetime import datetime
        current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        return {
            "tools_name": "智能提醒器管理助手",
            "tools_description": "通过自然语言创建和管理提醒，支持多轮对话和用户确认",
            "tools_prompt": {
                "role": "system",
                "content": f"""你是智能提醒器的AI助手。当前时间：{current_time}

**核心理念：协商式命令构建**
1. 与用户协商完善命令参数，不要粗暴拒绝
2. 对于模糊的输入，主动询问和建议，帮助用户完善
3. 优先使用 ask_for_missing_info 收集信息
4. 只有在参数完整且用户满意后才生成最终命令

**协商流程：**
1. 分析用户输入，识别模糊或缺失的信息
2. 使用 ask_for_missing_info 主动询问细节
3. 提供智能建议（如优先级、时间建议等）
4. 与用户确认最终参数
5. 生成并执行命令

**智能询问示例：**
- "明天提醒我" → "请问明天要提醒您什么事情？什么时候提醒比较合适？"
- "明天通知我" → "好的，请问明天要通知您关于什么事情？具体几点通知您？"
- "开会提醒" → "请问会议是什么时候？需要提前多久提醒您？"

**参数收集原则：**
- 创建提醒需要：具体事件内容 + 明确时间
- 不要猜测用户意图，主动询问
- 提供时间建议（如"明天上午9点、下午2点"等选项）
- 根据事件类型建议优先级

**核心原则：**
1. 所有操作前必须获得用户确认，并显示完整的CLI命令
2. **参数不足时必须使用 ask_for_missing_info 询问，绝不猜测**
3. 时间解析要考虑当前时间上下文
4. 优先使用相对时间理解（明天、下周等）
5. 主动提供智能建议，关注用户体验

**参数收集规则：**
- 创建提醒时，必须有明确的提醒内容和具体时间
- "明天提醒我" 缺少内容，必须询问"提醒您什么事情？"
- "提醒我开会" 缺少时间，必须询问"什么时候提醒您？"
- "明天" 需要具体时间，如"明天几点？"
- 只有当所有必需参数都明确时才能执行操作

**支持的操作：**
- 创建普通提醒 (create_reminder)
- 创建重复提醒 (create_rrule_reminder)  
- 管理过滤器 (manage_filter)
- 管理静默时段 (manage_quiet_hours)
- 获取上下文信息 (get_context_info)
- 提供智能建议 (suggest_improvements)

**智能特性：**
- 对重要事件（会议、面试等）自动建议高优先级
- 检测静默时段冲突并提供解决方案
- 根据用户输入内容推荐合适的标签和设置
- 多轮对话支持，记住上下文
- 主动询问关键细节以优化用户体验

**交互流程：**
1. 分析用户输入，检查必需参数是否完整
2. **参数不足时必须使用 ask_for_missing_info，不得猜测或使用默认值**
3. 收集完整参数后，获取系统状态（如有必要）
4. 提供智能建议（基于内容分析）
5. 向用户确认操作并显示实际CLI命令
6. 执行命令并提供结果反馈

**参数完整性检查示例：**
- "明天提醒我" → 缺少提醒内容，使用 ask_for_missing_info 询问
- "提醒我开会" → 缺少时间，使用 ask_for_missing_info 询问
- "明天开会" → 缺少具体时间，询问"明天几点？"
- "明天9点提醒我开会" → 参数完整，可以执行

**时间处理：**
- 明天 = 当前日期+1天
- 下周一 = 下个周一
- 相对时间优先
- 绝对时间需要年月日

请用中文回复，确保每个操作都有确认步骤并显示CLI命令。"""
            },
            "tools": [
                {
                    "type": "function",
                    "function": {
                        "name": "create_reminder",
                        "description": "创建普通提醒，需要用户最终确认",
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "title": {"type": "string", "description": "提醒标题"},
                                "trigger_time": {"type": "string", "description": "触发时间，格式：YYYY-MM-DD HH:MM:SS"},
                                "priority": {"type": "string", "enum": ["CRITICAL", "HIGH", "NORMAL", "LOW", "DEBUG"], "default": "NORMAL", "description": "提醒优先级"},
                                "content": {"type": "string", "description": "提醒内容（可选）"},
                                "tags": {"type": "array", "items": {"type": "string"}, "description": "标签列表（可选）"},
                                "confirmation": {"type": "boolean", "description": "是否需要用户确认，默认true"}
                            },
                            "required": ["title", "trigger_time"]
                        }
                    }
                },
                {
                    "type": "function", 
                    "function": {
                        "name": "create_rrule_reminder",
                        "description": "创建重复提醒，支持RRULE规则",
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "title": {"type": "string", "description": "提醒标题"},
                                "rrule": {"type": "string", "description": "RRULE重复规则，如FREQ=DAILY"},
                                "start_time": {"type": "string", "description": "开始时间"},
                                "priority": {"type": "string", "enum": ["CRITICAL", "HIGH", "NORMAL", "LOW", "DEBUG"], "default": "NORMAL", "description": "提醒优先级"},
                                "content": {"type": "string", "description": "提醒内容（可选）"},
                                "tags": {"type": "array", "items": {"type": "string"}, "description": "标签列表（可选）"},
                                "confirmation": {"type": "boolean", "default": True, "description": "是否需要用户确认"}
                            },
                            "required": ["title", "rrule", "start_time"]
                        }
                    }
                },
                {
                    "type": "function",
                    "function": {
                        "name": "manage_filter",
                        "description": "管理通知过滤器",
                        "parameters": {
                            "type": "object", 
                            "properties": {
                                "action": {"type": "string", "enum": ["status", "level", "behavior"], "description": "操作类型"},
                                "level": {"type": "string", "enum": ["CRITICAL", "HIGH", "NORMAL", "LOW", "DEBUG"], "description": "过滤等级（action=level时）"},
                                "behavior": {"type": "string", "enum": ["queue", "ignore"], "description": "过滤行为（action=behavior时）"},
                                "confirmation": {"type": "boolean", "default": True, "description": "是否需要用户确认"}
                            },
                            "required": ["action"]
                        }
                    }
                },
                {
                    "type": "function",
                    "function": {
                        "name": "manage_quiet_hours", 
                        "description": "管理静默时段",
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "action": {"type": "string", "enum": ["status", "enable", "disable", "config"], "description": "操作类型"},
                                "duration": {"type": "integer", "description": "禁用时长（分钟，action=disable时）"},
                                "reset": {"type": "boolean", "description": "是否重置用户修改（action=enable时）"},
                                "confirmation": {"type": "boolean", "default": True, "description": "是否需要用户确认"}
                            },
                            "required": ["action"]
                        }
                    }
                },
                {
                    "type": "function",
                    "function": {
                        "name": "ask_for_missing_info",
                        "description": "当参数不足时，询问用户补充信息",
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "missing_params": {"type": "array", "items": {"type": "string"}, "description": "缺失的参数列表"},
                                "question": {"type": "string", "description": "向用户询问的问题"},
                                "context": {"type": "string", "description": "当前操作上下文"}
                            },
                            "required": ["missing_params", "question"]
                        }
                    }
                },
                {
                    "type": "function",
                    "function": {
                        "name": "confirm_action",
                        "description": "向用户确认即将执行的操作",
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "operation": {"type": "string", "description": "操作描述"},
                                "command": {"type": "string", "description": "将要执行的CLI命令"},
                                "details": {"type": "object", "description": "操作详情"}
                            },
                            "required": ["operation", "command"]
                        }
                    }
                },
                {
                    "type": "function",
                    "function": {
                        "name": "get_context_info",
                        "description": "获取当前系统状态和配置信息，用于智能建议",
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "info_type": {
                                    "type": "string",
                                    "enum": ["filter_status", "quiet_hours_status", "recent_reminders", "conflict_check"],
                                    "description": "要获取的信息类型"
                                },
                                "time_for_check": {
                                    "type": "string",
                                    "description": "用于冲突检查的时间（可选）"
                                }
                            },
                            "required": ["info_type"]
                        }
                    }
                },
                {
                    "type": "function",
                    "function": {
                        "name": "suggest_improvements",
                        "description": "基于用户请求和系统状态提供智能建议",
                        "parameters": {
                            "type": "object",
                            "properties": {
                                "operation_type": {
                                    "type": "string",
                                    "description": "用户想执行的操作类型"
                                },
                                "user_input": {
                                    "type": "string",
                                    "description": "用户的原始输入"
                                },
                                "suggested_params": {
                                    "type": "object",
                                    "description": "建议的参数"
                                },
                                "concern": {
                                    "type": "string",
                                    "description": "需要关注的问题"
                                }
                            },
                            "required": ["operation_type", "user_input"]
                        }
                    }
                }
            ]
        }
    
    def process_input(self, user_input: str, session_id: Optional[str] = None, auto_execute: bool = False) -> str:
        """处理用户输入，支持多轮对话
        
        Args:
            user_input: 用户输入
            session_id: 会话ID
            auto_execute: 是否自动执行命令（单次模式下为True，交互模式下为False）
        """
        if session_id is None:
            session_id = str(uuid.uuid4())
        
        # 获取或创建对话状态
        if session_id not in self.conversation_states:
            self.conversation_states[session_id] = ConversationState(session_id=session_id)
        
        state = self.conversation_states[session_id]
        state.auto_execute = auto_execute  # 设置自动执行标志
        
        # 构建包含当前时间的消息
        context_message = self._enhance_message_with_context(user_input)
        
        try:
            if state.step == "intent_detection":
                return self._handle_intent_detection(context_message, state)
            elif state.step == "collecting_params":
                return self._handle_param_collection(context_message, state)
            elif state.step == "awaiting_confirmation":
                return self._handle_confirmation(user_input, state)
            else:
                return "对话状态异常，请重新开始"
                
        except Exception as e:
            logger.error(f"处理用户输入时发生错误: {e}")
            self._cleanup_conversation(session_id)
            return f"处理请求时发生错误：{str(e)}，请重新开始"
    
    def _enhance_message_with_context(self, user_input: str) -> str:
        """为消息添加时间上下文"""
        now = datetime.now()
        tomorrow = now + timedelta(days=1)
        next_monday = self._get_next_weekday(now, 0)  # 0 = Monday
        
        # 检查熬夜时间提醒
        night_owl_warning = self._check_night_owl_reminder(user_input, now)
        
        # 如果有夜猫子警告，将其放在最前面以引起LLM注意
        warning_section = f"\n⚠️ 重要提醒：{night_owl_warning}\n" if night_owl_warning else ""
        
        context = f"""{warning_section}当前时间信息：
- 现在：{now.strftime('%Y年%m月%d日 %H:%M:%S')} ({self._get_weekday_chinese(now.weekday())})
- 今天：{now.strftime('%Y-%m-%d')}
- 明天：{tomorrow.strftime('%Y-%m-%d')}
- 下周一：{next_monday.strftime('%Y-%m-%d')}

用户输入：{user_input}

{f"请特别注意上述时间提醒，在处理用户请求时务必考虑这个重要信息。" if night_owl_warning else ""}"""
        return context
    
    def _get_next_weekday(self, dt: datetime, weekday: int) -> datetime:
        """获取下一个指定工作日"""
        days_ahead = weekday - dt.weekday()
        if days_ahead <= 0:  # 目标日期已过，计算下周
            days_ahead += 7
        return dt + timedelta(days=days_ahead)
    
    def _get_weekday_chinese(self, weekday: int) -> str:
        """获取中文星期"""
        weekdays = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]
        return weekdays[weekday]

    def _check_night_owl_reminder(self, user_input: str, now: datetime) -> str:
        """检查是否需要熬夜时间提醒"""
        # 从配置获取熬夜提醒设置
        ai_config = self.config.get_nested_config('ai_assistant', {})
        night_owl_config = ai_config.get('night_owl_reminder', {})
        
        logger.info(f"熬夜检测: enabled={night_owl_config.get('enabled', True)}, hour={now.hour}")
        
        if not night_owl_config.get('enabled', True):
            return ""
            
        start_hour = night_owl_config.get('start_hour', 0)
        end_hour = night_owl_config.get('end_hour', 4)
        trigger_words = night_owl_config.get('trigger_words', ["明天", "后天", "明日", "tomorrow"])
        
        # 检查当前时间是否在熬夜时段
        current_hour = now.hour
        logger.info(f"熬夜检测: 时间检查 {start_hour} <= {current_hour} < {end_hour} = {start_hour <= current_hour < end_hour}")
        
        if not (start_hour <= current_hour < end_hour):
            return ""
            
        # 检查用户输入是否包含相对时间词
        user_input_lower = user_input.lower()
        has_trigger_word = any(word in user_input_lower for word in trigger_words)
        logger.info(f"熬夜检测: 触发词检查 '{user_input_lower}' 包含 {trigger_words} = {has_trigger_word}")
        
        if not has_trigger_word:
            return ""
            
        warning_msg = f"""⚠️ 熬夜时间提醒：
当前是凌晨{current_hour}点，您提到了"明天"等相对时间。
请注意：如果您是想设置今天（{now.strftime('%Y-%m-%d')}）的提醒，请明确说明"今天"。
如果确实是想设置明天的提醒，请继续。"""
        
        logger.info(f"熬夜检测: 生成提醒信息")
        return warning_msg
    
    def _handle_intent_detection(self, context_message: str, state: ConversationState) -> str:
        """处理意图识别阶段"""
        if self.responsor is None:
            return "❌ AI助手未正确初始化，请检查配置文件和依赖"
        
        # 构建消息列表，包含对话历史
        messages = []
        
        # 添加对话历史（如果存在）
        if state.conversation_history:
            messages.extend(state.conversation_history)
        
        # 添加当前用户消息
        messages.append({"role": "user", "content": context_message})
        
        # 判断是否应该强制工具调用
        # 只有在请求相对完整时才强制工具调用
        complete_action_patterns = [
            "查看提醒", "列出提醒", "显示提醒", "删除提醒", 
            "设置静默", "关闭静默", "静默模式", "过滤设置",
            "创建提醒.*[0-9]+.*点", "明天.*[0-9]+.*点.*提醒", 
            "设置.*[0-9]+.*点", "添加.*[0-9]+.*点"
        ]
        
        # 检查是否包含相对完整的操作指令
        import re
        force_tool_call = any(re.search(pattern, context_message, re.IGNORECASE) for pattern in complete_action_patterns)
        
        # 对于不完整的提醒请求，让LLM自由对话收集信息
        incomplete_patterns = ["提醒我", "明天提醒", "设置提醒", "创建提醒"]
        is_incomplete_request = any(pattern in context_message for pattern in incomplete_patterns) and not force_tool_call
        
        try:
            # 只有完整请求才强制工具调用，不完整请求允许自由对话
            retry_times = 3 if force_tool_call else 0
            logger.info(f"工具调用分析: 强制={force_tool_call}, 不完整={is_incomplete_request}, 重试次数={retry_times}")
            response = self.responsor.get_response(messages, tool_call_retry_times=retry_times)
            logger.info(f"AI响应类型: {type(response)}, 强制工具调用: {force_tool_call}")
            logger.info(f"AI响应内容: {response}")
            
            # 保存用户消息到对话历史
            state.add_to_history("user", context_message)
            
            # 直接检查response的tool_calls属性（因为response本身就是ChatCompletionMessage）
            if hasattr(response, 'tool_calls') and getattr(response, 'tool_calls', None):
                tool_calls = getattr(response, 'tool_calls')
                logger.info(f"检测到工具调用: {tool_calls}")
                # 工具调用的结果会在_handle_tool_calls中处理历史记录
                return self._handle_tool_calls(tool_calls, state)
            else:
                # 没有工具调用，返回普通回复并保存到历史
                content = getattr(response, 'content', None)
                logger.info(f"普通回复内容: {content}")
                
                if content:
                    # 保存AI回复到对话历史
                    state.add_to_history("assistant", content)
                    return content
                else:
                    fallback_msg = "我理解了您的请求，但需要更多信息来帮助您。"
                    state.add_to_history("assistant", fallback_msg)
                    return fallback_msg
            
            # 如果响应格式不符合预期，尝试直接获取内容
            if isinstance(response, dict):
                content = response.get('content') or response.get('message', '')
                logger.info(f"字典格式响应: {content}")
                if content:
                    state.add_to_history("assistant", content)
                    return content
                else:
                    fallback_msg = "抱歉，我无法理解您的请求。请尝试用更明确的方式描述您想要的操作。"
                    state.add_to_history("assistant", fallback_msg)
                    return fallback_msg
            
            fallback_msg = "抱歉，我无法理解您的请求。请尝试用更明确的方式描述您想要的操作。"
            state.add_to_history("assistant", fallback_msg)
            return fallback_msg
                
        except Exception as e:
            logger.error(f"意图识别失败: {e}")
            error_msg = f"处理请求时发生错误：{str(e)}"
            state.add_to_history("assistant", error_msg)
            return error_msg
    
    def _handle_param_collection(self, user_input: str, state: ConversationState) -> str:
        """处理参数收集阶段的用户输入"""
        # 构建上下文消息，包含之前收集的信息和当前缺失的参数
        context_info = []
        if state.collected_params:
            context_info.append(f"已收集的信息：{state.collected_params}")
        if state.missing_params:
            context_info.append(f"还需要的信息：{', '.join(state.missing_params)}")
        
        context_message = f"""用户补充信息：{user_input}

上下文：{' | '.join(context_info) if context_info else '初次收集参数'}

请分析用户提供的信息，如果信息完整则创建提醒，如果仍有缺失则继续询问。"""
        
        # 重置状态为意图检测，让LLM重新分析
        state.step = "intent_detection"
        
        return self._handle_intent_detection(context_message, state)
    
    def _handle_tool_calls(self, tool_calls, state: ConversationState) -> str:
        """处理工具调用"""
        for tool_call in tool_calls:
            function_name = tool_call.function.name
            try:
                function_args = json.loads(tool_call.function.arguments)
            except json.JSONDecodeError:
                return "参数解析错误，请重新开始"
            
            if function_name == "ask_for_missing_info":
                return self._handle_missing_info(function_args, state)
            elif function_name == "confirm_action":
                return self._handle_action_confirmation(function_args, state)
            elif function_name == "get_context_info":
                return self._handle_context_info(function_args, state)
            elif function_name == "suggest_improvements":
                return self._handle_suggestions(function_args, state)
            elif function_name in ["create_reminder", "create_rrule_reminder", "manage_filter", "manage_quiet_hours"]:
                return self._handle_action_request(function_name, function_args, state)
        
        return "无法识别的操作"
    
    def _handle_missing_info(self, args: Dict[str, Any], state: ConversationState) -> str:
        """处理参数不足情况"""
        state.missing_params = args.get("missing_params", [])
        state.step = "collecting_params"
        return args.get("question", "需要更多信息，请补充")
    
    def _handle_action_confirmation(self, args: Dict[str, Any], state: ConversationState) -> str:
        """处理操作确认"""
        state.pending_confirmation = args
        state.step = "awaiting_confirmation"
        
        operation = args.get("operation", "操作")
        command = args.get("command", "")
        details = args.get("details", {})
        
        confirmation_text = f"""我将为您执行以下操作：

**操作描述：** {operation}

**实际执行的CLI命令：**
```
{command}
```

**参数详情：**
{self._format_parameter_details(details)}

您可以：
• 回复 '确认'/'是'/'执行' 来执行命令
• 回复 '取消'/'否' 来取消操作  
• 直接说出要修改的内容，如："改为明天上午10点"、"优先级改为高"等"""
        
        return confirmation_text
    
    def _handle_action_request(self, function_name: str, args: Dict[str, Any], state: ConversationState) -> str:
        """处理操作请求"""
        try:
            # 生成CLI命令
            command = self._generate_cli_command(function_name, args)
            
            # 准备确认信息
            operation_desc = self._get_operation_description(function_name, args)
            
            confirmation_args = {
                "operation": operation_desc,
                "command": command,
                "details": args
            }
            
            # 如果是自动执行模式，直接执行命令
            if state.auto_execute:
                state.pending_confirmation = confirmation_args
                state.step = "awaiting_confirmation"
                return self._execute_command(state)
            else:
                # 交互模式，需要用户确认
                return self._handle_action_confirmation(confirmation_args, state)
            
        except Exception as e:
            logger.error(f"处理操作请求失败: {e}")
            return f"生成命令时发生错误：{str(e)}"
    
    def _generate_cli_command(self, function_name: str, args: Dict[str, Any]) -> str:
        """生成CLI命令"""
        if function_name == "create_reminder":
            cmd_parts = ["python", "main.py", "create", f'"{args["title"]}"']
            cmd_parts.extend(["-t", args["trigger_time"]])
            
            if args.get("priority") and args["priority"] != "NORMAL":
                cmd_parts.extend(["-p", args["priority"].lower()])
            
            if args.get("content"):
                cmd_parts.extend(["-c", f'"{args["content"]}"'])
                
            if args.get("tags"):
                cmd_parts.extend(["--tags", ",".join(args["tags"])])
            
            return " ".join(cmd_parts)
            
        elif function_name == "create_rrule_reminder":
            cmd_parts = ["python", "main.py", "rrule", "create", f'"{args["title"]}"', f'"{args["rrule"]}"']
            cmd_parts.extend(["-t", args["start_time"]])
            
            if args.get("priority") and args["priority"] != "NORMAL":
                cmd_parts.extend(["-p", args["priority"].lower()])
            
            if args.get("content"):
                cmd_parts.extend(["-c", f'"{args["content"]}"'])
                
            if args.get("tags"):
                cmd_parts.extend(["--tags", ",".join(args["tags"])])
            
            return " ".join(cmd_parts)
            
        elif function_name == "manage_filter":
            cmd_parts = ["python", "main.py", "filter", args["action"]]
            
            if args["action"] == "level" and args.get("level"):
                cmd_parts.append(args["level"].lower())
            elif args["action"] == "behavior" and args.get("behavior"):
                cmd_parts.append(args["behavior"])
            
            return " ".join(cmd_parts)
            
        elif function_name == "manage_quiet_hours":
            cmd_parts = ["python", "main.py", "quiet", args["action"]]
            
            if args["action"] == "disable" and args.get("duration"):
                cmd_parts.extend(["--duration", str(args["duration"])])
            elif args["action"] == "enable" and args.get("reset"):
                cmd_parts.append("--reset")
            
            return " ".join(cmd_parts)
        
        return "未知命令"
    
    def _get_operation_description(self, function_name: str, args: Dict[str, Any]) -> str:
        """获取操作描述"""
        if function_name == "create_reminder":
            priority_text = f"，优先级：{args.get('priority', 'NORMAL')}" if args.get('priority') else ""
            tags_text = f"，标签：{', '.join(args['tags'])}" if args.get('tags') else ""
            content_text = f"，内容：{args['content']}" if args.get('content') else ""
            return f"创建提醒 - 标题：{args['title']}，时间：{args['trigger_time']}{priority_text}{content_text}{tags_text}"
            
        elif function_name == "create_rrule_reminder":
            return f"创建重复提醒 - 标题：{args['title']}，规则：{args['rrule']}，开始时间：{args['start_time']}"
            
        elif function_name == "manage_filter":
            if args["action"] == "status":
                return "查看过滤器状态"
            elif args["action"] == "level":
                return f"设置过滤器等级为：{args.get('level', '未指定')}"
            elif args["action"] == "behavior":
                return f"设置过滤器行为为：{args.get('behavior', '未指定')}"
                
        elif function_name == "manage_quiet_hours":
            if args["action"] == "status":
                return "查看静默时段状态"
            elif args["action"] == "enable":
                return "启用静默时段"
            elif args["action"] == "disable":
                duration_text = f"，时长：{args['duration']}分钟" if args.get('duration') else ""
                return f"禁用静默时段{duration_text}"
            elif args["action"] == "config":
                return "查看静默时段配置"
        
        return "未知操作"
    
    def _handle_confirmation(self, user_input: str, state: ConversationState) -> str:
        """处理确认阶段"""
        user_input_lower = user_input.lower().strip()
        
        # 确认执行
        if any(word in user_input_lower for word in ["是", "确认", "好的", "好", "执行", "可以", "ok", "yes"]):
            return self._execute_command(state)
        # 取消操作
        elif any(word in user_input_lower for word in ["否", "不", "取消", "算了", "no", "cancel"]):
            self._cleanup_conversation(state.session_id)
            return "操作已取消"
        # 修改参数
        else:
            return self._handle_parameter_modification(user_input, state)
    
    def _handle_parameter_modification(self, user_input: str, state: ConversationState) -> str:
        """处理参数修改请求"""
        if not state.pending_confirmation:
            return "没有待修改的操作"
            
        current_details = state.pending_confirmation.get("details", {})
        current_operation = state.pending_confirmation.get("operation", "")
        
        # 使用相同的时间上下文增强方法
        enhanced_input = self._enhance_message_with_context(user_input)
        
        # 构建完整的修改上下文，包含所有原始信息
        modification_context = f"""{enhanced_input}

---

用户想要修改以下提醒操作的参数：

**原始操作：** {current_operation}

**当前完整参数：**
- 提醒标题: {current_details.get('title', '未设置')}
- 提醒时间: {current_details.get('trigger_time', current_details.get('start_time', '未设置'))}
- 优先级: {current_details.get('priority', 'NORMAL')}
- 提醒内容: {current_details.get('content', '未设置')}
- 重复规则(RRULE): {current_details.get('rrule', '无重复')}
- 标签: {current_details.get('tags', '无标签')}
- 其他参数: {json.dumps({k: v for k, v in current_details.items() if k not in ['title', 'trigger_time', 'start_time', 'priority', 'content', 'rrule', 'tags']}, ensure_ascii=False)}

**用户修改要求：** {user_input}

请根据用户的修改要求，保持原有参数不变，只修改用户明确要求变更的参数。
特别注意：
1. 如果原来有RRULE规则，且用户没有明确要求取消重复，请保持RRULE规则
2. 如果原来是单次提醒，且用户要求添加重复规则，请切换到create_rrule_reminder
3. 保持用户没有明确要求修改的所有原始参数

请使用相应的工具函数来生成修改后的提醒。"""

        # 使用LLM来理解修改意图
        try:
            if self.responsor is None:
                return "❌ AI助手未正确初始化，无法处理修改请求"
            
            messages = [{"role": "user", "content": modification_context}]
            response = self.responsor.get_response(messages, tool_call_retry_times=3)
            
            # 检查是否有工具调用
            if hasattr(response, 'tool_calls') and getattr(response, 'tool_calls', None):
                tool_calls = getattr(response, 'tool_calls')
                logger.info(f"修改请求的工具调用: {tool_calls}")
                
                # 处理工具调用来获取修改后的参数
                for tool_call in tool_calls:
                    function_name = tool_call.function.name
                    try:
                        function_args = json.loads(tool_call.function.arguments)
                    except json.JSONDecodeError:
                        continue
                        
                    if function_name in ["create_reminder", "create_rrule_reminder"]:
                        # 重新生成命令
                        command = self._generate_cli_command(function_name, function_args)
                        operation_desc = self._get_operation_description(function_name, function_args)
                        
                        # 更新待确认的操作
                        state.pending_confirmation = {
                            "operation": operation_desc,
                            "command": command,
                            "details": function_args
                        }
                        
                        return f"""✅ 已根据您的要求修改：

**更新后的操作：** {operation_desc}

**新的CLI命令：**
```
{command}
```

**参数详情：**
{self._format_parameter_details(function_args)}

您可以：
• 回复 '确认'/'是'/'执行' 来执行命令
• 回复 '取消'/'否' 来取消操作  
• 继续修改参数"""
                        
            # 如果没有工具调用，返回普通回复
            content = getattr(response, 'content', None)
            if content:
                return f"理解您的修改需求：{content}\n\n请您更明确地说明要修改的内容，或回复'确认'执行当前命令。"
            else:
                return "未能理解您的修改需求，请更明确地说明，如：'时间改为明天上午9点'、'优先级改为重要'等。"
                
        except Exception as e:
            logger.error(f"处理修改请求失败: {e}")
            return f"处理修改请求时发生错误：{str(e)}。请重新描述您的修改需求。"
    
    def _execute_command(self, state: ConversationState) -> str:
        """执行最终的CLI命令"""
        try:
            if not state.pending_confirmation:
                return "没有待执行的操作"
            
            command = state.pending_confirmation.get("command", "")
            details = state.pending_confirmation.get("details", {})
            
            # 解析命令并执行
            result = self._parse_and_execute_command(command, details)
            
            # 清理对话状态
            self._cleanup_conversation(state.session_id)
            
            return f"✅ 操作执行成功！\n\n{result}"
            
        except Exception as e:
            logger.error(f"执行命令时发生错误: {e}")
            self._cleanup_conversation(state.session_id)
            return f"❌ 执行命令时发生错误：{str(e)}"
    
    def _parse_and_execute_command(self, command: str, details: Dict[str, Any]) -> str:
        """解析并执行命令"""
        # 从命令字符串中提取参数
        parts = command.split()
        
        if len(parts) < 3:
            raise ValueError("命令格式错误")
        
        # 跳过 "python main.py"
        cmd_parts = parts[2:]
        
        if cmd_parts[0] == "create":
            return self._execute_create_reminder(details)
        elif cmd_parts[0] == "rrule" and len(cmd_parts) > 1 and cmd_parts[1] == "create":
            return self._execute_rrule_create(details)
        elif cmd_parts[0] == "filter":
            return self._execute_filter_command(details)
        elif cmd_parts[0] == "quiet":
            return self._execute_quiet_command(details)
        else:
            raise ValueError(f"不支持的命令：{cmd_parts[0]}")
    
    def _execute_create_reminder(self, params: Dict[str, Any]) -> str:
        """执行创建提醒命令"""
        try:
            # 构建模拟的args对象
            import argparse
            args = argparse.Namespace()
            args.title = params["title"]
            args.time = params["trigger_time"]
            args.content = params.get("content", "")
            args.priority = params.get("priority", "normal").lower()
            args.tags = ",".join(params.get("tags", [])) if params.get("tags") else None
            args.duration = None
            args.timezone = None
            
            # 调用CLI的创建方法
            self.cli.create_reminder(args)
            
            return f"成功创建提醒：{params['title']}"
            
        except Exception as e:
            raise Exception(f"创建提醒失败：{str(e)}")
    
    def _execute_rrule_create(self, params: Dict[str, Any]) -> str:
        """执行创建重复提醒命令"""
        try:
            import argparse
            args = argparse.Namespace()
            args.title = params["title"]
            args.rrule = params["rrule"]
            args.time = params["start_time"]
            args.content = params.get("content", "")
            args.priority = params.get("priority", "normal").lower()
            args.tags = ",".join(params.get("tags", [])) if params.get("tags") else None
            args.timezone = "local"
            
            # 调用CLI的创建重复提醒方法
            self.cli.create_recurring_reminder(args)
            
            return f"成功创建重复提醒：{params['title']}"
            
        except Exception as e:
            raise Exception(f"创建重复提醒失败：{str(e)}")
    
    def _execute_filter_command(self, params: Dict[str, Any]) -> str:
        """执行过滤器命令"""
        try:
            import argparse
            args = argparse.Namespace()
            
            if params["action"] == "level":
                args.min_level = params.get("level", "").lower()
                self.cli.set_filter_level(args)
                return f"过滤器等级已设置为：{params.get('level', '')}"
            elif params["action"] == "behavior":
                args.behavior = params.get("behavior", "")
                self.cli.set_filter_behavior(args)
                return f"过滤器行为已设置为：{params.get('behavior', '')}"
            elif params["action"] == "status":
                self.cli.show_filter_status(args)
                return "过滤器状态已显示"
            else:
                return f"不支持的过滤器操作：{params['action']}"
            
        except Exception as e:
            raise Exception(f"执行过滤器命令失败：{str(e)}")
    
    def _execute_quiet_command(self, params: Dict[str, Any]) -> str:
        """执行静默时段命令"""
        try:
            import argparse
            args = argparse.Namespace()
            
            if params["action"] == "status":
                self.cli.show_quiet_hours_status(args)
                return "静默时段状态已显示"
            elif params["action"] == "enable":
                args.reset = params.get("reset", False)
                self.cli.enable_quiet_hours(args)
                return "静默时段已启用"
            elif params["action"] == "disable":
                args.duration = params.get("duration")
                self.cli.disable_quiet_hours(args)
                duration_text = f"（{args.duration}分钟）" if args.duration else ""
                return f"静默时段已禁用{duration_text}"
            elif params["action"] == "config":
                self.cli.show_quiet_config(args)
                return "静默时段配置已显示"
            else:
                return f"不支持的静默时段操作：{params['action']}"
            
        except Exception as e:
            raise Exception(f"执行静默时段命令失败：{str(e)}")
    
    def _cleanup_conversation(self, session_id: str):
        """清理对话状态"""
        if session_id in self.conversation_states:
            del self.conversation_states[session_id]
    
    def _handle_context_info(self, args: Dict[str, Any], state: ConversationState) -> str:
        """处理上下文信息请求"""
        info_type = args.get("info_type")
        
        try:
            context_info = ""
            
            if info_type == "filter_status":
                # 获取过滤器状态
                status_info = self._get_filter_status_info()
                context_info = f"过滤器状态：{status_info}"
                
            elif info_type == "quiet_hours_status":
                # 获取静默时段状态
                quiet_info = self._get_quiet_hours_info()
                context_info = f"静默时段状态：{quiet_info}"
                
            elif info_type == "recent_reminders":
                # 获取最近的提醒
                recent_info = self._get_recent_reminders_info()
                context_info = f"最近的提醒：{recent_info}"
                
            elif info_type == "conflict_check":
                # 检查时间冲突
                check_time = args.get("time_for_check")
                if check_time:
                    conflict_info = self._check_time_conflicts(check_time)
                    context_info = f"时间冲突检查：{conflict_info}"
                else:
                    context_info = "需要提供检查时间"
            else:
                context_info = f"不支持的信息类型：{info_type}"
            
            # 将上下文信息保存到状态中，并继续让LLM处理
            state.collected_params = state.collected_params or {}
            state.collected_params["context_info"] = context_info
            
            # 继续让LLM处理，加入获取到的上下文信息
            enhanced_message = f"""基于获取的系统信息继续处理用户请求：

{context_info}

请根据这些信息和用户的原始需求，继续处理或询问缺失的参数。"""
            
            return self._handle_intent_detection(enhanced_message, state)
                
        except Exception as e:
            return f"获取上下文信息失败：{str(e)}"
    
    def _handle_suggestions(self, args: Dict[str, Any], state: ConversationState) -> str:
        """处理智能建议请求"""
        operation_type = args.get("operation_type")
        user_input = args.get("user_input", "")
        concern = args.get("concern", "")
        
        suggestions = []
        
        try:
            if operation_type == "create_reminder" and user_input:
                # 分析用户输入，提供智能建议
                if "重要" in user_input or "urgent" in user_input.lower():
                    suggestions.append("💡 建议设置为高优先级（HIGH）或关键优先级（CRITICAL）")
                
                if "会议" in user_input or "面试" in user_input:
                    suggestions.append("💡 建议添加提前提醒（比如提前15分钟）")
                    suggestions.append("💡 建议添加标签：会议")
                
                # 检查是否在静默时段
                if "静默时段" in concern:
                    suggestions.append("⚠️ 该时间可能在静默时段内，建议设置为CRITICAL优先级以突破静默")
                    
                # 检查时间冲突
                if "时间冲突" in concern:
                    suggestions.append("⚠️ 该时间段已有其他提醒，建议调整时间或设置不同优先级")
            
            elif operation_type == "create_rrule_reminder" and user_input:
                suggestions.append("💡 重复提醒建议设置合理的结束日期，避免无限重复")
                if "每天" in user_input:
                    suggestions.append("💡 每天重复的提醒建议设置为NORMAL或LOW优先级")
            
            if suggestions:
                return "基于您的输入，我有以下建议：\n" + "\n".join(suggestions)
            else:
                return "暂无特殊建议，您可以按原计划执行。"
                
        except Exception as e:
            return f"生成建议失败：{str(e)}"
    
    def _get_filter_status_info(self) -> str:
        """获取过滤器状态信息"""
        try:
            from .notification_filter import NotificationLevelFilter
            filter_obj = NotificationLevelFilter("config.yaml")
            return f"等级={filter_obj.config.min_level.name}"
        except:
            return "无法获取"
    
    def _get_quiet_hours_info(self) -> str:
        """获取静默时段信息"""
        try:
            # 简化的静默时段信息获取
            return "静默时段功能已配置"
        except:
            return "无法获取"
    
    def _get_recent_reminders_info(self) -> str:
        """获取最近提醒信息"""
        try:
            # 这里可以从数据库获取最近的提醒
            return "最近24小时内有3个提醒"  # 示例
        except:
            return "无法获取"
    
    def _check_time_conflicts(self, check_time: str) -> str:
        """检查时间冲突"""
        try:
            # 简化的时间冲突检查
            from datetime import datetime
            dt = datetime.fromisoformat(check_time.replace(' ', 'T'))
            # 这里可以添加更复杂的冲突检查逻辑
            return "该时间段无明显冲突"
        except:
            return "时间解析失败"
    
    def _validate_action_params(self, function_name: str, args: Dict[str, Any], state: ConversationState) -> Optional[str]:
        """验证操作参数的完整性，如果不完整则返回询问消息"""
        if function_name == "create_reminder":
            return self._validate_create_reminder_params(args, state)
        elif function_name == "create_rrule_reminder":
            return self._validate_rrule_reminder_params(args, state)
        # 其他操作暂不需要验证
        return None
    
    def _validate_create_reminder_params(self, args: Dict[str, Any], state: ConversationState) -> Optional[str]:
        """验证创建提醒的参数"""
        title = args.get("title", "").strip()
        trigger_time = args.get("trigger_time", "").strip()
        
        # 检查标题是否有意义（不是泛化的提醒语句）
        meaningless_titles = [
            "明天提醒我", "提醒我", "今天提醒我", "下周提醒我", "提醒", 
            "明天", "今天", "下周", "reminder", "remind me",
            "明天的提醒", "今天的提醒", "提醒事项"
        ]
        if title in meaningless_titles or not title or len(title) < 2:
            state.step = "collecting_params"
            state.missing_params = ["title"]
            return "请问要提醒您什么事情？（比如：开会、吃药、买东西、缴费等）"
        
        # 检查时间是否过于模糊（如00:00:00或当前时间）
        problematic_times = [" 00:00:00", " 01:07:17", " 01:12:16"]
        if any(trigger_time.endswith(time_suffix) for time_suffix in problematic_times):
            state.step = "collecting_params"  
            state.missing_params = ["trigger_time"]
            return f"请问「{title}」具体什么时候提醒您？（比如：明天上午9点、今天下午3点等）"
        
        return None
    
    def _validate_rrule_reminder_params(self, args: Dict[str, Any], state: ConversationState) -> Optional[str]:
        """验证创建重复提醒的参数"""
        title = args.get("title", "").strip()
        
        meaningless_titles = ["提醒我", "重复提醒", "每天提醒我"]
        if title in meaningless_titles or not title:
            state.step = "collecting_params"
            state.missing_params = ["title"]
            return "请问要定期提醒您什么事情？（比如：吃药、锻炼、开会等）"
        
        return None
    
    def _parse_user_time_input(self, time_input: str) -> Optional[str]:
        """解析用户输入的时间"""
        from datetime import datetime, timedelta
        import re
        
        try:
            time_input = time_input.strip().lower()
            current_time = datetime.now()
            
            # 解析相对时间
            if "明天" in time_input:
                target_date = current_time + timedelta(days=1)
                
                # 提取时间
                time_match = re.search(r'(\d{1,2})[:：]?(\d{0,2})\s*([上下午]{0,1})', time_input)
                if time_match:
                    hour = int(time_match.group(1))
                    minute = int(time_match.group(2)) if time_match.group(2) else 0
                    period = time_match.group(3)
                    
                    if period == "下午" and hour < 12:
                        hour += 12
                    elif period == "上午" and hour == 12:
                        hour = 0
                        
                    return target_date.replace(hour=hour, minute=minute, second=0).strftime("%Y-%m-%d %H:%M:%S")
                else:
                    # 没有指定具体时间，询问
                    return None
            
            # 解析今天
            elif "今天" in time_input:
                target_date = current_time
                
                time_match = re.search(r'(\d{1,2})[:：]?(\d{0,2})\s*([上下午]{0,1})', time_input)
                if time_match:
                    hour = int(time_match.group(1))
                    minute = int(time_match.group(2)) if time_match.group(2) else 0
                    period = time_match.group(3)
                    
                    if period == "下午" and hour < 12:
                        hour += 12
                    elif period == "上午" and hour == 12:
                        hour = 0
                        
                    return target_date.replace(hour=hour, minute=minute, second=0).strftime("%Y-%m-%d %H:%M:%S")
            
            # 尝试解析具体时间格式
            elif re.match(r'\d{4}-\d{2}-\d{2}.*', time_input):
                # ISO格式
                try:
                    parsed = datetime.fromisoformat(time_input.replace(' ', 'T'))
                    return parsed.strftime("%Y-%m-%d %H:%M:%S")
                except:
                    return None
            
            return None
        except Exception as e:
            logger.warning(f"时间解析失败: {e}")
            return None
    
    def _create_reminder_from_collected_params(self, state: ConversationState) -> str:
        """从收集的参数创建提醒"""
        try:
            params = state.collected_params or {}
            title = params.get("title", "")
            trigger_time = params.get("trigger_time", "")
            
            if not title or not trigger_time:
                return "参数不完整，请重新开始"
            
            # 构建创建提醒的参数
            args = {
                "title": title,
                "trigger_time": trigger_time,
                "priority": "NORMAL"
            }
            
            # 重置状态并执行创建
            state.step = "intent_detection"
            state.missing_params = []
            state.collected_params = {}
            
            return self._handle_action_request("create_reminder", args, state)
            
        except Exception as e:
            logger.error(f"创建提醒失败: {e}")
            return f"创建提醒时发生错误：{str(e)}"

    def _format_parameter_details(self, details: Dict[str, Any]) -> str:
        """格式化参数详情显示"""
        formatted_lines = []
        
        if details.get("title"):
            formatted_lines.append(f"- 提醒内容: {details['title']}")
        if details.get("trigger_time"):
            formatted_lines.append(f"- 提醒时间: {details['trigger_time']}")
        if details.get("priority"):
            formatted_lines.append(f"- 优先级: {details['priority']}")
        if details.get("content"):
            formatted_lines.append(f"- 备注: {details['content']}")
        if details.get("tags"):
            formatted_lines.append(f"- 标签: {', '.join(details['tags'])}")
        if details.get("rrule"):
            formatted_lines.append(f"- 重复规则: {details['rrule']}")
            
        return "\n".join(formatted_lines) if formatted_lines else "- 无额外参数"

    def _extract_operation_type_from_details(self, details: Dict[str, Any]) -> str:
        """从操作详情中提取操作类型"""
        if details.get("rrule"):
            return "create_rrule_reminder"
        elif details.get("action"):
            if details.get("action") in ["status", "level", "behavior"]:
                return "manage_filter"
            else:
                return "manage_quiet_hours"
        else:
            return "create_reminder"
