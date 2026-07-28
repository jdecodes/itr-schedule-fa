from fa_inrdata_api import supported_tickers as _supported_tickers

from .brokers.etrade import ETradeParser

_PARSERS = {
    "etrade": ETradeParser,
}


def get_parser(broker: str):
    """
    Return the parser class for the requested broker.
    """
    try:
        return _PARSERS[broker.lower()]
    except KeyError as exc:
        supported = ", ".join(sorted(_PARSERS))
        raise ValueError(f"Unsupported broker '{broker}'. Supported brokers: {supported}") from exc


def supported_brokers() -> list[str]:
    return sorted(_PARSERS)


def supported_tickers() -> list[str]:
    """
    Return all tickers supported by fa-inrdata.
    """
    return _supported_tickers()
