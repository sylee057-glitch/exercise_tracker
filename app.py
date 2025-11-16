"""운동 기록 앱 Streamlit 메인 파일
운동 기록을 입력하고 관리하는 화면을 만드는 코드"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import List

import pandas as pd
import streamlit as st

from utils.data_manager import (
    DATA_COLUMNS,
    add_record,
    delete_record,
    export_to_csv_bytes,
    export_to_excel_bytes,
    load_records,
    save_records,
    save_records_excel,
    update_record,
)
from utils.goal_tracker import calculate_progress

DATA_PATH = Path("data/records/records.csv")
EXCEL_PATH = Path("data/records/records.xlsx")

COMMON_EXERCISES = [
    "걷기",
    "러닝",
    "조깅",
    "사이클",
    "수영",
    "필라테스",
    "요가",
    "스트레칭",
    "근력운동",
    "웨이트 트레이닝",
    "스쿼트",
    "푸시업",
    "윗몸일으키기",
    "플랭크",
    "줄넘기",
    "등산",
    "배드민턴",
    "테니스",
    "농구",
    "축구"
]


def _init_state() -> None:
    """세션 상태 기본값 세팅함
    없으면 records/goal 관련 키 만들어 둠"""
    # records가 없으면 파일에서 불러와서 넣어줌
    if "records" not in st.session_state:
        st.session_state.records = load_records(DATA_PATH)
    # 목표 시간 없으면 0으로 시작함
    if "goal_minutes" not in st.session_state:
        st.session_state.goal_minutes = 0
    # 목표 칼로리 없으면 0으로 시작함
    if "goal_calories" not in st.session_state:
        st.session_state.goal_calories = 0
    # 목표 기간 없으면 7일로 시작함
    if "goal_period_days" not in st.session_state:
        st.session_state.goal_period_days = 7


def _persist_records(df: pd.DataFrame) -> None:
    """DataFrame을 세션에 반영하고 CSV/Excel로 같이 저장함"""
    st.session_state.records = df
    save_records(df, DATA_PATH)
    save_records_excel(df, EXCEL_PATH)


def _record_option_labels(df: pd.DataFrame) -> List[str]:
    """각 행을 선택 상자에 보여줄 텍스트 리스트로 바꿔줌"""
    labels: List[str] = []
    # 각 행 돌면서 인덱스·날짜·운동명 섞어서 라벨 만듦
    for idx, row in df.iterrows():
        labels.append(f"#{idx} | {row['date']} | {row['exercise']}")
    return labels


def _apply_filters(df: pd.DataFrame) -> pd.DataFrame:
    """사이드바에서 고른 운동 종류·날짜 범위로 DataFrame 필터링함"""
    filtered_df = df.copy()
    st.sidebar.subheader("기록 필터")
    # 데이터 없으면 그냥 빈 df 리턴함
    if filtered_df.empty:
        return filtered_df

    unique_exercises = sorted([ex for ex in filtered_df["exercise"].dropna().unique() if ex])
    # 운동 종류 멀티 선택값으로 필터링함
    exercise_filter = st.sidebar.multiselect("운동 종류", unique_exercises, default=unique_exercises)
    if exercise_filter:
        filtered_df = filtered_df[filtered_df["exercise"].isin(exercise_filter)]

    date_column = pd.to_datetime(filtered_df["date"], errors="coerce")
    min_date = date_column.min()
    max_date = date_column.max()

    # 최소/최대 날짜 있을 때만 날짜 필터 씀
    if pd.notna(min_date) and pd.notna(max_date):
        default_range = (min_date.date(), max_date.date())

        range_key = "date_filter_range"
        default_key = "date_filter_default"
        stored_range = st.session_state.get(range_key)
        stored_default = st.session_state.get(default_key)

        # 새 데이터가 생기면 기본 날짜 범위(전체 데이터)를 다시 적용해 자동으로 최신 기록을 보여줌
        if not stored_range or (stored_default and stored_range == stored_default):
            current_range = default_range
        else:
            start_bound = max(default_range[0], stored_range[0])
            end_bound = min(default_range[1], stored_range[1])
            if start_bound > end_bound:
                current_range = default_range
            else:
                current_range = (start_bound, end_bound)

        st.session_state[range_key] = current_range
        st.session_state[default_key] = default_range

        start_date, end_date = st.sidebar.date_input(
            "날짜 범위",
            value=current_range,
            min_value=default_range[0],
            max_value=default_range[1],
            key="date_filter_input",
        )
        st.session_state[range_key] = (start_date, end_date)

        # 시작~끝 날짜 사이에 있는 행만 남김
        mask = (date_column.dt.date >= start_date) & (date_column.dt.date <= end_date)
        filtered_df = filtered_df[mask]

    return filtered_df


def _sidebar_data_controls() -> None:
    """사이드바에서 CSV 다시 불러오기, 업로드, 목표 설정하는 부분"""
    st.sidebar.header("데이터 관리")
    upload_style = """
    <style>
    section[data-testid="stSidebar"] div[data-testid="stFileUploaderDropzone"] {
        border: none;
        padding: 0;
        background: transparent;
    }
    section[data-testid="stSidebar"] div[data-testid="stFileUploaderDropzone"] div:first-child {
        display: none !important;
    }
    </style>
    """
    st.sidebar.markdown(upload_style, unsafe_allow_html=True)
    st.sidebar.markdown("**CSV/Excel 가져오기**")
    uploaded_file = st.sidebar.file_uploader(
        "CSV/Excel 가져오기",
        type=["csv", "xlsx", "xls"],
        label_visibility="collapsed",
        key="csv_excel_uploader",
    )
    # 업로드된 파일 있을 때만 읽어봄
    if uploaded_file is not None:
        try:
            # 확장자/타입 보고 csv vs excel 나눠서 읽음
            if uploaded_file.type == "text/csv" or uploaded_file.name.endswith(".csv"):
                df = pd.read_csv(uploaded_file)
            else:
                df = pd.read_excel(uploaded_file)
            df = df[DATA_COLUMNS]
            _persist_records(df)
            st.sidebar.success("업로드한 파일을 불러왔습니다.")
        # 문제 생기면 에러 메시지만 보여줌
        except Exception as exc:  # pylint: disable=broad-except
            st.sidebar.error(f"파일을 불러오는 중 오류가 발생했습니다: {exc}")

    st.sidebar.divider()
    st.sidebar.header("목표 설정")
    st.session_state.goal_minutes = st.sidebar.number_input(
        "주간 운동 시간 목표(분)", min_value=0, step=10, value=st.session_state.goal_minutes
    )
    st.session_state.goal_calories = st.sidebar.number_input(
        "주간 칼로리 소모 목표(kcal)", min_value=0, step=50, value=st.session_state.goal_calories
    )
    st.session_state.goal_period_days = st.sidebar.slider(
        "목표 기간 (일)", min_value=1, max_value=30, value=st.session_state.goal_period_days, step=1
    )


def _add_record_section() -> None:
    """새 운동 기록 입력하는 폼 섹션"""
    st.subheader("운동 기록 추가")

    with st.form("add_record_form", clear_on_submit=True):
        select_placeholder = "운동 종류를 선택하세요"
        exercise_options = [select_placeholder] + COMMON_EXERCISES + ["기타(직접 입력)"]
        selected_exercise = st.selectbox(
            "운동 종류",
            exercise_options,
            index=0,
            help="자주 하는 운동을 바로 선택할 수 있습니다.",
        )
        enable_custom_input = selected_exercise == "기타(직접 입력)"
        exercise_input = ""
        if enable_custom_input:
            exercise_input = st.text_input(
                "직접 입력",
                placeholder="목록에 없는 운동을 입력하세요.",
            )
        duration = st.number_input("운동 시간(분)", min_value=0, step=5)
        calories = st.number_input("소모 칼로리(kcal)", min_value=0, step=10)
        intensity = st.selectbox("운동 강도", ["", "낮음", "보통", "높음"], index=2)
        notes = st.text_area("메모", placeholder="자세한 내용이나 느낀 점을 적어보세요.")
        submitted = st.form_submit_button("기록 추가")

    if selected_exercise == "기타(직접 입력)":
        exercise = exercise_input
    elif selected_exercise == select_placeholder:
        exercise = ""
    else:
        exercise = selected_exercise

    # 폼 제출됐을 때만 처리함
    if submitted:
        # 운동 종류 없으면 추가 안 하고 경고만 띄움
        if not exercise:
            st.warning("운동 종류를 입력해주세요.")
            return

        new_record = {
            "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "exercise": exercise,
            "duration_minutes": duration,
            "calories": calories,
            "intensity": intensity,
            "notes": notes,
        }
        updated_df = add_record(st.session_state.records, new_record)
        _persist_records(updated_df)
        st.success("운동 기록이 추가되었습니다!")


def _manage_records_section(filtered_df: pd.DataFrame) -> None:
    """기록 리스트 보여주고 선택해서 수정/삭제/다운로드하는 섹션"""
    st.subheader("운동 기록 관리")
    delete_message = st.session_state.pop("delete_message", None)
    if delete_message:
        st.warning(delete_message)
    # 필터 결과 없으면 바로 리턴함
    if filtered_df.empty:
        st.info("표시할 기록이 없습니다. 기록을 추가해보세요!")
        return

    st.dataframe(filtered_df, use_container_width=True, hide_index=True)

    option_labels = _record_option_labels(st.session_state.records)
    selected_label = st.selectbox("수정할 기록 선택", option_labels)
    selected_index = int(selected_label.split("|")[0].strip("# "))
    record = st.session_state.records.loc[selected_index]

    def _safe_int(value: float) -> int:
        """숫자로 바꾸다 실패하면 0으로 돌려주는 작은 헬퍼 함수"""
        # 숫자로 바꿔보고 안 되면 예외 잡고 0 리턴함
        try:
            return int(float(value))
        except (TypeError, ValueError):
            return 0

    with st.form("edit_record_form"):
        exercise = st.text_input("운동 종류", value=record.get("exercise", ""))
        duration = st.number_input(
            "운동 시간(분)", min_value=0, step=5, value=_safe_int(record.get("duration_minutes"))
        )
        calories = st.number_input(
            "소모 칼로리(kcal)", min_value=0, step=10, value=_safe_int(record.get("calories"))
        )
        intensity_options = ["", "낮음", "보통", "높음"]
        current_intensity = record.get("intensity", "")
        # 현재 값이 옵션에 없으면 공백으로 처리함
        if current_intensity not in intensity_options:
            current_intensity = ""
        intensity = st.selectbox(
            "운동 강도",
            intensity_options,
            index=intensity_options.index(current_intensity),
        )
        notes = st.text_area("메모", value=record.get("notes", ""))
        update_clicked = st.form_submit_button("기록 수정")

    # 수정 버튼 눌렸을 때만 업데이트함
    if update_clicked:
        updated_df = update_record(
            st.session_state.records,
            selected_index,
            {
                "exercise": exercise,
                "duration_minutes": duration,
                "calories": calories,
                "intensity": intensity,
                "notes": notes,
            },
        )
        _persist_records(updated_df)
        st.success("기록이 수정되었습니다.")

    # 삭제 버튼 눌렸을 때만 삭제함
    if st.button("선택한 기록 삭제", type="primary"):
        updated_df = delete_record(st.session_state.records, selected_index)
        _persist_records(updated_df)
        st.session_state["delete_message"] = "기록을 삭제했습니다."
        st.rerun()

    st.markdown("#### 다운로드")
    st.download_button(
        "CSV 내보내기",
        data=export_to_csv_bytes(st.session_state.records),
        file_name="exercise_records.csv",
        mime="text/csv",
        key="download_all_csv",
        use_container_width=True,
    )
    st.download_button(
        "엑셀 내보내기",
        data=export_to_excel_bytes(st.session_state.records),
        file_name="exercise_records.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        key="download_all_excel",
        use_container_width=True,
    )


def _goal_progress_section(filtered_df: pd.DataFrame) -> None:
    """현재 필터가 적용된 기록 기준으로 목표 진행 상황 보여주는 섹션"""
    st.subheader("목표 달성 현황")
    # 기록 없으면 계산 못 하니까 바로 리턴함
    if filtered_df.empty:
        st.info("필터 조건에 해당하는 기록이 없어 목표 진행률을 계산할 수 없습니다.")
        return

    progress = calculate_progress(
        filtered_df,
        st.session_state.goal_minutes,
        st.session_state.goal_calories,
        st.session_state.goal_period_days,
    )

    period = progress["period"]
    start_label = period["start"].strftime("%Y-%m-%d")
    end_label = period["end"].strftime("%Y-%m-%d")
    st.caption(
        f"최근 {period['days']}일 동안의 기록만 기준으로 계산됩니다. ({start_label} ~ {end_label})"
    )

    # 기간 안에 기록 한 개도 없으면 메시지만 보여주고 끝냄
    if not period["has_records"]:
        st.info("선택한 기간에 해당하는 기록이 없습니다.")
        return

    duration_ratio = progress["duration"]["ratio"]
    calories_ratio = progress["calories"]["ratio"]

    st.write(
        f"총 운동 시간: {progress['duration']['total']:.1f}분 / 목표 {progress['duration']['goal']}분"
    )
    st.progress(duration_ratio)
    st.write(
        f"총 칼로리 소모: {progress['calories']['total']:.1f}kcal / 목표 {progress['calories']['goal']}kcal"
    )
    st.progress(calories_ratio)

    # 두 목표 다 채웠을 때
    if duration_ratio >= 1.0 and calories_ratio >= 1.0:
        st.success("축하합니다! 설정한 모든 목표를 달성했습니다.")
        st.balloons()
    # 둘 중 하나만 채웠을 때
    elif duration_ratio >= 1.0 or calories_ratio >= 1.0:
        st.success("한 가지 목표를 달성했어요! 나머지 목표도 힘내세요.")


def main() -> None:
    """앱 전체 레이아웃 잡고 각 섹션 호출하는 메인 함수"""
    st.set_page_config(page_title="운동 기록 앱", layout="wide")
    _init_state()
    _sidebar_data_controls()

    st.title("🏋️ 운동 기록 앱")
    st.caption("운동 기록을 손쉽게 저장하고 목표 달성 현황을 확인해보세요.")

    tab_add, tab_manage, tab_goal = st.tabs(["기록 추가", "기록 관리", "목표 현황"])
    with tab_add:
        _add_record_section()
    filtered_df = _apply_filters(st.session_state.records)
    with tab_manage:
        _manage_records_section(filtered_df)
    with tab_goal:
        _goal_progress_section(filtered_df)


if __name__ == "__main__":
    main()
