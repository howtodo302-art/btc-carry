import numpy as np
import pandas as pd
import pytest
from study import CAPITAL, load, simulate


@pytest.fixture(scope="module")
def market():
    return load()


def test_hourly_alignment(market):
    assert len(market) == market.events.sum() == 8760
    assert (~market.tradable).sum() >= 3
    assert market.index.tz is not None
    assert np.isfinite(market.funding_usd_per_btc).all()


def test_cashflow_identity_and_static_endpoints(market):
    path = simulate(market,"2025-07-01","2025-12-31","Static")
    data = market.loc[path.index]
    spread = data.spot-data.perp
    unit = path.qty.iloc[0]
    gross = unit*(spread.iloc[-1]-spread.iloc[0]+data.funding_usd_per_btc.iloc[1:].sum())
    assert path.qty.iloc[-1] == 0
    assert path.equity.iloc[-1] == pytest.approx(CAPITAL+gross-path.cost.iloc[-1])
    assert path.funding.iloc[0] == 0


def test_signal_does_not_use_execution_bar(market):
    altered = market.copy()
    altered.loc["2025-07-01 00:00","rate"] = 1
    base = simulate(market,"2025-07-01","2025-07-03","Band")
    new = simulate(altered,"2025-07-01","2025-07-03","Band")
    pd.testing.assert_series_equal(base.qty.iloc[:24],new.qty.iloc[:24])


def test_lending_compounds_from_prior_available_quotes(market):
    path = simulate(market,"2025-07-01","2025-07-03","Aave")
    factors = (1+market.loc[path.index,"apy"].iloc[1:]/100)**(1/8760)
    assert path.equity.iloc[-1] == pytest.approx((CAPITAL-5)*factors.prod()-5)
