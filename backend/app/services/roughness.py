"""平整度测量领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class RoughnessService(BaseModuleService):
    MODULE = "roughness"
    ENTITY = "平整度"
    OPERATION_TERM = "平整确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["测量编号", "IRI值", "测量长度", "评定结果", "负责人", "附注"]
    REQUIRED_FIELDS = ["测量编号", "IRI值", "测量长度"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"平整确认": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
