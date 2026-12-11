# When does it pay to switch off a Bitcoin basis trade?

Alim Archakov · 2025 BTC-USD spot–perpetual study

The cost band earned **$163.12** on an initial $10,000 in July–December. It beat the same signal with a zero threshold by $32.29 and trailed an initially identical fixed hedge by $21.21. [Read the four-page whitepaper](whitepaper.pdf).

## Reproduce the paper

From the repository root, use Python 3.12, Git and a POSIX shell. Installation requires internet access. All market observations needed for the paper are included. The replay, tests and PDF build run offline after installation.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip install --no-deps 'fractal-defi @ git+https://github.com/Logarithm-Labs/fractal-defi.git@5a2812054f9fba669c6c829f9d8b4b9ed7cc0586'
python -m pytest -q test_study.py
python study.py
python paper.py
```

The lock covers the entity-level replay, plots, PDF and tests. The upstream package also declares MLflow and scikit-learn for tracking and model pipelines. The minimal install above uses the unmodified upstream entity implementation. Expected holdout PnL in USD to the nearest cent is 184.34 (Static), 130.83 (Sign), 163.12 (Band), 187.40 (Aave).

## Inputs and re-download

The sample covers the full UTC calendar year 2025, the latest complete year at the time of the study. Fetch date was 2026-12-11. Use `shasum -a 256 -c data/SHA256SUMS` at the repository root to verify the supplied snapshot. To obtain a new copy, run `python download.py` with curl and public internet access. Providers can revise history. Compare the checksum before replacing a paper result. The paper text describes the frozen experiment.

| Source | Series and construction |
| --- | --- |
| [dYdX v4 indexer](https://indexer.dydx.trade/v4/historicalFunding/BTC-USD) | BTC-USD funding. Group by the UTC hour of effectiveAt. Sum rates as fractions per hour and sum rate × event price as USD/BTC. A zero-event hour has zero *recorded* cash flow. Four-day queries fit inside 100 observations in this snapshot. |
| [dYdX candles](https://indexer.dydx.trade/v4/candles/perpetualMarkets/BTC-USD?resolution=1HOUR) | Perpetual last trade, high in USD/BTC and base volume in BTC. Three absent candles remain blank in the snapshot. A missing mark carries forward only for valuation. An absent high falls back to the carried close, weakening intrabar coverage. |
| [Coinbase Exchange BTC-USD](https://docs.cdp.coinbase.com/api-reference/exchange-api/rest-api/products/get-product-candles) | Independent hourly spot close and BTC volume. The API timestamps candle starts. A trade marked at that close is recorded at the end of the hour. |
| [DeFiLlama pool history](https://yields.llama.fi/chart/aa70268e-4b52-42bf-a116-608b370f9501) | Ethereum Aave v3 USDC base APY in percent, excluding rewards. Retain dated observations from Dec 20, 2024 for initialization. At each hour start use the latest earlier or simultaneous quote. Coverage tolerance 72 hours. This estimates yield from quotes, distinct from replaying reserve liquidity indexes. |

## Experiment and outputs

`study.py` contains the configuration, market-data alignment, single portfolio loop, baselines and experiment grid. Window endpoints and UTC event order are explicit. `download.py` aggregates public records without using portfolio outputs. Capital is $10,000 per window. Weekly signal history carries into July, portfolio holdings reset. Prefunded USD and USDC are treated at par. There are no cash transfers between venues. Nonnegative spot cash is checked after every trade. Perpetual size and spot units must offset. The simulation stops if the conservative high-price margin check is breached. A stop in a different sample requires an explicit liquidation model.

The 5% maintenance threshold is a portfolio stress convention. Fixed 10/5 bp spot/perpetual fees and 2 bp of execution friction per leg are assumptions for a fee-tier scenario. Hourly two-leg execution has no native per-fill Ethereum gas charge in this setup. Aave has a $5 cost at each endpoint. Funding is paid on old inventory before any new order. The terminal round trip is charged in full. Price and volume observations for the execution bar never enter the trading signal. Bar prices proxy fills and volume is a retrospective capacity diagnostic. In a missing or zero-volume decision bar the policy stays put until the next scheduled decision.

| File in results/ | Meaning |
| --- | --- |
| summary.csv | All four portfolios and both independent windows. Return and drawdown are fractions, costs/PnL/turnover/cushion are USD, participation and exposure are fractions. Sharpe uses daily simple changes, zero cash hurdle, sqrt(365). Aave’s smoothed marks make its Sharpe a poor risk comparison. CAGR extrapolates partial-year returns. |
| daily_equity.csv, holdout.png | Daily close-to-close equity and chart with hourly Band state. |
| monthly_pnl.csv, band_trades.csv | Calendar attribution and all paired test executions. Trade timestamps label the candle start. |
| sensitivity.csv | Three horizons, four cost multipliers and three trading rules. Both threshold and paid costs change. |
| bootstrap.csv | Paired circular block bootstrap of daily dollar differences, 5,000 draws, seed 7301, percentile bounds in dollars. |
| diagnostics.csv | Exposure-matched static comparator, peak/trough marks and daily versus hourly drawdown. |

## Research provenance

The underlying trade is the assignment's spot–perpetual basis option. Sign is the starting timing rule. The modification is a round-trip-cost threshold with state retention. The collateral-control paper cited in the whitepaper is related work. Its optimization and parameter estimates were not adopted. Neither the empirical test nor the economic threshold establishes priority for the idea.

## Research design and reading notes

The scope was selected before comparing returns. Three plausible designs exposed different data requirements.

| Candidate | Mechanism and empirical identification |
| --- | --- |
| Spot–perpetual funding timing | A fixed quantity isolates switching from re-leveraging. Actual funding records, separate trade-price series and a lending series permit direct dollar attribution. Chosen for that identification. |
| Perpetual–perpetual rotation | Dispersion in funding creates a potential spread. Evaluating the spread requires two settlement clocks, separately funded margin accounts, and a second reliable derivative execution series. |
| Tau-reset concentrated liquidity | Narrower ranges trade higher fee density against time out of range and gas. Credible V2 and V3 comparisons require pool-specific fee and liquidity data. A price path alone cannot identify realized fee shares. |

For the AMM alternative, the [Uniswap v3 whitepaper](https://app.uniswap.org/whitepaper-v3.pdf) supplies the range mechanics, [Fan et al.](https://arxiv.org/html/2106.12033v5) study strategic placement and reallocation, and [Urusov et al.](https://arxiv.org/html/2505.15338) reconstruct liquidity from swaps. [Panoptic Research](https://panoptic.xyz/research), [Risk, Tung and Wang](https://arxiv.org/abs/2603.01344) and the [stopping-time valuation study](https://arxiv.org/html/2411.12375v2) discuss option-like exposures, hedging and the importance of boundary events. [Egorov](https://github.com/yield-basis/yb-paper/blob/master/leveraged-liquidity-paper.pdf) explores leveraged liquidity to alter the LP payoff. These methods would change the risk being measured in the present study.

For the carry design, [He et al.](https://arxiv.org/html/2212.06888) provide the frictional pricing motivation. [Ackerer, Hugonnier and Jermann](https://doi.org/10.1111/mafi.70018) study perpetual pricing and the role of funding specifications. [Krestenko et al.](https://arxiv.org/html/2605.05089) focus on collateral allocation, an alternative control variable. [Baude, Danos and El Khalloufi on leveraged positions](https://arxiv.org/abs/2601.14005) model endogenous borrowing costs; their [capital allocation paper](https://arxiv.org/abs/2608.24206) studies utilization-dependent supply rates. Here the Aave comparator is a small passive depositor taking published supply quotes as given.
