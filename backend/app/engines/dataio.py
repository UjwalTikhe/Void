from __future__ import annotations
import pandas as pd


def detect_text_encoding(path: str, sample_bytes: int = 65536) -> str:
    """Fast encoding check: try UTF-8 (with BOM support) before invoking chardet."""
    with open(path, "rb") as f:
        sample = f.read(sample_bytes)
    if not sample:
        return "utf-8"
    if sample.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig"
    try:
        sample.decode("utf-8")
        return "utf-8"
    except UnicodeDecodeError:
        pass
    import chardet

    result = chardet.detect(sample)
    return result["encoding"] or "latin-1"


def load_dataframe(path: str, file_type: str, sheet: str | None = None) -> pd.DataFrame:
    kind = (file_type or "").lower().lstrip(".")
    if kind in ("csv", "tsv"):
        encoding = detect_text_encoding(path)
        sep = "\t" if kind == "tsv" else ","
        try:
            return pd.read_csv(path, encoding=encoding, sep=sep, low_memory=False)
        except UnicodeDecodeError:
            # Rare case: non-UTF-8 byte appears after the initial sample window.
            import chardet

            with open(path, "rb") as f:
                encoding = chardet.detect(f.read(250_000))["encoding"] or "latin-1"
            return pd.read_csv(path, encoding=encoding, sep=sep, low_memory=False)
    elif kind in ("xls", "xlsx", "xlsm"):
        return pd.read_excel(path, sheet_name=sheet)
    raise ValueError(f"Unsupported file type: {file_type}")
