"""车辙测量领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class RutService(BaseModuleService):
    MODULE = "rut"
    ENTITY = "车辙"
    OPERATION_TERM = "车辙确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["车辙编号", "车辙深度", "车辙宽度", "测量日期", "负责人", "附注"]
    REQUIRED_FIELDS = ["车辙编号", "车辙深度", "车辙宽度"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"车辙确认": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
