"""纹理检测领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class TextureService(BaseModuleService):
    MODULE = "texture"
    ENTITY = "纹理"
    OPERATION_TERM = "纹理确认"
    ACTION_HOLD = None
    LIST_FIELDS = ["纹理编号", "构造深度", "摩擦系数", "检测方法", "负责人", "附注"]
    REQUIRED_FIELDS = ["纹理编号", "构造深度", "摩擦系数"]
    STATUS_ORDER = ["草稿", "待确认", "已确认", "已撤回"]
    ACTION_RULES = {"纹理确认": "已确认", "提交确认": "待确认", "撤回记录": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回记录"]
