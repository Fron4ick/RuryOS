"""Пример анализа данных на Polars, NumPy и Pandas."""
import numpy as np
import pandas as pd
import polars as pl


def summarize():
    frame = pl.DataFrame({"x": [1, 2, 3, 4]})
    print(frame.describe())
    print(pd.Series(np.arange(4)).sum())


if __name__ == "__main__":
    summarize()
