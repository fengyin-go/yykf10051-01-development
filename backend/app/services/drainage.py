"""排水设施领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class DrainageService(BaseModuleService):
    MODULE = "drainage"
    ENTITY = "排水设施"
    OPERATION_TERM = "设施确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["设施编号", "设施类型", "堵塞程度", "疏通记录", "负责人", "附注"]
    REQUIRED_FIELDS = ["设施编号", "设施类型", "堵塞程度"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"设施确认": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
