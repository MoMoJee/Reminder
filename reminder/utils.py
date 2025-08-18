import os
from pathlib import Path
from typing import Dict, Any, List, Optional
import ollama
import json
import threading
import time
import tempfile
import sys

from logger import logger  # 假设已有 logger

# 跨进程文件锁（零依赖、可跨平台的最小实现）
class _FileLock:
    def __init__(self, name: str, timeout: float = None, poll_interval: float = 0.2):
        # 锁文件放在系统临时目录，命名包含项目名与锁名以避免冲突
        safe_name = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in name)
        self.lock_path = Path(tempfile.gettempdir()) / f"{safe_name}.lock"
        self.timeout = timeout
        self.poll_interval = poll_interval
        self._fh = None

    def __enter__(self):
        start = time.time()
        # 以追加模式创建/打开文件
        self._fh = open(self.lock_path, "a+b")
        try:
            if os.name == "nt":
                # Windows: 使用 msvcrt.locking 非阻塞轮询
                import msvcrt
                while True:
                    try:
                        msvcrt.locking(self._fh.fileno(), msvcrt.LK_NBLCK, 1)
                        # 记录持有者信息（可帮助排障）
                        self._write_owner_meta()
                        return self
                    except OSError:
                        if self.timeout is not None and (time.time() - start) > self.timeout:
                            raise TimeoutError(f"获取文件锁超时: {self.lock_path}")
                        time.sleep(self.poll_interval)
            else:
                # POSIX: 使用 fcntl.flock 阻塞 + 超时轮询
                import fcntl
                while True:
                    try:
                        fcntl.flock(self._fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                        self._write_owner_meta()
                        return self
                    except OSError:
                        if self.timeout is not None and (time.time() - start) > self.timeout:
                            raise TimeoutError(f"获取文件锁超时: {self.lock_path}")
                        time.sleep(self.poll_interval)
        except Exception:
            # 打开失败或其它异常时关闭文件句柄
            try:
                self._fh.close()
            except Exception:
                pass
            raise

    def _write_owner_meta(self):
        try:
            self._fh.seek(0)
            meta = f"pid={os.getpid()} time={int(time.time())} py={sys.version.split()[0]}\n"
            self._fh.truncate(0)
            self._fh.write(meta.encode("utf-8", errors="ignore"))
            self._fh.flush()
            os.fsync(self._fh.fileno())
        except Exception:
            # 写元信息失败不视为加锁失败
            pass

    def __exit__(self, exc_type, exc, tb):
        try:
            if self._fh:
                # 释放锁
                if os.name == "nt":
                    import msvcrt
                    try:
                        msvcrt.locking(self._fh.fileno(), msvcrt.LK_UNLCK, 1)
                    except Exception:
                        pass
                else:
                    import fcntl
                    try:
                        fcntl.flock(self._fh.fileno(), fcntl.LOCK_UN)
                    except Exception:
                        pass
                self._fh.close()
        finally:
            self._fh = None

class Responsor:
    """
    Responsor 0.3.1 用于与大语言模型（如 OpenAI 和 Ollama）进行交互，支持单次 API 调用。
    可作为工具AI函数的实现方法，不提供上下文服务。带有完整上下文服务的请转用 Chatter 类
    """
    # 线程级锁：同进程内的互斥
    _ollama_lock = threading.Lock()
    # 文件锁名称（可按需拆分不同模型的锁，例如加上模型名）
    _ollama_proc_lock_name = "ollama_global"

    # Define standard model config format

    STD_MODEL_CFG = {
        # 允许 None 与 False 表示“无 api_key”；保留 str 表示真实 key
        "api_key": (str, type(None), bool),
        "base_url": str,
        "model": str,
        "description": str,
        "tool_use": bool,
        "vision": bool,
        "std": str,
        "temperature": float,
        "max_tokens": int,
        "top_p": float,
        "frequency_penalty": float,
        "presence_penalty": float,
        "stop": list
    }


    def __init__(self, model_cfg_key: str = None, model_cfg: Dict[str, Any] = None, tool_cfg_key: str = None,
                 tool_cfg: Optional[Dict[str, Any]] = None, **kwargs):
        """
        这是一个用于与大语言模型（暂时支持OpenAI调用和Ollama）交互的响应器类，用于！单次API调用，作为工具AI函数使用，不提供上下文服务。带有完整上下文服务的请转用 Chatter 类

        它支持通过预定义的配置关键字或直接传入配置字典来初始化模型和工具配置。

        构造函数接收模型配置和工具配置的参数。它确保`model_cfg_key`和`model_cfg`只能提供一个。
        如果提供了`model_cfg_key`，会查询对应的模型配置；否则，直接使用提供的`model_cfg`。

        :param model_cfg_key: 可选的模型配置关键字，用于查询模型配置。
        :type model_cfg_key: str, optional
        :param model_cfg: 可选的字典，表示模型配置。
        :type model_cfg: dict, optional
        :param tool_cfg_key: 可选的工具配置关键字，用于查询工具配置。
        :type tool_cfg_key: str, optional
        :param tool_cfg: 可选的字典，表示工具配置。
        :type tool_cfg: dict, optional

        :raises ValueError: 如果同时提供了`model_cfg_key`和`model_cfg`，或者两者都未提供。
        """

        if bool(model_cfg_key) + bool(model_cfg) != 1:
            raise ValueError(f"model_cfg_key 参数和 model_cfg 参数必须只填一个！")

        if model_cfg_key:
            self.model_cfg = self._query_model_cfg_by_name(model_cfg_key)
        else:
            if self._check_model_cfg(model_cfg):
                self.model_cfg = model_cfg
            else:
                raise ValueError(f"传入的 model_cfg 不是正确的格式")

        # 工具配置的验证 - 允许都不提供（tool_cfg为None）
        if tool_cfg_key and tool_cfg:
            raise ValueError(f"tool_cfg_key 参数和 tool_cfg 参数不能同时提供！")

        # 处理工具配置
        if tool_cfg_key:
            self.tool_cfg = self._query_tools_cfg_by_name(tool_cfg_key)
            if self.tool_cfg is None:
                raise ValueError(f"无法获取工具配置: {tool_cfg_key}")
        elif tool_cfg:
            if self._check_tool_cfg(tool_cfg):
                self.tool_cfg = tool_cfg
            else:
                raise ValueError(f"传入的 tool_cfg 不是正确的格式")
        else:
            self.tool_cfg = None

    def _check_model_cfg(self, new_model_cfg):
        """Validate model_cfg against standard format"""
        if not new_model_cfg:
            logger.error("new_model_cfg is empty")
            return False

        for key, expected_type in self.STD_MODEL_CFG.items():
            if key not in new_model_cfg:
                logger.error(f"Missing required key: {key}")
                return False

            value = new_model_cfg[key]

            # 对 api_key 做特殊处理：允许 str / None / False（不允许 True）
            if key == "api_key":
                if isinstance(value, bool):
                    if value:
                        logger.error("Invalid value for api_key: True is not allowed, use a string key, None, or False")
                        return False
                    continue
                # 其他情况按标准类型继续校验
                try:
                    if not isinstance(value, (str, type(None))):
                        logger.error(f"Invalid type for api_key: expected str | None | False, got {type(value)}")
                        return False
                except TypeError:
                    logger.error("Invalid STD_MODEL_CFG type descriptor for key 'api_key'")
                    return False
                continue

            # 常规键按类型校验
            try:
                if not isinstance(value, expected_type):
                    logger.error(f"Invalid type for {key}: expected {expected_type}, got {type(value)}")
                    return False
            except TypeError:
                logger.error(f"Invalid STD_MODEL_CFG type descriptor for key '{key}': {expected_type}")
                return False

        logger.info("Model config validation passed")
        return True

    def _check_tool_cfg(self, new_tool_cfg):
        """
        验证工具配置格式是否正确

        :param new_tool_cfg: 待验证的工具配置字典
        :return: bool - 验证是否通过
        """
        if not new_tool_cfg:
            logger.error("Tool config is empty, validation wrong")
            return False

        # 检查必需的顶层字段
        required_fields = ["tools_name", "tools_description", "tools_prompt", "tools"]
        for field in required_fields:
            if field not in new_tool_cfg:
                logger.error(f"Missing required field in tool config: {field}")
                return False

        # 验证 tools_name
        tools_name = new_tool_cfg.get("tools_name")
        if not isinstance(tools_name, str):
            logger.error(f"tools_name must be string, got {type(tools_name)}")
            return False

        # 验证 tools_description
        tools_description = new_tool_cfg.get("tools_description")
        if not isinstance(tools_description, str):
            logger.error(f"tools_description must be string, got {type(tools_description)}")
            return False

        # 验证 tools_prompt
        tools_prompt = new_tool_cfg.get("tools_prompt")
        if not isinstance(tools_prompt, dict):
            logger.error(f"tools_prompt must be dict, got {type(tools_prompt)}")
            return False

        # 验证 tools_prompt 的格式
        if "role" not in tools_prompt or "content" not in tools_prompt:
            logger.error("tools_prompt must contain 'role' and 'content' fields")
            return False

        if tools_prompt["role"] != "system":
            logger.error(f"tools_prompt role must be 'system', got '{tools_prompt['role']}'")
            return False

        if not isinstance(tools_prompt["content"], str):
            logger.error(f"tools_prompt content must be string, got {type(tools_prompt['content'])}")
            return False

        # 验证 tools 列表
        tools = new_tool_cfg.get("tools")
        if not isinstance(tools, list):
            logger.error(f"tools must be list, got {type(tools)}")
            return False

        # 验证每个工具的格式
        for i, tool in enumerate(tools):
            if not isinstance(tool, dict):
                logger.error(f"Tool at index {i} must be dict, got {type(tool)}")
                return False

            # 检查工具必需字段
            if "type" not in tool:
                logger.error(f"Tool at index {i} missing 'type' field")
                return False

            if tool["type"] != "function":
                logger.error(f"Tool at index {i} type must be 'function', got '{tool['type']}'")
                return False

            if "function" not in tool:
                logger.error(f"Tool at index {i} missing 'function' field")
                return False

            # 验证 function 字段
            function = tool["function"]
            if not isinstance(function, dict):
                logger.error(f"Tool at index {i} function must be dict, got {type(function)}")
                return False

            # 检查 function 必需字段
            function_required_fields = ["name", "description", "parameters"]
            for field in function_required_fields:
                if field not in function:
                    logger.error(f"Tool at index {i} function missing '{field}' field")
                    return False

            # 验证 function.name
            if not isinstance(function["name"], str):
                logger.error(f"Tool at index {i} function name must be string, got {type(function['name'])}")
                return False

            # 验证 function.description
            if not isinstance(function["description"], str):
                logger.error(
                    f"Tool at index {i} function description must be string, got {type(function['description'])}")
                return False

            # 验证 function.parameters
            parameters = function["parameters"]
            if not isinstance(parameters, dict):
                logger.error(f"Tool at index {i} function parameters must be dict, got {type(parameters)}")
                return False

            # 验证参数的 JSON Schema 格式
            if not self._validate_json_schema(parameters, i):
                return False

        logger.info("Tool config validation passed")
        return True

    @staticmethod
    def _validate_json_schema(parameters, tool_index):
        """
        验证工具参数的JSON Schema格式

        :param parameters: 参数定义字典
        :param tool_index: 工具索引（用于错误日志）
        :return: bool - 验证是否通过
        """
        # 检查基本的 JSON Schema 字段
        if "type" not in parameters:
            logger.error(f"Tool at index {tool_index} parameters missing 'type' field")
            return False

        if parameters["type"] != "object":
            logger.error(f"Tool at index {tool_index} parameters type must be 'object', got '{parameters['type']}'")
            return False

        # 检查 properties 字段
        if "properties" in parameters:
            properties = parameters["properties"]
            if not isinstance(properties, dict):
                logger.error(f"Tool at index {tool_index} parameters properties must be dict, got {type(properties)}")
                return False

            # 验证每个属性
            for prop_name, prop_def in properties.items():
                if not isinstance(prop_def, dict):
                    logger.error(
                        f"Tool at index {tool_index} property '{prop_name}' must be dict, got {type(prop_def)}")
                    return False

                if "type" not in prop_def:
                    logger.error(f"Tool at index {tool_index} property '{prop_name}' missing 'type' field")
                    return False

                if "description" not in prop_def:
                    logger.error(f"Tool at index {tool_index} property '{prop_name}' missing 'description' field")
                    return False

                if not isinstance(prop_def["description"], str):
                    logger.error(f"Tool at index {tool_index} property '{prop_name}' description must be string")
                    return False

        # 检查 required 字段（如果存在）
        if "required" in parameters:
            required = parameters["required"]
            if not isinstance(required, list):
                logger.error(f"Tool at index {tool_index} parameters required must be list, got {type(required)}")
                return False

            # 验证 required 中的字段是否在 properties 中定义
            if "properties" in parameters:
                properties = parameters["properties"]
                for req_field in required:
                    if req_field not in properties:
                        logger.error(f"Tool at index {tool_index} required field '{req_field}' not found in properties")
                        return False

        return True

    @staticmethod
    def _analys_cfg(model_cfg, tool_cfg):
        # 获取模型 cfg
        model = model_cfg.get("model")
        temperature = model_cfg.get("temperature")
        max_tokens = model_cfg.get("max_tokens")
        top_p = model_cfg.get("top_p")
        frequency_penalty = model_cfg.get("frequency_penalty")
        presence_penalty = model_cfg.get("presence_penalty")
        stop = model_cfg.get("stop")

        # 获取 tool cfg (如果有)
        if tool_cfg:
            tools_name = tool_cfg.get("tools_name")
            tools_description = tool_cfg.get("tools_description")
            tools = tool_cfg.get("tools")
            return model, temperature, max_tokens, top_p, frequency_penalty, presence_penalty, stop, tools_name, tools_description, tools
        else:
            return model, temperature, max_tokens, top_p, frequency_penalty, presence_penalty, stop, None, None, None

    @staticmethod
    def _query_model_cfg_by_name(model_cfg_key: str) -> dict | None:
        """
        查询 datasets/modelCfg.json 并返回 model_cfg_key 对应的 model_cfg

        :param model_cfg_key: 查询的模型配置的 key
        :return: 模型定义
        """
        current_path = Path(os.getcwd())
        project_root = current_path
        for path in [current_path] + list(current_path.parents):
            if any((path / marker).exists() for marker in ['.git', 'requirements.txt', 'pyproject.toml', 'setup.py']):
                project_root = path
                break

        model_cfg_file = project_root / "modelCfg.json"

        # 检查文件是否存在
        if not model_cfg_file.exists():
            logger.error(f"模型配置文件不存在: {model_cfg_file}")
            return None

        # 读取并解析
        try:
            with open(model_cfg_file, "r", encoding="utf-8") as f:
                model_cfgs = json.load(f)
        except json.JSONDecodeError as e:
            logger.error(f"模型配置文件JSON格式错误: {e}")
            return None
        except Exception as e:
            logger.error(f"读取模型配置文件失败: {e}")
            return None

        try:
            model_cfg = model_cfgs[model_cfg_key]
            return model_cfg
        except KeyError:
            logger.error(f"未定义的模型关键字: {model_cfg_key}, 请检查 {model_cfg_file} 文件内容")
            return None

    @staticmethod
    def _query_tools_cfg_by_name(tools_cfg_key: str) -> dict | None:
        """
        查询 datasets/toolsCfg.json 并返回 tools_cfg_key 对应的工具配置

        :param tools_cfg_key: 查询的工具配置的 key
        :return: 工具配置字典或None
        """
        current_path = Path(os.getcwd())
        project_root = current_path
        for path in [current_path] + list(current_path.parents):
            if any((path / marker).exists() for marker in ['.git', 'requirements.txt', 'pyproject.toml', 'setup.py']):
                project_root = path
                break

        tools_cfg_file = project_root / "toolsCfg.json"

        # 检查文件是否存在
        if not tools_cfg_file.exists():
            logger.error(f"工具配置文件不存在: {tools_cfg_file}")
            return None

        try:
            with open(tools_cfg_file, "r", encoding="utf-8") as f:
                tools_cfgs = json.load(f)
        except json.JSONDecodeError as e:
            logger.error(f"工具配置文件JSON格式错误: {e}")
            return None
        except Exception as e:
            logger.error(f"读取工具配置文件失败: {e}")
            return None

        try:
            tools_cfg = tools_cfgs[tools_cfg_key]
            logger.info(f"成功获取工具配置: {tools_cfg_key}")
            return tools_cfg
        except KeyError:
            logger.error(f"未定义的工具配置关键字: {tools_cfg_key}, 请检查 toolsCfg.json 文件内容")
            return None

    def _get_openai_client(self):
        """
        Creates and returns an OpenAI client instance initialized with the specified API
        key and base URL from the model configuration.

        :return: OpenAI client instance
        :rtype: OpenAI
        """
        from openai import OpenAI
        client = OpenAI(
            api_key=self.model_cfg.get("api_key"),
            base_url=self.model_cfg.get("base_url")
        )
        return client

    def add_model_cfg_file(self, new_model_cfg_key: str, new_model_cfg_value: Any):
        """
        可用的接口，用于向 modelCfg 写入新的模型配置。
        """
        # 统一根目录定位方式
        current_path = Path(os.getcwd())
        project_root = current_path
        for path in [current_path] + list(current_path.parents):
            if any((path / marker).exists() for marker in ['.git', 'requirements.txt', 'pyproject.toml', 'setup.py']):
                project_root = path
                break

        cfg_file = project_root / "modelCfg.json"

        # 读取原有配置
        if cfg_file.exists():
            with open(cfg_file, "r", encoding="utf-8") as f:
                old_model_cfgs = json.load(f)
        else:
            cfg_file.parent.mkdir(parents=True, exist_ok=True)
            old_model_cfgs = {}

        # 校验新配置
        if self._check_model_cfg(new_model_cfg_value):
            old_model_cfgs[new_model_cfg_key] = new_model_cfg_value
            with open(cfg_file, "w", encoding="utf-8") as f:
                json.dump(old_model_cfgs, f, indent=4, ensure_ascii=False)
            return True
        else:
            logger.error("Model config validation failed, model cfg not added")
            return False

    def add_tool_cfg_file(self, new_tool_cfg_key: str, new_tool_cfg: Optional[Dict[str, Any]] = None):
        """
        可用的接口，用于向 toolsCfg.json 写入新的工具配置。

        :param new_tool_cfg_key: 新的工具配置关键字
        :param new_tool_cfg: 新的工具配置字典
        :return: bool - 添加是否成功
        """
        if not new_tool_cfg_key:
            logger.error("Tool config key cannot be empty")
            return False

        # 校验新配置
        if not self._check_tool_cfg(new_tool_cfg):
            logger.error("Tool config validation failed, tool cfg not added")
            return False

        # 确定项目根目录
        current_path = Path(os.getcwd())
        project_root = current_path
        for path in [current_path] + list(current_path.parents):
            if any((path / marker).exists() for marker in ['.git', 'requirements.txt', 'pyproject.toml', 'setup.py']):
                project_root = path
                break

        tools_cfg_file = project_root / "toolsCfg.json"

        try:
            # 读取原有配置
            if tools_cfg_file.exists():
                with open(tools_cfg_file, "r", encoding="utf-8") as f:
                    old_tools_cfgs = json.load(f)
            else:
                # 如果文件不存在，创建空字典
                old_tools_cfgs = {}
                # 确保目录存在
                tools_cfg_file.parent.mkdir(parents=True, exist_ok=True)

            # 检查键是否已存在
            if new_tool_cfg_key in old_tools_cfgs:
                logger.warning(f"Tool config key '{new_tool_cfg_key}' already exists, it will be overwritten")

            # 添加新配置
            old_tools_cfgs[new_tool_cfg_key] = new_tool_cfg

            # 写入文件
            with open(tools_cfg_file, "w", encoding="utf-8") as f:
                json.dump(old_tools_cfgs, f, indent=4, ensure_ascii=False)

            logger.info(f"Successfully added tool config '{new_tool_cfg_key}' to {tools_cfg_file}")
            return True

        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON format in existing tools config file: {e}")
            return False
        except Exception as e:
            logger.error(f"Failed to add tool config to file: {e}")
            return False

    def change_model_cfg(self, model_cfg_key: str = None, model_cfg: Dict[str, Any] = None) -> bool:
        """
        更改已经创建了的 Responsor 实例的模型配置
        """
        if bool(model_cfg_key) + bool(model_cfg) != 1:
            logger.error(f"model_cfg_key 参数和 model_cfg 参数必须只填一个！")
            return False

        if model_cfg_key:
            queried = self._query_model_cfg_by_name(model_cfg_key)
            if not queried:
                logger.error(f"未找到模型配置：{model_cfg_key}")
                return False
            self.model_cfg = queried
            return True
        else:
            # 修正：校验通过才赋值
            if self._check_model_cfg(model_cfg):
                self.model_cfg = model_cfg
                return True
            else:
                logger.error(f"传入的 model_cfg 不是正确的格式")
                return False

    def change_tool_cfg(self, tool_cfg_key: str = None, new_tool_cfg: Optional[Dict[str, Any]] = None) -> bool:
        """
        更改已经创建了的 Responsor 实例的工具配置

        :param tool_cfg_key: 可选的工具配置关键字，用于查询工具配置。
        :type tool_cfg_key: str, optional
        :param new_tool_cfg: 可选的字典，表示工具配置。
        :type new_tool_cfg: dict, optional
        :return: bool 类型，修改成功或者失败
        """

        if tool_cfg_key and new_tool_cfg:
            logger.error(f"tool_cfg_key 参数和 new_tool_cfg 参数不能同时提供！")
            return False

        if not tool_cfg_key and not new_tool_cfg:
            # 两个参数都没提供，设置为None
            self.tool_cfg = None
            logger.info("工具配置已清空")
            return True

        if tool_cfg_key:
            queried_tool_cfg = self._query_tools_cfg_by_name(tool_cfg_key)
            if queried_tool_cfg is None:
                logger.error(f"无法获取工具配置: {tool_cfg_key}")
                return False
            self.tool_cfg = queried_tool_cfg
            logger.info(f"工具配置修改成功。当前工具配置键：{tool_cfg_key}")
            return True
        else:
            if self._check_tool_cfg(new_tool_cfg):
                self.tool_cfg = new_tool_cfg
                logger.info(f"工具配置修改成功。当前工具配置：{new_tool_cfg}")
                return True
            else:
                logger.error("Tool config validation failed, tool cfg not changed")
                return False

    def get_response_openai(self, messages: List[Dict[str, str]], retry_times: int = 3, **kwargs):
        """
        基于传入配置和消息从 OpenAI 类型的 API 获取回复。本方法如果启用重试（retry_times 不为 0），将在失败时进行相应次数的重试。

        :param messages: 消息字典列表,提供对话上下文。
        :param retry_times: 失败后允许的最大重试次数。默认为3次。
        :key model_cfg: 可选的传入模型配置，传入会自动执行实例的 change_model_cfg 方法
        :key tool_cfg: 同 model_cfg

        :return: OpenAI 类型的 API 的响应对象,如果请求在重试后仍失败则返回 None。
        """

        if kwargs.get("model_cfg"):
            self.change_model_cfg(model_cfg=kwargs.get("model_cfg"))

        if kwargs.get("tool_cfg"):
            self.change_tool_cfg(new_tool_cfg=kwargs.get("tool_cfg"))

        try:
            (
                model, temperature,
                max_tokens,
                top_p,
                frequency_penalty,
                presence_penalty,
                stop,

                tools_name,
                tools_description,
                tools
            ) = self._analys_cfg(self.model_cfg, self.tool_cfg)

            client = self._get_openai_client()

            # 仅在不为 None 时传参，避免覆盖服务端默认值
            create_kwargs = {
                "model": model,
                "messages": messages,
            }
            if temperature is not None:
                create_kwargs["temperature"] = temperature
            if max_tokens is not None:
                create_kwargs["max_tokens"] = max_tokens
            if top_p is not None:
                create_kwargs["top_p"] = top_p
            if frequency_penalty is not None:
                create_kwargs["frequency_penalty"] = frequency_penalty
            if presence_penalty is not None:
                create_kwargs["presence_penalty"] = presence_penalty
            if stop:
                create_kwargs["stop"] = stop

            # 工具相关（仅在存在时透传）
            if tools:
                create_kwargs["tools"] = tools
                # 可选：若调用方通过 kwargs 指定 tool_choice，则安全透传
                tool_choice = kwargs.get("tool_choice")
                if tool_choice is not None:
                    create_kwargs["tool_choice"] = tool_choice

            # 响应格式（Structured Outputs），通过 kwargs 指定
            response_format = kwargs.get("response_format")
            if response_format is not None:
                create_kwargs["response_format"] = response_format

            # 日志概率选项（如需）
            logprobs = kwargs.get("logprobs")
            if logprobs is not None:
                create_kwargs["logprobs"] = logprobs
            top_logprobs = kwargs.get("top_logprobs")
            if top_logprobs is not None:
                create_kwargs["top_logprobs"] = top_logprobs

            # OpenRouter 缓存支持：启用详细usage统计以获取缓存信息
            # 检查是否为OpenRouter（通过base_url判断）
            if self.model_cfg is not None:
                base_url = self.model_cfg.get("base_url", "")
                if "openrouter.ai" in base_url.lower():
                    # 为OpenRouter启用详细usage统计
                    if "extra_body" not in create_kwargs:
                        create_kwargs["extra_body"] = {}
                    create_kwargs["extra_body"]["usage"] = {"include": True}
                    logger.debug(f"[Responsor] OpenRouter检测，启用详细usage统计以获取缓存信息")

            response = client.chat.completions.create(**create_kwargs)
            return response
        except Exception as e:
            logger.warning(f"{e}")
            if retry_times > 0:
                retry_times -= 1
                time.sleep(3)
                logger.warning(f"开始第{3 - retry_times}次重试")
                return self.get_response_openai(messages, retry_times, **kwargs)

            logger.error(f"获取AI回复失败！详情：{e}")
            return None

    def get_response_ollama(self, messages: List[Dict[str, str]], retry_times: int = 3, **kwargs):
        """
        调用Ollama本地API进行问答，自动处理常用参数和异常重试

        :param messages: 聊天消息历史，格式 [{'role': 'user', 'content': '你好'}]
        :param retry_times: 重试次数

        :key model_cfg: Ollama模型参数
        :key tool_cfg: 相关插件参数，按需处理
        :return: 回复内容或None
        """
        if kwargs.get("model_cfg"):
            self.change_model_cfg(model_cfg=kwargs.get("model_cfg"))
        if kwargs.get("tool_cfg"):
            self.change_tool_cfg(new_tool_cfg=kwargs.get("tool_cfg"))

        try:
            (
                model, temperature,
                max_tokens,
                top_p,
                frequency_penalty,
                presence_penalty,
                stop,
                tools_name,
                tools_description,
                tools
            ) = self._analys_cfg(self.model_cfg, self.tool_cfg)

            # 构建 Ollama options（仅在存在值时设置）
            options = {}
            if temperature is not None:
                options["temperature"] = temperature
            if top_p is not None:
                options["top_p"] = top_p
            # OpenAI 风格的 max_tokens 映射为 Ollama 的 num_predict
            if max_tokens is not None:
                options["num_predict"] = max_tokens
            # stop 列表
            if stop:
                options["stop"] = stop

            # 其它常见可选项可按需从 kwargs 中透传（如 seed、num_ctx、repeat_penalty、min_p 等）
            # 例如：
            for k in ("seed", "num_ctx", "repeat_penalty", "min_p"):
                v = kwargs.get(k)
                if v is not None:
                    options[k] = v

            # 先获取跨进程文件锁，再获取线程锁，确保系统范围内的互斥
            with _FileLock(self._ollama_proc_lock_name, timeout=600, poll_interval=0.25):
                with self._ollama_lock:
                    chat_kwargs = {
                        "model": model,
                        "messages": messages,
                        # 不使用流式，便于上层整合
                        # "stream": False,  # 如有需要可放开或由 kwargs 控制
                    }

                    # 仅当 options 非空时再传入，避免覆盖默认值
                    if options:
                        chat_kwargs["options"] = options

                    # 清理 None/空列表的 tools 传参
                    if tools:
                        chat_kwargs["tools"] = tools

                    # 不传 tool_choice（当前 ollama-python 对该参数不兼容），如需尝试可用 kwargs 显式控制并降级
                    tool_choice = kwargs.get("tool_choice")
                    if tool_choice is not None:
                        try:
                            chat_kwargs_with_choice = dict(chat_kwargs)
                            chat_kwargs_with_choice["tool_choice"] = tool_choice
                            completion = ollama.chat(**chat_kwargs_with_choice)
                        except TypeError as te:
                            # 回退：SDK 不支持 tool_choice，去掉该参数重试
                            if "unexpected keyword argument 'tool_choice'" in str(te):
                                completion = ollama.chat(**chat_kwargs)
                            else:
                                raise
                    else:
                        completion = ollama.chat(**chat_kwargs)

            return completion
        except Exception as e:
            logger.warning(f"{e}")
            if retry_times > 0:
                retry_times -= 1
                time.sleep(3)
                logger.warning(f"开始第{3 - retry_times}次重试")
                return self.get_response_ollama(messages, retry_times, **kwargs)
            logger.error(f"获取AI回复失败！详情：{e}")
            return None

    def get_response(self, messages: List[Dict[str, str]], pure_llm_retry_times: int = 3,
                     tool_call_retry_times: int = 3, return_response: bool = False, **kwargs):
        """
        集成 ollama 和 openai，并默认提供工具调用错误的重试（为0则不考虑工具）
        :param messages: 标准格式的上下文
        :param pure_llm_retry_times: llm 出错的重试次数，比如网络错误什么的
        :param tool_call_retry_times: tool_call 不存在于返回中的时候的重试次数，为0则不理会tool_call(也不会警告，适用于确实不用工具的场景)
        :param return_response: True 则返回完整的 response, 否则返回已经解析提取的 message
        :key model_cfg: Ollama模型参数
        :key tool_cfg: 相关插件参数，按需处理
        :return: response 或者 response 中的 message
        """
        model_cfg_kwarg = kwargs.get("model_cfg")
        if model_cfg_kwarg is not None:
            self.change_model_cfg(model_cfg=model_cfg_kwarg)

        tool_cfg_kwarg = kwargs.get("tool_cfg")
        if tool_cfg_kwarg is not None:
            self.change_tool_cfg(new_tool_cfg=tool_cfg_kwarg)

        # 根据是否配置了工具，决定是否启用 tool_call 的重试
        enable_tool = bool(
            self.tool_cfg and isinstance(self.tool_cfg.get("tools"), list) and 
            isinstance(self.tool_cfg.get("tools"), list) and len(self.tool_cfg.get("tools", [])) > 0)
        effective_tool_retries = tool_call_retry_times if enable_tool else 0

        for i in range(effective_tool_retries + 1):
            if self.model_cfg is not None and self.model_cfg.get("std") == "ollama":
                response = self.get_response_ollama(messages, retry_times=pure_llm_retry_times, **kwargs)
                message = response.get('message') if response else None
            elif self.model_cfg is not None and self.model_cfg.get("std") == "openai":
                response = self.get_response_openai(messages, retry_times=pure_llm_retry_times, **kwargs)
                message = response.choices[0].message if response and hasattr(response, 'choices') else None
            else:
                model_std = self.model_cfg.get("std") if self.model_cfg else "unknown"
                logger.error(f"不支持的模型标准: {model_std}")
                raise ValueError(f"不支持的模型标准: {model_std}")

            if not (response or message):
                try:
                    # 并不是所有的 logger 都有这个 error_with_stack 功能
                    logger.error_with_stack(f"llm 出错，未返回任何值。")
                except Exception:
                    logger.error(f"llm 出错，未返回任何值。")
                raise RuntimeError(f"llm 出错，未返回任何值")

            # 仅在启用工具时才检查 tool_calls 并触发重试
            if enable_tool:
                if isinstance(message, dict):
                    tool_calls = message.get('tool_calls')
                else:
                    tool_calls = getattr(message, 'tool_calls', None)

                if not tool_calls:
                    if effective_tool_retries == 0:
                        logger.debug(f"{response=}")
                        return response if return_response else message
                    else:
                        logger.warning(f"未检测到工具调用，大模型回复详情：{response}, 第{i + 1}次工具重试开始")
                        continue
                else:
                    if i != 0:
                        logger.info(f"第{i}次 tool_call 重试成功")
                    logger.debug(f"{response=}")
                    return response if return_response else message
            else:
                # 未启用工具，直接返回
                logger.debug(f"{response=}")
                return response if return_response else message

        logger.error(f"{effective_tool_retries}次工具重试均失败")
        raise RuntimeError(f"工具调用未检测到且重试失败：共重试 {effective_tool_retries} 次")