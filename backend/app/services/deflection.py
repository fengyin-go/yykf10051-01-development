"""弯沉检测领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class DeflectionService(BaseModuleService):
    MODULE = "deflection"
    ENTITY = "弯沉"
    OPERATION_TERM = "弯沉确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["弯沉编号", "弯沉数值", "加载轴重", "温度校正", "负责人", "附注"]
    REQUIRED_FIELDS = ["弯沉编号", "弯沉数值", "加载轴重"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"弯沉确认": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
