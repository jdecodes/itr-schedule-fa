# tests/utils.py

import shutil
from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).parent / "data"


def copy_sample(tmp_path: Path, filename: str) -> Path:
    """
    Copy a sample workbook from tests/data into a temporary directory.

    Returns
    -------
    Path
        Path to the copied workbook.
    """
    dst = tmp_path / filename
    shutil.copy(DATA_DIR / filename, dst)
    return dst


def load_excel(path: Path) -> pd.DataFrame:
    """
    Read an Excel workbook.
    """
    return pd.read_excel(path, engine="openpyxl", dtype=object)


def save_excel(path: Path, df: pd.DataFrame) -> None:
    """
    Overwrite an Excel workbook.
    """
    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        df.to_excel(writer, index=False)


def remove_column(path: Path, column: str) -> None:
    """
    Remove a column from an Excel workbook.
    """
    df = load_excel(path)

    if column not in df.columns:
        raise ValueError(f"{column!r} not found.")

    df = df.drop(columns=[column])
    save_excel(path, df)


def add_extra_column(
    path: Path,
    column: str = "__EXTRA_COLUMN__",
    value=None,
) -> None:
    """
    Add an unexpected column.
    """
    df = load_excel(path)
    df[column] = value
    save_excel(path, df)


def reorder_columns(path: Path, first: str, second: str) -> None:
    """
    Swap two columns.
    """
    df = load_excel(path)

    cols = list(df.columns)

    if first not in cols:
        raise ValueError(f"{first!r} not found.")

    if second not in cols:
        raise ValueError(f"{second!r} not found.")

    i = cols.index(first)
    j = cols.index(second)

    cols[i], cols[j] = cols[j], cols[i]

    save_excel(path, df[cols])


def corrupt_file(path: Path) -> None:
    """
    Replace workbook contents with invalid bytes.
    """
    path.write_bytes(b"This is not an Excel workbook")


def truncate_file(path: Path) -> None:
    """
    Create a zero-byte workbook.
    """
    path.write_bytes(b"")


def rename_column(
    path: Path,
    old_name: str,
    new_name: str,
) -> None:
    """
    Rename a column.
    """
    df = load_excel(path)

    if old_name not in df.columns:
        raise ValueError(f"{old_name!r} not found.")

    df = df.rename(columns={old_name: new_name})
    save_excel(path, df)


def keep_only_columns(path: Path, columns: list[str]) -> None:
    """
    Keep only selected columns.
    """
    df = load_excel(path)
    save_excel(path, df[columns])


def duplicate_column(path: Path, column: str) -> None:
    """
    Duplicate an existing column.

    Useful if later you decide to detect duplicate headers.
    """
    df = load_excel(path)

    if column not in df.columns:
        raise ValueError(f"{column!r} not found.")

    df.insert(
        df.columns.get_loc(column) + 1,
        f"{column}_copy",
        df[column],
    )

    save_excel(path, df)
