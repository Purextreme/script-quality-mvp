import json
from pathlib import Path
from typing import Any

import streamlit as st
from dotenv import load_dotenv
from os import getenv

from src.config_manager import PROMPT_ROLES, get_prompt_config, load_config, save_config, set_prompt_config
from src.judge import build_anonymous_candidates, run_judges
from src.prompts import get_default_prompt, get_effective_prompt
from src.storage import create_run_dir, save_run_artifacts
from src.workflow import run_baselines, run_team_ai, test_model

PROMPT_LABELS = {
    "drafter": "Drafter / 中书：脚本起草官",
    "reviewer": "Reviewer / 门下：逻辑审核官",
    "refiner": "Refiner / 尚书：修正细化官",
    "baseline": "Baseline：单模型直接出稿",
    "judge": "Judge：匿名评分官",
}

PRODUCT_PRESETS = {
    "充电宝": {
        "product_name": "轻薄磁吸充电宝 10000mAh",
        "product_info": "一款适合日常通勤和短途旅行使用的轻薄磁吸充电宝，支持手机背部磁吸充电，也支持 USB-C 有线输入输出。机身小巧，方便放入口袋或随身包。自带电量数字显示屏，可以清楚看到剩余电量。",
        "selling_points_text": "\n".join(
            [
                "10000mAh 容量，满足一天补电需求",
                "磁吸无线充电，边走边充更方便",
                "USB-C 双向快充，兼容更多设备",
                "数字电量显示，剩余电量一目了然",
                "轻薄便携，适合通勤和旅行",
            ]
        ),
        "target_audience": "经常外出、通勤、旅行、手机重度使用者",
        "platform": "抖音 / 小红书",
        "video_duration": "30 秒",
        "style": "真实生活场景，节奏快，突出便携和应急补电",
        "constraints_text": "\n".join(
            [
                "不要夸大续航",
                "不要出现不支持的快充协议",
                "不要宣称可给所有设备满速充电",
            ]
        ),
        "shot_count": 8,
    },
    "数据线": {
        "product_name": "耐弯折 100W USB-C 数据线",
        "product_info": "一款 USB-C to USB-C 数据线，支持最高 100W 快充和数据传输。线材采用加粗编织外被，接头处做了加固处理，适合手机、平板、笔记本等设备日常充电使用。长度 1.5 米，兼顾桌面和床边使用。",
        "selling_points_text": "\n".join(
            [
                "最高支持 100W 快充",
                "编织线身，更耐拉扯和弯折",
                "加固接头，减少断裂风险",
                "1.5 米长度，使用场景更灵活",
                "兼容手机、平板和部分笔记本",
            ]
        ),
        "target_audience": "数码用户、办公室人群、学生、经常需要多设备充电的人",
        "platform": "抖音 / 视频号",
        "video_duration": "25 秒",
        "style": "测评感、实拍演示、对比普通数据线",
        "constraints_text": "\n".join(
            [
                "不要承诺所有设备都能达到 100W",
                "不要做破坏性极端测试",
                "不要出现虚假数据传输速度",
            ]
        ),
        "shot_count": 7,
    },
    "手机壳": {
        "product_name": "防摔透明手机壳",
        "product_info": "一款透明手机保护壳，主打防摔、防刮和展示手机原色。四角有加厚缓冲设计，边框略高于屏幕和镜头，能减少日常磕碰造成的损伤。壳体轻薄，握持不笨重，适合喜欢简洁风格的用户。",
        "selling_points_text": "\n".join(
            [
                "透明设计，保留手机原本颜色",
                "四角加厚缓冲，提升日常防摔保护",
                "镜头和屏幕边缘加高，减少刮擦",
                "轻薄手感，不明显增加厚度",
                "简洁百搭，适合日常通勤使用",
            ]
        ),
        "target_audience": "新手机用户、学生、上班族、喜欢透明简洁风格的人",
        "platform": "小红书 / 抖音",
        "video_duration": "30 秒",
        "style": "干净清爽，偏种草，突出细节和日常保护",
        "constraints_text": "\n".join(
            [
                "不要宣称绝对摔不坏",
                "不要做高空跌落夸张演示",
                "不要暗示可以替代专业防护设备",
            ]
        ),
        "shot_count": 8,
    },
}

