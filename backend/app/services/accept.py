"""完工验收领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class AcceptService(BaseModuleService):
    MODULE = "accept"
    ENTITY = "完工验收"
    OPERATION_TERM = "验收确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["验收编号", "养护方案", "验收日期", "验收结论", "负责人", "附注"]
    REQUIRED_FIELDS = ["验收编号", "养护方案", "验收日期"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"验收确认": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
