"""抗滑检测领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class SkidService(BaseModuleService):
    MODULE = "skid"
    ENTITY = "抗滑检测"
    OPERATION_TERM = "抗滑确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["检测编号", "摆式摩擦值", "检测速度", "路面状态", "负责人", "附注"]
    REQUIRED_FIELDS = ["检测编号", "摆式摩擦值", "检测速度"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"抗滑确认": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
