from __future__ import annotations

import argparse
import importlib
from pathlib import Path

import pandas as pd


def _to_number(series: pd.Series) -> pd.Series:
    """
    Best-effort conversion for amounts that may come as strings like:
    - "1234.56"
    - "1,234.56"
    - "1.234,56"
    - "1234,56"
    """
    s = series.copy()
    if s.dtype == object:
        s = s.fillna("").astype(str).str.strip()
        # If it has both '.' and ',', assume '.' thousands and ',' decimal (common in ES/AR)
        both = s.str.contains(r"\.") & s.str.contains(",")
        s = s.where(~both, s.str.replace(".", "", regex=False).str.replace(",", ".", regex=False))
        # If it has only ',', treat it as decimal separator
        only_comma = (~s.str.contains(r"\.")) & s.str.contains(",")
        s = s.where(~only_comma, s.str.replace(",", ".", regex=False))
    return pd.to_numeric(s, errors="coerce")


def _find_col(df: pd.DataFrame, candidates: list[str]) -> str | None:
    for c in candidates:
        if c in df.columns:
            return c
    lowered = {str(c).lower(): c for c in df.columns}
    for c in candidates:
        hit = lowered.get(c.lower())
        if hit is not None:
            return hit
    return None


def _print_box(title: str, lines: list[str]) -> None:
    content_width = max([len(title)] + [len(line) for line in lines] + [0])
    box_width = content_width + 2  # padding

    top = "+" + "-" * box_width + "+"
    print(top)
    print("|" + title.center(box_width) + "|")
    print(top)
    if lines:
        for line in lines:
            print("|" + line.ljust(box_width) + "|")
        print(top)


def _build_currency_section(
    *,
    title: str,
    df: pd.DataFrame,
    moneda_col: str,
    concertacion_col: str,
    importe_col: str,
    moneda_value: str,
) -> list[str]:
    lines: list[str] = []
    lines.append(title)
    lines.append("-" * len(title))

    df_cur = df.loc[df[moneda_col] == moneda_value, [concertacion_col, importe_col]].copy()
    if df_cur.empty:
        lines.append("(sin registros)")
        total = 0
    else:
        lines.extend(df_cur.to_string(index=False).splitlines())
        total = _to_number(df_cur[importe_col]).fillna(0).sum()

    lines.append(f"Total {moneda_value}: {total}")
    return lines


def _fmt_money(n: float) -> str:
    # Keep it simple + readable in terminal
    return f"{n:,.2f}"


def _build_currency_table(
    *,
    title: str,
    df: pd.DataFrame,
    moneda_col: str,
    concertacion_col: str,
    importe_col: str,
    moneda_value: str,
) -> tuple[object, float]:
    table_cls = importlib.import_module("rich.table").Table  # pyright: ignore[reportMissingImports]
    box = importlib.import_module("rich.box")  # pyright: ignore[reportMissingImports]

    table = table_cls(  # type: ignore[call-arg]
        title=title,
        show_lines=False,
        header_style="bold",
        box=box.SIMPLE,
        pad_edge=False,
    )
    table.add_column("Concertacion", style="cyan", no_wrap=True)
    table.add_column("Importe", justify="right")

    df_cur = df.loc[df[moneda_col] == moneda_value, [concertacion_col, importe_col]].copy()
    if df_cur.empty:
        table.add_row("-", "(sin registros)")
        return table, 0.0

    importe_num = _to_number(df_cur[importe_col]).fillna(0)
    total = float(importe_num.sum())

    for conc, imp in zip(df_cur[concertacion_col].astype(str), importe_num):
        table.add_row(conc, _fmt_money(float(imp)))

    return table, total


def _build_rich_components(
    *,
    df: pd.DataFrame,
    descripcion_col: str,
    concertacion_col: str,
    importe_col: str,
    moneda_col: str,
    contains_text: str,
) -> tuple[object, object, object]:
    Panel = importlib.import_module("rich.panel").Panel  # pyright: ignore[reportMissingImports]
    Text = importlib.import_module("rich.text").Text  # pyright: ignore[reportMissingImports]
    Align = importlib.import_module("rich.align").Align  # pyright: ignore[reportMissingImports]
    box = importlib.import_module("rich.box")  # pyright: ignore[reportMissingImports]

    mask = (
        df[descripcion_col]
        .fillna("")
        .astype(str)
        .str.contains(contains_text, case=False, na=False)
    )
    filtered = df.loc[mask].copy()

    t_usd, total_usd = _build_currency_table(
        title="Dólares",
        df=filtered,
        moneda_col=moneda_col,
        concertacion_col=concertacion_col,
        importe_col=importe_col,
        moneda_value="Dólares",
    )
    t_ars, total_ars = _build_currency_table(
        title="Pesos",
        df=filtered,
        moneda_col=moneda_col,
        concertacion_col=concertacion_col,
        importe_col=importe_col,
        moneda_value="Pesos",
    )

    totals = Text.assemble(
        ("Total Dólares: ", "bold"),
        (_fmt_money(total_usd), "bold green" if total_usd >= 0 else "bold red"),
        ("    ", ""),
        ("Total Pesos: ", "bold"),
        (_fmt_money(total_ars), "bold green" if total_ars >= 0 else "bold red"),
    )
    totals_panel = Panel.fit(
        Align.center(Text.assemble(totals)),
        title="[bold yellow]TOTALES[/bold yellow]",
        border_style="yellow",
        padding=(1, 4),
        box=box.DOUBLE,
    )

    return t_usd, t_ars, totals_panel


