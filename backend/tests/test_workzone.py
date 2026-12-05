# 施工区交接看板：分段放行、并发领办与养护方案派工的端到端领域测试
from concurrent.futures import ThreadPoolExecutor

import pytest

from app.services import roadway
from app.services.repair import RepairService
from app.services.workzone import (
    CLAIMS,
    DISPATCH,
    RELEASES,
    WORKZONES,
    WorkzoneService,
)
from app.store import store


@pytest.fixture()
def service():
    """每个用例使用独立的临时数据库，互不污染。"""
    store.path.unlink(missing_ok=True)
    store.init_schema()
    svc = WorkzoneService()
    east = svc.create_workzone(
        {
            "施工区编号": "WZ-K12-E",
            "施工区名称": "K12东行封闭",
            "方向": "东行",
            "起点桩号": "K12+000",
            "终点桩号": "K12+300",
            "负责人": "复查员甲",
        }
    )
    west = svc.create_workzone(
        {
            "施工区编号": "WZ-K12-W",
            "施工区名称": "K12西行封闭",
            "方向": "西行",
            "起点桩号": "K12+000",
            "终点桩号": "K12+300",
            "负责人": "复查员甲",
        }
    )
    return svc, east["id"], west["id"]


class TestStakeAndInterval:
    def test_parse_and_format(self):
        assert roadway.parse_stake("K12+300") == 12300
        assert roadway.format_stake(12300) == "K12+300"
        assert roadway.parse_range("K12+000", "K12+100") == (12000, 12100)

    def test_invalid_stake(self):
        with pytest.raises(ValueError):
            roadway.parse_stake("K12-300")
        with pytest.raises(ValueError):
            roadway.parse_range("K12+200", "K12+100")

    def test_adjacent_boundary_counted_once(self):
        # 首尾相接的两段合并后只有 200 米，交接点不形成额外工段。
        merged = roadway.merge([(12000, 12100), (12100, 12200)])
        assert merged == [(12000, 12200)]
        assert roadway.total_length(merged) == 200
        assert roadway.overlaps((12000, 12100), (12100, 12200)) is False

    def test_subtract(self):
        left = roadway.subtract([(12000, 12300)], [(12050, 12100), (12100, 12150)])
        assert left == [(12000, 12050), (12150, 12300)]
        assert roadway.total_length(left) == 200


class TestReleaseBoard:
    def test_first_release_keeps_200_pending_and_west_closed(self, service):
        svc, east_id, west_id = service
        result = svc.record_release(
            east_id, {"放行起点": "K12+000", "放行终点": "K12+100", "复查员": "复查员甲"}
        )
        assert result["放行"]["放行长度"] == 100
        board = svc.board(east_id)
        assert board["已放行长度"] == 100
        assert board["待领长度"] == 200
        assert board["施工区"]["看板状态"] == "分段放行"
        assert [item["区间"] for item in board["尚待处置段"]] == ["K12+100～K12+300"]
        assert board["长度守恒"] is True
        # 同桩号反向车道不跟着放行，仍完整留在看板。
        west_board = svc.board(west_id)
        assert west_board["已放行长度"] == 0
        assert west_board["待领长度"] == 300

    def test_second_adjacent_release_leaves_100_without_extra_section(self, service):
        svc, east_id, _ = service
        svc.record_release(east_id, {"放行起点": "K12+000", "放行终点": "K12+100"})
        second = svc.record_release(
            east_id, {"放行起点": "K12+100", "放行终点": "K12+200", "复查员": "复查员乙"}
        )
        assert second["待领长度"] == 100
        board = svc.board(east_id)
        # 两次放行首尾相接，合并成一段 K12+000～K12+200，边界 K12+100 不重复计入。
        assert [item["区间"] for item in board["放行段"]] == ["K12+000～K12+200"]
        assert board["已放行长度"] == 200
        assert [item["区间"] for item in board["尚待处置段"]] == ["K12+200～K12+300"]

    def test_duplicate_and_out_of_range_release_rejected(self, service):
        svc, east_id, _ = service
        svc.record_release(east_id, {"放行起点": "K12+000", "放行终点": "K12+100"})
        with pytest.raises(ValueError, match="不能重复登记放行"):
            svc.record_release(east_id, {"放行起点": "K12+050", "放行终点": "K12+080"})
        with pytest.raises(ValueError, match="封闭范围"):
            svc.record_release(east_id, {"放行起点": "K12+250", "放行终点": "K12+350"})

    def test_opposite_direction_same_stake_independent(self, service):
        svc, east_id, west_id = service
        svc.record_release(east_id, {"放行起点": "K12+000", "放行终点": "K12+100"})
        # 西行同桩号仍是封闭段，可独立放行。
        result = svc.record_release(west_id, {"放行起点": "K12+000", "放行终点": "K12+050"})
        assert result["放行"]["方向"] == "西行"
        assert svc.board(west_id)["已放行长度"] == 50


