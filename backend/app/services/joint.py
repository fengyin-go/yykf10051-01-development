"""接缝检查领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class JointService(BaseModuleService):
    MODULE = "joint"
    ENTITY = "接缝"
    OPERATION_TERM = "接缝确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["接缝编号", "接缝类型", "嵌缝料状态", "渗水情况", "负责人", "附注"]
    REQUIRED_FIELDS = ["接缝编号", "接缝类型", "嵌缝料状态"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"接缝确认": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
