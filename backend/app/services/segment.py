"""路段划分领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class SegmentService(BaseModuleService):
    MODULE = "segment"
    ENTITY = "路段"
    OPERATION_TERM = "路段确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["路段编号", "起点桩号", "终点桩号", "车道数量", "负责人", "附注"]
    REQUIRED_FIELDS = ["路段编号", "起点桩号", "终点桩号"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"路段确认": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