class TestClaim:
    def test_claim_only_pending_stakes(self, service):
        svc, east_id, _ = service
        svc.record_release(east_id, {"放行起点": "K12+000", "放行终点": "K12+100"})
        with pytest.raises(ValueError, match="已放行或已被领办"):
            svc.register_claim(east_id, {"领办起点": "K12+050", "领办终点": "K12+150",
                                        "工长": "工长甲"})
        result = svc.register_claim(
            east_id, {"领办起点": "K12+100", "领办终点": "K12+300", "工长": "工长甲"}
        )
        assert result["领办"]["实领长度"] == 200
        assert result["领办"]["实领桩号"] == "K12+100～K12+300"
        assert result["待领长度"] == 0

    def test_concurrent_claims_only_one_wins_overlap(self, service):
        svc, east_id, _ = service
        svc.record_release(east_id, {"放行起点": "K12+000", "放行终点": "K12+100"})

        def claim(foreman):
            try:
                return svc.register_claim(
                    east_id,
                    {"领办起点": "K12+100", "领办终点": "K12+300", "工长": foreman},
                )
            except ValueError as exc:
                return str(exc)

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(claim, ["工长甲", "工长乙"]))
        successes = [item for item in outcomes if isinstance(item, dict)]
        failures = [item for item in outcomes if isinstance(item, str)]
        assert len(successes) == 1
        assert len(failures) == 1
        board = svc.board(east_id)
        assert board["已领办长度"] == 200
        assert board["待领长度"] == 0

    def test_adjacent_claims_split_without_double_count(self, service):
        svc, east_id, _ = service
        svc.register_claim(east_id, {"领办起点": "K12+000", "领办终点": "K12+100",
                                    "工长": "工长甲"})
        with pytest.raises(ValueError):
            svc.register_claim(east_id, {"领办起点": "K12+090", "领办终点": "K12+150",
                                        "工长": "工长乙"})
        second = svc.register_claim(east_id, {"领办起点": "K12+100", "领办终点": "K12+200",
                                             "工长": "工长乙"})
        assert second["领办"]["实领长度"] == 100
        board = svc.board(east_id)
        assert board["已领办长度"] == 200
        assert board["待领长度"] == 100

    def test_strict_reject_vs_auto_trim_after_late_release(self, service):
        svc, east_id, _ = service
        # 工长在 200 米仍待处置时打开（申请）剩余 200 米。
        svc.record_release(east_id, {"放行起点": "K12+000", "放行终点": "K12+100"})
        # 提交前复查员又放开相邻 100 米。
        svc.record_release(east_id, {"放行起点": "K12+100", "放行终点": "K12+200"})
        # 严格模式：退回有变化的选择，回执里给出可领/需退回部分供重新领取。
        with pytest.raises(ValueError) as exc_info:
            svc.register_claim(
                east_id,
                {"领办起点": "K12+100", "领办终点": "K12+300", "工长": "工长甲"},
            )
        message = str(exc_info.value)
        assert "请重新领取" in message
        assert "K12+200～K12+300" in message
        # 自动裁剪模式：只给实际仍待处置的 100 米发放新领办。
        trimmed = svc.register_claim(
            east_id,
            {"领办起点": "K12+100", "领办终点": "K12+300", "工长": "工长甲"},
            auto_trim=True,
        )
        assert trimmed["领办"]["实领桩号"] == "K12+200～K12+300"
        assert trimmed["领办"]["实领长度"] == 100
        assert trimmed["裁退范围"] == "K12+100～K12+200"
        assert trimmed["待领长度"] == 0

    def test_release_correcting_claim_boundary_marks_stale(self, service):
        svc, east_id, _ = service
        claim = svc.register_claim(
            east_id, {"领办起点": "K12+100", "领办终点": "K12+300", "工长": "工长甲"}
        )
        result = svc.record_release(
            east_id, {"放行起点": "K12+100", "放行终点": "K12+200", "复查员": "复查员甲"}
        )
        assert claim["领办"]["id"] in result["更正领办编号"]
        board = svc.board(east_id)
        # 被更正的领办整单失效、不再计入已领线段；除放行段外，未领过的
        # K12+000～K12+100 与剩余 K12+200～K12+300 一并回到看板，共 200 米。
        assert board["已领办长度"] == 0
        assert board["待领长度"] == 200
        assert [item["区间"] for item in board["尚待处置段"]] == [
            "K12+000～K12+100", "K12+200～K12+300",
        ]
        assert len(board["待更正领办"]) == 1
        stale = store.rows(CLAIMS)[0]
        assert stale["领办状态"] == "待更正"
        # 工长就剩余 100 米重新领取成功，且已放行段不能再安排封闭作业。
        reclaimed = svc.register_claim(
            east_id, {"领办起点": "K12+200", "领办终点": "K12+300", "工长": "工长甲"}
        )
        assert reclaimed["领办"]["实领长度"] == 100
        with pytest.raises(ValueError, match="已放行"):
            svc.register_claim(east_id, {"领办起点": "K12+150", "领办终点": "K12+180",
                                        "工长": "工长乙"})


