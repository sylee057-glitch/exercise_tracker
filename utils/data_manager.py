"""운동 기록 데이터 관리 모듈
CSV/엑셀로 저장하고 불러오고, 행 추가·수정·삭제하는 코드"""

from __future__ import annotations

from io import BytesIO
from pathlib import Path
from typing import Any, Dict

import pandas as pd

DATA_COLUMNS = [
    "date",
    "exercise",
    "duration_minutes",
    "calories",
    "intensity",
    "notes",
]

DEFAULT_CSV_PATH = Path("data/records/records.csv")
DEFAULT_EXCEL_PATH = Path("data/records/records.xlsx")


def _empty_dataframe() -> pd.DataFrame:
    """미리 정한 컬럼만 가진 빈 DataFrame 만들어서 돌려줌"""
    return pd.DataFrame(columns=DATA_COLUMNS)


def _ensure_directory(path: Path) -> None:
    """저장할 폴더 없으면 먼저 만들어 둠"""
    path.parent.mkdir(parents=True, exist_ok=True)


def load_records(path: Path | str = DEFAULT_CSV_PATH) -> pd.DataFrame:
    """CSV에서 운동 기록 읽어와서 DataFrame으로 돌려줌 없거나 비면 빈 df 리턴함"""
    target = Path(path)
    # 파일 없으면 빈 df 리턴함
    if not target.exists():
        return _empty_dataframe()

    try:
        df = pd.read_csv(target)
    # 파일은 있는데 내용이 하나도 없을 때
    except pd.errors.EmptyDataError:
        return _empty_dataframe()

    # CSV를 손봤을 수도 있어서, 필요한 컬럼 빠져 있으면 채워 넣음
    for column in DATA_COLUMNS:
        # 빠진 컬럼이면 새로 만들고 공백으로 채움
        if column not in df.columns:
            df[column] = ""
    return df[DATA_COLUMNS]


def save_records(df: pd.DataFrame, path: Path | str = DEFAULT_CSV_PATH) -> None:
    """DataFrame을 CSV 파일로 저장함"""
    target = Path(path)
    _ensure_directory(target)
    df.to_csv(target, index=False)


def save_records_excel(df: pd.DataFrame, path: Path | str = DEFAULT_EXCEL_PATH) -> None:
    """DataFrame을 Excel 파일로 저장함"""
    target = Path(path)
    _ensure_directory(target)
    df.to_excel(target, index=False)


def add_record(df: pd.DataFrame, record: Dict[str, Any]) -> pd.DataFrame:
    """기존 df 아래에 새 기록 한 줄 붙인 새 df 돌려줌"""
    record_df = pd.DataFrame([record], columns=DATA_COLUMNS)
    return pd.concat([df, record_df], ignore_index=True)


def update_record(df: pd.DataFrame, index: int, new_values: Dict[str, Any]) -> pd.DataFrame:
    """index 행을 new_values 값으로 덮어쓴 새 df 돌려줌"""
    # 없는 인덱스면 에러 던짐
    if index not in df.index:
        raise IndexError("Record index out of range")

    updated_df = df.copy()
    # new_values 중에서 우리가 쓰는 컬럼들만 반영함
    for column, value in new_values.items():
        if column in DATA_COLUMNS:
            updated_df.at[index, column] = value
    return updated_df


def delete_record(df: pd.DataFrame, index: int) -> pd.DataFrame:
    """index 행을 삭제하고 인덱스 리셋한 새 df 돌려줌"""
    # 없는 인덱스면 에러 던짐
    if index not in df.index:
        raise IndexError("Record index out of range")
    return df.drop(index).reset_index(drop=True)


def export_to_csv_bytes(df: pd.DataFrame) -> bytes:
    """DataFrame을 CSV 문자열로 만든 뒤 한글 안 깨지게 인코딩해서 돌려줌"""
    return df.to_csv(index=False).encode("utf-8")


def export_to_excel_bytes(df: pd.DataFrame) -> bytes:
    """DataFrame을 엑셀 파일처럼 메모리에 만들어서 내려받을 때 쓰도록 돌려줌"""
    buffer = BytesIO()
    df.to_excel(buffer, index=False)
    buffer.seek(0)
    return buffer.read()