def _build_box_lines(
    *,
    df: pd.DataFrame,
    descripcion_col: str,
    concertacion_col: str,
    importe_col: str,
    moneda_col: str,
    contains_text: str,
) -> list[str]:
    mask = (
        df[descripcion_col]
        .fillna("")
        .astype(str)
        .str.contains(contains_text, case=False, na=False)
    )
    filtered = df.loc[mask].copy()

    lines: list[str] = []
    lines.extend(
        _build_currency_section(
            title="Dólares",
            df=filtered,
            moneda_col=moneda_col,
            concertacion_col=concertacion_col,
            importe_col=importe_col,
            moneda_value="Dólares",
        )
    )
    lines.append("")
    lines.extend(
        _build_currency_section(
            title="Pesos",
            df=filtered,
            moneda_col=moneda_col,
            concertacion_col=concertacion_col,
            importe_col=importe_col,
            moneda_value="Pesos",
        )
    )
    return lines


def main() -> int:
    parser = argparse.ArgumentParser(description="Read an .xlsx file and print its columns.")
    parser.add_argument("xlsx_path", type=Path, help="Path to the .xlsx file")
    parser.add_argument(
        "--sheet",
        default=0,
        help="Sheet name or index (default: 0 = first sheet)",
    )
    args = parser.parse_args()

    df = pd.read_excel(args.xlsx_path, sheet_name=args.sheet)

    descripcion_col = _find_col(df, ["Descripcion", "Description", "description"])
    concertacion_col = _find_col(df, ["Concertacion", "concertacion"])
    importe_col = _find_col(df, ["Importe", "importe"])
    moneda_col = _find_col(df, ["Moneda", "moneda"])

    missing = [
        name
        for name, col in [
            ("Descripcion/Description", descripcion_col),
            ("Concertacion", concertacion_col),
            ("Importe", importe_col),
            ("Moneda", moneda_col),
        ]
        if col is None
    ]
    if missing:
        raise SystemExit(f"Missing required columns: {missing}")

    try:
        Console = importlib.import_module("rich.console").Console  # pyright: ignore[reportMissingImports]
        Panel = importlib.import_module("rich.panel").Panel  # pyright: ignore[reportMissingImports]
        Table = importlib.import_module("rich.table").Table  # pyright: ignore[reportMissingImports]
        box = importlib.import_module("rich.box")  # pyright: ignore[reportMissingImports]

        console = Console()  # type: ignore[call-arg]

        in_usd, in_ars, in_totals = _build_rich_components(
            df=df,
            descripcion_col=descripcion_col,  # type: ignore[arg-type]
            concertacion_col=concertacion_col,  # type: ignore[arg-type]
            importe_col=importe_col,  # type: ignore[arg-type]
            moneda_col=moneda_col,  # type: ignore[arg-type]
            contains_text="Recibo de Cobro",
        )
        eg_usd, eg_ars, eg_totals = _build_rich_components(
            df=df,
            descripcion_col=descripcion_col,  # type: ignore[arg-type]
            concertacion_col=concertacion_col,  # type: ignore[arg-type]
            importe_col=importe_col,  # type: ignore[arg-type]
            moneda_col=moneda_col,  # type: ignore[arg-type]
            contains_text="Comprobante de Pago",
        )

        summary = Table(
            title="[bold bright_blue]Resumen[/bold bright_blue]",
            show_header=True,
            header_style="bold",
            box=box.ROUNDED,
            show_lines=True,
            expand=True,
        )
        summary.add_column("Ingresos", ratio=1)
        summary.add_column("Egresos", ratio=1)

        summary.add_row(in_usd, eg_usd)
        summary.add_row(in_ars, eg_ars)
        summary.add_row(in_totals, eg_totals)

        console.print(summary)
    except ImportError:
        lines: list[str] = []
        lines.append("Ingresos")
        lines.append("")
        lines.extend(
            _build_box_lines(
                df=df,
                descripcion_col=descripcion_col,  # type: ignore[arg-type]
                concertacion_col=concertacion_col,  # type: ignore[arg-type]
                importe_col=importe_col,  # type: ignore[arg-type]
                moneda_col=moneda_col,  # type: ignore[arg-type]
                contains_text="Recibo de Cobro",
            )
        )
        lines.append("")
        lines.append("Egresos")
        lines.append("")
        lines.extend(
            _build_box_lines(
                df=df,
                descripcion_col=descripcion_col,  # type: ignore[arg-type]
                concertacion_col=concertacion_col,  # type: ignore[arg-type]
                importe_col=importe_col,  # type: ignore[arg-type]
                moneda_col=moneda_col,  # type: ignore[arg-type]
                contains_text="Comprobante de Pago",
            )
        )
        _print_box("Resumen", lines)

        return 0

    return 0



if __name__ == "__main__":
    raise SystemExit(main())
