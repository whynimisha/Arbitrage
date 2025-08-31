# arbitrage/tests/test_config.py
import textwrap
import yaml
import pytest
from pydantic import ValidationError

from arbitrage.config import AppCfg, GeneralCfg, DataCfg, PairCfg, RetryCfg


def test_appcfg_parses_minimal_yaml(tmp_path):
    yml = textwrap.dedent(
        """
        general:
          cost_bps_roundtrip: 30
          tz: "UTC"

        data:
          provider: "yfinance"
          interval: "1d"
          retry:
            max_tries: 3
            backoff_sec: 2

        pairs:
          - name: "INFY ADR vs NSE"
            a: "INFY"
            b: "INFY.NS"
            fx: "USDINR=X"
            adr: 1.0
            start: "2023-01-01"
        """
    )
    cfg_dict = yaml.safe_load(yml)
    cfg = AppCfg(**cfg_dict)

    # Top-level structures
    assert isinstance(cfg.general, GeneralCfg)
    assert isinstance(cfg.data, DataCfg)
    assert isinstance(cfg.data.retry, RetryCfg)
    assert len(cfg.pairs) == 1
    assert isinstance(cfg.pairs[0], PairCfg)

    # Defaults preserved
    assert cfg.general.cost_bps_roundtrip == 30
    assert cfg.data.provider == "yfinance"
    assert cfg.data.interval == "1d"
    assert cfg.data.retry.max_tries == 3
    assert cfg.data.retry.backoff_sec == 2

    p = cfg.pairs[0]
    assert p.name == "INFY ADR vs NSE"
    assert p.a == "INFY"
    assert p.b == "INFY.NS"
    assert p.fx == "USDINR=X"
    assert p.adr == 1.0
    assert p.start == "2023-01-01"
    # Pair defaults from model
    assert p.lookback == 60
    assert p.z_entry == 2.0
    assert p.z_exit == 0.5
    assert p.lag_a_days == 0
    assert p.lag_b_days == 0
    assert p.cost_bps_roundtrip is None  # not overridden here


def test_paircfg_lookback_must_be_gt1():
    with pytest.raises(ValidationError):
        PairCfg(
            name="bad",
            a="AAA",
            b="BBB",
            start="2024-01-01",
            lookback=1,   # invalid
        )


def test_missing_required_fields_raise():
    # Missing 'a'
    with pytest.raises(ValidationError):
        PairCfg(
            name="missing_a",
            start="2024-01-01",
        )
    # Missing 'name'
    with pytest.raises(ValidationError):
        PairCfg(
            a="AAA",
            start="2024-01-01",
        )
    # Missing 'start'
    with pytest.raises(ValidationError):
        PairCfg(
            name="missing_start",
            a="AAA",
        )


def test_cost_override_field_present():
    # Pair-level override should be accepted on the model
    p = PairCfg(
        name="override",
        a="SPY",
        start="2023-01-01",
        cost_bps_roundtrip=10.0,
    )
    assert p.cost_bps_roundtrip == 10.0


def test_invalid_types_raise_validationerror():
    # lookback as string should fail
    with pytest.raises(ValidationError):
        PairCfg(
            name="bad_types",
            a="SPY",
            start="2023-01-01",
            lookback="sixty",  # wrong type
        )

    # retry settings wrong types
    with pytest.raises(ValidationError):
        DataCfg(
            provider="yfinance",
            interval="1d",
            retry=RetryCfg(max_tries="three", backoff_sec="two"),  # wrong types
        )
