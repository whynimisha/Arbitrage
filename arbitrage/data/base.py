from abc import ABC, abstractmethod
import pandas as pd

class DataSource(ABC):
    @abstractmethod
    def ohlc(self, ticker: str, start: str, end: str|None, interval: str) -> pd.Series: ...