class TestDispatchAndRepair:
    def test_claim_syncs_to_dispatch_and_released_range_excluded(self, service):
        svc, east_id, _ = service
        svc.record_release(east_id, {"放行起点": "K12+000", "放行终点": "K12+100"})
        claim = svc.register_claim(
            east_id, {"领办起点": "K12+100", "领办终点": "K12+300", "工长": "工长甲"}
        )
        dispatch = svc.dispatch_list()
        assert len(dispatch["待派工"]) == 1
        pending = dispatch["待派工"][0]
        assert pending["实领桩号"] == "K12+100～K12+300"
        assert pending["待派长度"] == 200
        # 派工清单项与放行段不相交。
        assert "K12+000～K12+100" not in pending["实领桩号"]
        assert claim["派工"]["派工编号"] == pending["派工编号"]

    def test_register_repair_takes_stakes_from_claim(self, service):
        svc, east_id, _ = service
        svc.record_release(east_id, {"放行起点": "K12+000", "放行终点": "K12+100"})
        claim = svc.register_claim(
            east_id, {"领办起点": "K12+100", "领办终点": "K12+300", "工长": "工长甲"}
        )
        registered = svc.register_repair(
            {"领办编号": claim["领办"]["领办编号"], "病害类型": "车辙", "处置措施": "铣刨重铺"}
        )
        plan = registered["方案"]
        assert plan["实领桩号"] == "K12+100～K12+300"
        assert plan["施工区编号"] == "WZ-K12-E"
        assert plan["status"] == "草稿"
        # 派工项转为已派工并关联方案。
        assert registered["派工"]["派工状态"] == "已派工"
        assert registered["派工"]["关联方案编号"] == plan["方案编号"]
        assert svc.dispatch_list()["待派工"] == []
        # 同一领办不能重复登记。
        with pytest.raises(ValueError, match="已派工"):
            svc.register_repair({"领办编号": claim["领办"]["领办编号"]})

    def test_repair_confirm_validates_claimed_stakes(self, service):
        svc, east_id, _ = service
        claim = svc.register_claim(
            east_id, {"领办起点": "K12+000", "领办终点": "K12+200", "工长": "工长甲"}
        )
        registered = svc.register_repair(
            {"领办编号": claim["领办"]["领办编号"], "病害类型": "坑槽", "处置措施": "冷补"}
        )
        plan_id = registered["方案"]["id"]
        repair_service = RepairService()
        # 确认前复查员放开了方案范围里的一段。
        svc.record_release(east_id, {"放行起点": "K12+100", "放行终点": "K12+200"})
        result, message = repair_service.run_action(plan_id, "方案确认")
        assert result is None
        assert "已放行" in message
        plan = repair_service.get_entry(plan_id)
        assert plan["status"] == "草稿"

    def test_confirmed_repair_scope_matches_board_claimed_section(self, service):
        svc, east_id, _ = service
        svc.record_release(east_id, {"放行起点": "K12+000", "放行终点": "K12+100"})
        claim = svc.register_claim(
            east_id, {"领办起点": "K12+100", "领办终点": "K12+300", "工长": "工长甲"}
        )
        registered = svc.register_repair(
            {"领办编号": claim["领办"]["领办编号"], "病害类型": "裂缝", "处置措施": "灌缝"}
        )
        plan_id = registered["方案"]["id"]
        confirmed, message = RepairService().run_action(plan_id, "方案确认")
        assert confirmed is not None
        assert confirmed["status"] == "已确认"
        board = svc.board(east_id)
        # 两处可核对：方案处置范围与看板已领线段一致，且都不含已放行段。
        assert confirmed["实领桩号"] == board["已领线段"][0]["区间"]
        released_text = "、".join(item["区间"] for item in board["放行段"])
        assert released_text not in confirmed["实领桩号"]
        assert confirmed["实领桩号"] == "K12+100～K12+300"

    def test_stale_claim_cannot_register_repair(self, service):
        svc, east_id, _ = service
        claim = svc.register_claim(
            east_id, {"领办起点": "K12+000", "领办终点": "K12+200", "工长": "工长甲"}
        )
        svc.record_release(east_id, {"放行起点": "K12+000", "放行终点": "K12+100"})
        with pytest.raises(ValueError, match="失效"):
            svc.register_repair({"领办编号": claim["领办"]["领办编号"]})
        # 对应待派工项被移出待派清单。
        dispatch = svc.dispatch_list()
        assert dispatch["待派工"] == []
        assert len(dispatch["待更正"]) == 1


