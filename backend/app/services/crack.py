"""裂缝记录领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class CrackService(BaseModuleService):
    MODULE = "crack"
    ENTITY = "裂缝"
    OPERATION_TERM = "裂缝确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["裂缝编号", "裂缝类型", "裂缝长度", "裂缝宽度", "负责人", "附注"]
    REQUIRED_FIELDS = ["裂缝编号", "裂缝类型", "裂缝长度"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"裂缝确认": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