INPUT_FIELD_KEYS = [
    "product_name",
    "product_info",
    "selling_points_text",
    "target_audience",
    "platform",
    "video_duration",
    "style",
    "constraints_text",
    "shot_count",
]


def main() -> None:
    load_dotenv()
    st.set_page_config(page_title="Script Quality MVP", layout="wide")
    st.title("多模型脚本质检 MVP")

    ensure_state()
    config = st.session_state["config"]

    tab_config, tab_prompts, tab_input, tab_run, tab_results, tab_history = st.tabs(
        ["模型配置", "Prompt 面板", "输入需求", "运行任务", "结果查看", "历史记录 / 导出"]
    )

    with tab_config:
        endpoint, api_key, models, generation, app_config = render_config_panel(config)
    with tab_prompts:
        render_prompt_panel()
    with tab_input:
        user_input = render_input_panel()
    with tab_run:
        render_run_buttons(endpoint, api_key, models, generation, app_config, user_input, get_current_prompt_config())
    with tab_results:
        render_results()
    with tab_history:
        render_history_panel(app_config)


def ensure_state() -> None:
    if "config" not in st.session_state:
        st.session_state["config"] = load_config()

    defaults = {
        "team_result": None,
        "baseline_results": [],
        "judge_result": None,
        "last_report": "",
        "last_run_dir": "",
        "model_test_results": [],
        "latest_run_result": None,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value
    for role in PROMPT_ROLES:
        prompt_key = f"prompt_{role}"
        if prompt_key not in st.session_state:
            st.session_state[prompt_key] = get_effective_prompt(role, get_prompt_config(st.session_state["config"], role))


def render_config_panel(config: dict[str, Any]):
    st.header("1. 模型配置")
    api = config.get("api", {})
    model_config = config.get("models", {})
    team_config = model_config.get("team_ai", {})
    generation_config = config.get("generation", {})
    app_config = config.get("app", {})

    with st.container(border=True):
        endpoint = st.text_input("endpoint", value=api.get("endpoint", "https://openrouter.ai/api/v1/chat/completions"))
        env_key = getenv("OPENROUTER_API_KEY", "")
        api_key = st.text_input("API key", value=env_key, type="password", help="仅用于本次运行，不会保存到 config.yaml。")

        col1, col2, col3 = st.columns(3)
        with col1:
            drafter = st.text_input("drafter model", value=team_config.get("drafter", ""))
            baseline_1 = st.text_input("baseline model 1", value=_list_get(model_config.get("baselines", []), 0))
            judge_1 = st.text_input("judge model 1", value=_list_get(model_config.get("judges", []), 0))
        with col2:
            reviewer = st.text_input("reviewer model", value=team_config.get("reviewer", ""))
            baseline_2 = st.text_input("baseline model 2", value=_list_get(model_config.get("baselines", []), 1))
            judge_2 = st.text_input("judge model 2", value=_list_get(model_config.get("judges", []), 1))
        with col3:
            refiner = st.text_input("refiner model", value=team_config.get("refiner", ""))
            st.write("")
            judge_3 = st.text_input("judge model 3", value=_list_get(model_config.get("judges", []), 2))

        gen_col1, gen_col2, gen_col3 = st.columns(3)
        with gen_col1:
            temperature = st.number_input("temperature", min_value=0.0, max_value=2.0, value=float(generation_config.get("temperature", 0.7)), step=0.1)
        with gen_col2:
            max_tokens = st.number_input("max_tokens", min_value=1, value=int(generation_config.get("max_tokens", 4000)), step=100)
        with gen_col3:
            timeout_seconds = st.number_input("timeout_seconds", min_value=1, value=int(generation_config.get("timeout_seconds", 120)), step=10)

        save_runs = st.checkbox("保存运行结果", value=bool(app_config.get("save_runs", True)))
        output_dir = st.text_input("output_dir", value=app_config.get("output_dir", "runs"))

        models = {
            "team_ai": {"drafter": drafter, "reviewer": reviewer, "refiner": refiner},
            "baselines": [baseline_1, baseline_2],
            "judges": [judge_1, judge_2, judge_3],
        }
        generation = {
            "temperature": temperature,
            "max_tokens": int(max_tokens),
            "timeout_seconds": int(timeout_seconds),
            "max_revision_rounds": 1,
        }
        app_settings = {"save_runs": save_runs, "output_dir": output_dir}

        button_cols = st.columns(5)
        if button_cols[0].button("保存配置"):
            current_config = dict(st.session_state["config"])
            current_config.update(
                {
                    "api": {"endpoint": endpoint},
                    "models": models,
                    "generation": generation,
                    "app": app_settings,
                }
            )
            st.session_state["config"] = current_config
            save_config(current_config)
            st.success("配置已保存，API key 未写入 config.yaml。")

        if button_cols[1].button("测试 Team AI 模型"):
            st.session_state.model_test_results = run_model_tests(
                [("drafter", drafter), ("reviewer", reviewer), ("refiner", refiner)],
                endpoint,
                api_key,
                generation,
            )
        if button_cols[2].button("测试 Baseline 模型"):
            st.session_state.model_test_results = run_model_tests(
                [("baseline 1", baseline_1), ("baseline 2", baseline_2)],
                endpoint,
                api_key,
                generation,
            )
        if button_cols[3].button("测试 Judge 模型"):
            st.session_state.model_test_results = run_model_tests(
                [("judge 1", judge_1), ("judge 2", judge_2), ("judge 3", judge_3)],
                endpoint,
                api_key,
                generation,
            )
        if button_cols[4].button("测试全部模型"):
            st.session_state.model_test_results = run_model_tests(
                [
                    ("drafter", drafter),
                    ("reviewer", reviewer),
                    ("refiner", refiner),
                    ("baseline 1", baseline_1),
                    ("baseline 2", baseline_2),
                    ("judge 1", judge_1),
                    ("judge 2", judge_2),
                    ("judge 3", judge_3),
                ],
                endpoint,
                api_key,
                generation,
            )

        if st.session_state.model_test_results:
            st.subheader("模型测试结果")
            st.dataframe(st.session_state.model_test_results, use_container_width=True)

    return endpoint, api_key, models, generation, app_settings


def render_prompt_panel() -> None:
    st.header("Prompt 面板")
    st.caption("为空时会自动使用内置默认 Prompt；保存后会写入 config.yaml，下次启动继续使用。")

    for role in PROMPT_ROLES:
        with st.expander(PROMPT_LABELS[role], expanded=False):
            st.text_area("系统提示词", height=360, key=f"prompt_{role}", label_visibility="collapsed")
            col1, col2 = st.columns(2)
            if col1.button("保存当前 Prompt", key=f"save_prompt_{role}"):
                save_prompt(role)
                st.success(f"{PROMPT_LABELS[role]} 已保存。")
            col2.button("恢复默认 Prompt", key=f"reset_prompt_{role}", on_click=reset_prompt_state, args=(role,))

    col1, col2 = st.columns(2)
    if col1.button("保存全部 Prompt"):
        for role in PROMPT_ROLES:
            save_prompt(role)
        st.success("全部 Prompt 已保存。")
    col2.button("恢复全部默认 Prompt", on_click=reset_all_prompt_state)


def render_input_panel() -> dict[str, Any]:
    st.header("2. 输入需求")
    with st.container(border=True):
        st.write("预设测试")
        preset_cols = st.columns(len(PRODUCT_PRESETS))
        for index, preset_name in enumerate(PRODUCT_PRESETS):
            if preset_cols[index].button(preset_name, key=f"preset_{preset_name}"):
                apply_product_preset(PRODUCT_PRESETS[preset_name])

        product_name = st.text_input("产品名称", key="product_name")
        product_info = st.text_area("产品资料", height=140, key="product_info")
        selling_points_text = st.text_area("核心卖点，每行一个", height=110, key="selling_points_text")

        col1, col2, col3 = st.columns(3)
        with col1:
            target_audience = st.text_input("目标受众", key="target_audience")
            platform = st.text_input("发布平台", key="platform")
        with col2:
            video_duration = st.text_input("视频时长", key="video_duration")
            style = st.text_input("风格方向", key="style")
        with col3:
            shot_count = st.number_input("分镜数量", min_value=1, max_value=100, value=10, step=1, key="shot_count")

        constraints_text = st.text_area("限制条件，每行一个", height=90, key="constraints_text")

    return {
        "product_name": product_name,
        "product_info": product_info,
        "selling_points": split_lines(selling_points_text),
        "target_audience": target_audience,
        "platform": platform,
        "video_duration": video_duration,
        "style": style,
        "constraints": split_lines(constraints_text),
        "shot_count": int(shot_count),
    }


def render_run_buttons(endpoint, api_key, models, generation, app_config, user_input, prompt_config) -> None:
    st.header("运行任务")
    col1, col2, col3 = st.columns(3)
    if col1.button("运行 Team AI", type="primary"):
        with st.status("Team AI 运行中", expanded=True) as status:
            team_result = run_team_ai(
                user_input=user_input,
                endpoint=endpoint,
                api_key=api_key,
                models=models["team_ai"],
                generation=generation,
                prompts=prompt_config,
                progress=st.write,
            )
            st.session_state.team_result = team_result
            st.session_state.latest_run_result = {"team_result": team_result}
            persist_if_needed(app_config, user_input, team_result, st.session_state.baseline_results, st.session_state.judge_result)
            status.update(label="Team AI 完成", state="complete")

    if col2.button("运行 Baseline"):
        with st.status("Baseline 运行中", expanded=True) as status:
            baselines = run_baselines(
                user_input=user_input,
                endpoint=endpoint,
                api_key=api_key,
                models=models["baselines"],
                generation=generation,
                prompts=prompt_config,
                progress=st.write,
            )
            st.session_state.baseline_results = baselines
            st.session_state.latest_run_result = {"baseline_results": baselines}
            persist_if_needed(app_config, user_input, st.session_state.team_result, baselines, st.session_state.judge_result)
            status.update(label="Baseline 完成", state="complete")

    if col3.button("运行完整对比"):
        with st.status("完整对比运行中", expanded=True) as status:
            team_result = run_team_ai(
                user_input=user_input,
                endpoint=endpoint,
                api_key=api_key,
                models=models["team_ai"],
                generation=generation,
                prompts=prompt_config,
                progress=st.write,
            )
            baselines = run_baselines(
                user_input=user_input,
                endpoint=endpoint,
                api_key=api_key,
                models=models["baselines"],
                generation=generation,
                prompts=prompt_config,
                progress=st.write,
            )
            candidates = build_anonymous_candidates(team_result, baselines)
            judge_result = run_judges(
                user_input=user_input,
                candidates=candidates,
                judge_models=models["judges"],
                endpoint=endpoint,
                api_key=api_key,
                generation=generation,
                prompts=prompt_config,
                progress=st.write,
            )
            st.session_state.team_result = team_result
            st.session_state.baseline_results = baselines
            st.session_state.judge_result = judge_result
            st.session_state.latest_run_result = {
                "team_result": team_result,
                "baseline_results": baselines,
                "judge_result": judge_result,
            }
            persist_if_needed(app_config, user_input, team_result, baselines, judge_result)
            status.update(label="完整对比完成", state="complete")


def render_results() -> None:
    st.header("结果查看")
    team_result = st.session_state.team_result
    baselines = st.session_state.baseline_results
    judge_result = st.session_state.judge_result

    if team_result:
        st.subheader("Team AI")
        steps = team_result.get("steps", {})
        render_step("初稿", steps.get("draft"), script_table=True)
        render_step("审核意见", steps.get("review"), review_table=True)
        render_step("修正版", steps.get("final"), script_table=True)

    if baselines:
        st.subheader("Baseline 输出")
        for index, baseline in enumerate(baselines, start=1):
            render_step(f"Baseline {index}", baseline, script_table=True)

    if judge_result:
        st.subheader("Judge 打分")
        st.dataframe(judge_result.get("summary", []), use_container_width=True)
        with st.expander("Judge 原始 JSON"):
            st.json(judge_result)

    if st.session_state.last_report:
        st.subheader("最终报告")
        st.markdown(st.session_state.last_report)
        st.subheader("导出")
        st.caption(f"最近保存目录：{st.session_state.last_run_dir}")
        st.download_button("下载 Markdown 报告", st.session_state.last_report, file_name="report.md", mime="text/markdown")
        export_payload = {
            "team_result": team_result,
            "baseline_results": baselines,
            "judge_result": judge_result,
        }
        st.download_button(
            "下载 JSON 结果",
            json.dumps(export_payload, ensure_ascii=False, indent=2),
            file_name="result.json",
            mime="application/json",
        )


def render_history_panel(app_config: dict[str, Any]) -> None:
    st.header("历史记录 / 导出")
    output_dir = Path(app_config.get("output_dir", "runs"))
    if not output_dir.exists():
        st.info("暂无 runs 目录。")
        return

    run_dirs = sorted([path for path in output_dir.iterdir() if path.is_dir()], reverse=True)
    if not run_dirs:
        st.info("暂无历史运行记录。")
        return

    selected = st.selectbox("选择运行记录", run_dirs, format_func=lambda path: path.name)
    if not selected:
        return

    st.caption(str(selected))
    report_path = selected / "report.md"
    if report_path.exists():
        report = read_text_file(report_path)
        st.subheader("Markdown report")
        st.markdown(report)
        st.download_button("下载 Markdown report", report, file_name=f"{selected.name}_report.md", mime="text/markdown")

    json_payload = load_run_json_files(selected)
    if json_payload:
        st.subheader("JSON 文件")
        st.json(json_payload)
        st.download_button(
            "下载历史 JSON",
            json.dumps(json_payload, ensure_ascii=False, indent=2),
            file_name=f"{selected.name}_result.json",
            mime="application/json",
        )


def render_step(title: str, step: dict[str, Any] | None, script_table: bool = False, review_table: bool = False) -> None:
    if not step:
        return
    with st.expander(title, expanded=True):
        if step.get("error"):
            st.error(step["error"])
        payload = step.get("parsed") or {}
        if step.get("api_success") and not step.get("json_success") and step.get("content"):
            with st.expander("查看模型原始输出", expanded=False):
                st.text(step["content"])
        if script_table and isinstance(payload, dict):
            shots = payload.get("shots") or []
            if shots:
                st.dataframe(shots, use_container_width=True)
        if review_table and isinstance(payload, dict):
            issues = payload.get("issues") or []
            shot_reviews = payload.get("shot_reviews") or []
            if issues:
                st.write("审核问题")
                st.dataframe(issues, use_container_width=True)
            if shot_reviews:
                st.write("分镜评分")
                st.dataframe(shot_reviews, use_container_width=True)
        st.json(payload if payload else step)


def run_model_tests(role_models, endpoint, api_key, generation) -> list[dict[str, Any]]:
    rows = []
    for role, model in role_models:
        if not model.strip():
            rows.append({"角色": role, "模型": model, "基础测试": "跳过", "JSON 测试": "跳过", "响应时间": 0, "错误信息": "model is empty"})
            continue
        rows.append(test_model(role=role, model=model, endpoint=endpoint, api_key=api_key, generation=generation))
    return rows


def persist_if_needed(app_config, user_input, team_result, baselines, judge_result) -> None:
    if not app_config.get("save_runs", True):
        return
    run_dir = create_run_dir(app_config.get("output_dir", "runs"))
    report = save_run_artifacts(
        run_dir=run_dir,
        user_input=user_input,
        team_result=team_result,
        baselines=baselines,
        judge_result=judge_result,
    )
    st.session_state.last_run_dir = str(run_dir)
    st.session_state.last_report = report


def split_lines(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if line.strip()]


def apply_product_preset(preset: dict[str, Any]) -> None:
    for key in INPUT_FIELD_KEYS:
        st.session_state[key] = preset.get(key, 10 if key == "shot_count" else "")


def get_current_prompt_config() -> dict[str, str]:
    return {role: st.session_state.get(f"prompt_{role}", "") for role in PROMPT_ROLES}


def save_prompt(role: str) -> None:
    config = set_prompt_config(st.session_state["config"], role, st.session_state.get(f"prompt_{role}", ""))
    st.session_state["config"] = config
    save_config(config)


def reset_prompt_state(role: str) -> None:
    st.session_state[f"prompt_{role}"] = get_default_prompt(role)


def reset_all_prompt_state() -> None:
    for role in PROMPT_ROLES:
        reset_prompt_state(role)


def read_text_file(path: Path) -> str:
    with open(path, "r", encoding="utf-8") as file:
        return file.read()


def load_run_json_files(run_dir: Path) -> dict[str, Any]:
    payload = {}
    for path in sorted(run_dir.glob("*.json")):
        try:
            with open(path, "r", encoding="utf-8") as file:
                payload[path.name] = json.load(file)
        except json.JSONDecodeError as exc:
            payload[path.name] = {"error": f"JSON parse error: {exc}"}
    return payload


def _list_get(values: list[Any], index: int) -> str:
    return values[index] if len(values) > index else ""


if __name__ == "__main__":
    main()