class TestFullScenario:
    def test_handover_story_end_to_end(self, service):
        svc, east_id, west_id = service
        # 东行原封闭 K12+000～K12+300，先放开前 100 米，待领 200 米。
        svc.record_release(east_id, {"放行起点": "K12+000", "放行终点": "K12+100"})
        assert svc.board(east_id)["待领长度"] == 200
        # 西行同段仍完整留在看板。
        assert svc.board(west_id)["待领长度"] == 300
        # 再放开东行相邻 100 米，只剩 100 米待领，交接点不形成额外工段。
        svc.record_release(east_id, {"放行起点": "K12+100", "放行终点": "K12+200"})
        board = svc.board(east_id)
        assert board["待领长度"] == 100
        assert len(board["放行段"]) == 1
        # 工长按旧的 200 米提交领办，严格模式退回，自动裁剪只发剩余 100 米。
        with pytest.raises(ValueError):
            svc.register_claim(
                east_id, {"领办起点": "K12+100", "领办终点": "K12+300", "工长": "工长甲"}
            )
        claim = svc.register_claim(
            east_id,
            {"领办起点": "K12+100", "领办终点": "K12+300", "工长": "工长甲"},
            auto_trim=True,
        )
        assert claim["领办"]["实领桩号"] == "K12+200～K12+300"
        # 保存原拟养护范围（K12+100～K12+300）时，实领桩号仍只来自领办清单。
        registered = svc.register_repair(
            {"领办编号": claim["领办"]["领办编号"], "病害类型": "车辙", "处置措施": "罩面"}
        )
        assert registered["方案"]["实领桩号"] == "K12+200～K12+300"
        # 方案确认通过，处置范围与看板已领线段一致，均未安排已放行段。
        confirmed, _ = RepairService().run_action(registered["方案"]["id"], "方案确认")
        assert confirmed["status"] == "已确认"
        final_board = svc.board(east_id)
        assert confirmed["实领桩号"] == final_board["已领线段"][0]["区间"]
        assert final_board["放行段"][0]["区间"] == "K12+000～K12+200"
        assert final_board["长度守恒"] is True
        # 集合内没有把已放行段写进任何派工项。
        for row in store.rows(DISPATCH):
            assert "K12+000～K12+100" not in row["实领桩号"]
            assert "K12+100～K12+200" not in row["实领桩号"]
        # 看板集合自洽：放行 + 已领 + 待领 = 封闭总长。
        assert (
            final_board["已放行长度"] + final_board["已领办长度"] + final_board["待领长度"]
            == 300
        )
        # 西行全程未受影响。
        assert svc.board(west_id)["待领长度"] == 300
        assert len(store.rows(WORKZONES)) == 2
        assert len(store.rows(RELEASES)) == 2
        assert all(row["方向"] == "东行" for row in store.rows(RELEASES))
