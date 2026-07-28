"""
itr-schedule-fa

Generate Indian Income Tax Schedule FA from broker reports.
"""

from .__version__ import __version__
from .fa import ScheduleFA
from .factory import supported_brokers, supported_tickers

__all__ = [
    "ScheduleFA",
    "supported_brokers",
    "supported_tickers",
    "__version__",
]
