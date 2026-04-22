import os
from datetime import datetime
import pandas as pd
from rich.console import Console

console = Console()


def export_csv(df: pd.DataFrame, output_dir: str, prefix: str) -> str:
    os.makedirs(output_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = os.path.join(output_dir, f"{prefix}_{timestamp}.csv")
    df.to_csv(path)
    console.print(f"[dim]Exported {len(df)} rows → {path}[/dim]")
    return path
