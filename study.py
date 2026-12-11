"""Historical funding timing experiment. All times UTC; rows labelled by bar start."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from fractal.core.entities.simple.perp import SimplePerpEntity, SimplePerpGlobalState

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results"
CAPITAL = 10_000.
SPOT_FEE, PERP_FEE, IMPACT = .001, .0005, .0002
MODELS = ["Static", "Sign", "Band", "Aave"]


def load():
    x = pd.read_csv(ROOT/"data/hourly.csv").set_index("start")
    x.index = pd.to_datetime(x.index, utc=True)
    assert x.index.equals(pd.date_range("2025-01-01", periods=8760, freq="h", tz="UTC"))
    x["tradable"] = x.spot.notna() & x.perp.notna() & (x.perp_volume > 0) & (x.spot_volume > 0)
    # Mark stale candles only for valuation, never for execution.
    x[["spot","perp"]] = x[["spot","perp"]].ffill()
    x["high"] = x.high.fillna(x.perp)
    assert (x[["spot","perp","high"]] > 0).all().all()
    r = pd.read_csv(ROOT/"data/lending.csv").set_index("timestamp").apy_percent
    r.index = pd.to_datetime(r.index, utc=True)
    x["apy"] = r.sort_index().reindex(x.index, method="ffill", tolerance=pd.Timedelta(days=3))
    assert x.apy.notna().all()
    return x


def simulate(market, start, end, model, scale=1., horizon=28, memory=7):
    # At the close of the current hour, the signal stops one hour earlier.
    signal = market.rate.rolling(24*memory).mean().shift(1)*24*horizon
    x = market.assign(signal=signal).loc[start:end]
    cf, pf = scale*(SPOT_FEE+IMPACT), scale*(PERP_FEE+IMPACT)
    band = 2*(cf+pf) if model == "Band" else 0.
    entity = SimplePerpEntity(trading_fee=pf, max_leverage=20.)
    entity.action_deposit(.4*CAPITAL)
    cash = .6*CAPITAL
    # Size is fixed using the preceding close, available before first execution.
    anchor = market.spot.shift(1).loc[x.index[0]]
    unit = .4*CAPITAL/anchor
    qty = funding = basis = costs = turnover = 0.
    wealth = CAPITAL
    rows = []
    previous_basis = 0.
    for i, r in enumerate(x.itertuples()):
        participation = 0.
        cushion = np.nan
        old = qty
        spread = r.spot-r.perp
        if model == "Aave":
            # The first candle closes at the common deployment time.
            if i:
                wealth *= (1+ r.apy/100)**(1/8760)
            if i in (0, len(x)-1):
                wealth -= 5.
                costs += 5.
        else:
            if qty:
                cushion = entity.balance + qty*(entity.global_state.mark_price-r.high) + min(0.,qty*r.funding_usd_per_btc) - .05*qty*r.high
                assert cushion > 0, "Intrabar margin breach: liquidation modelling required"
            entity.update_state(SimplePerpGlobalState(mark_price=r.perp, funding_rate=r.funding_usd_per_btc/r.perp))
            funding += qty*r.funding_usd_per_btc
            basis += qty*(spread-previous_basis)
            if r.tradable and (i == 0 or r.Index.hour == 0):
                if model == "Static" or r.signal > band:
                    qty = unit
                elif r.signal < -band:
                    qty = 0.
            if i == len(x)-1:
                assert r.tradable
                qty = 0.
            change = qty-old
            if change:
                cash -= change*r.spot + abs(change)*r.spot*cf
                assert cash >= 0
                entity.action_open_position(-change)
                costs += abs(change)*(cf*r.spot+pf*r.perp)
                turnover += abs(change)*(r.spot+r.perp)
                participation = abs(change)/min(r.spot_volume,r.perp_volume)
            wealth = cash + qty*r.spot + entity.balance
            assert abs(qty+entity.size) < 1e-10
            assert abs(wealth-(CAPITAL+funding+basis-costs)) < 1e-6
        rows.append((wealth,funding,basis,costs,turnover,qty,old,participation,cushion))
        previous_basis = spread
    return pd.DataFrame(rows,index=x.index,columns=["equity","funding","basis","cost","turnover","qty","held","participation","cushion"])


def metrics(x):
    last = x.iloc[-1]
    eq = np.r_[CAPITAL, x.equity]
    daily = np.r_[CAPITAL,x.equity.resample("D").last()]
    ret = np.diff(daily)/daily[:-1]
    return dict(pnl=last.equity-CAPITAL, ret=last.equity/CAPITAL-1,
                cagr=(last.equity/CAPITAL)**(365*24/len(x))-1,
                sharpe=np.sqrt(365)*ret.mean()/ret.std(ddof=1) if ret.std(ddof=1) else np.nan,
                dd=(eq/np.maximum.accumulate(eq)-1).min(),funding=last.funding,basis=last.basis,
                cost=last.cost,turnover=last.turnover,exposure=(x.held>0).mean(),
                trades=int((x.qty!=x.held).sum()),participation=x.participation.max(),cushion=x.cushion.min())


def run():
    OUT.mkdir(exist_ok=True)
    market = load()
    summaries, paths, sensitivity = [], {}, []
    for period,start,end in [("development","2025-01-08","2025-06-30"),("holdout","2025-07-01","2025-12-31")]:
        for model in MODELS:
            path = simulate(market,start,end,model)
            summaries.append(dict(period=period,model=model,**metrics(path)))
            if period=="holdout":
                paths[model] = path
    pd.DataFrame(summaries).to_csv(OUT/"summary.csv",index=False)
    for scale in [.5,1.,2.,4.]:
        for horizon in [14,28,56]:
            for model in ["Band","Sign","Static"]:
                path = simulate(market,"2025-07-01","2025-12-31",model,scale,horizon)
                sensitivity.append(dict(scale=scale,horizon=horizon,model=model,**metrics(path)))
    pd.DataFrame(sensitivity).to_csv(OUT/"sensitivity.csv",index=False)
    daily = pd.DataFrame({k:p.equity.resample("D").last() for k,p in paths.items()})
    daily.to_csv(OUT/"daily_equity.csv")
    # Equalise average dollar exposure after the fact, holding the static path fixed.
    price = market.perp.loc[paths["Band"].index]
    ratio = (paths["Band"].held*price).sum()/(paths["Static"].held*price).sum()
    matched = CAPITAL + ratio*(paths["Static"].equity-CAPITAL)
    draw = paths["Band"].equity / paths["Band"].equity.cummax().clip(lower=CAPITAL)-1
    trough = draw.idxmin()
    peak = paths["Band"].equity.loc[:trough].idxmax()
    pd.DataFrame([dict(matched_ratio=ratio,matched_static_pnl=matched.iloc[-1]-CAPITAL,
                       peak_bar=peak,trough_bar=trough,drawdown=draw.min(),
                       daily_dd=(daily.Band/daily.Band.cummax().clip(lower=CAPITAL)-1).min(),
                       spot_at_peak=market.spot.loc[peak],perp_at_peak=price.loc[peak],
                       max_lending_gap_days=pd.read_csv(ROOT/"data/lending.csv").timestamp.pipe(pd.to_datetime,utc=True).diff().max().total_seconds()/86400
                       )]).to_csv(OUT/"diagnostics.csv",index=False)
    trades = paths["Band"].loc[lambda p:p.qty!=p.held]
    trades.to_csv(OUT/"band_trades.csv")
    monthly=daily.resample("MS").last()
    monthly.diff().fillna(monthly-CAPITAL).to_csv(OUT/"monthly_pnl.csv")
    # Paired circular block resampling of daily dollar PnL differences.
    delta = daily.Band-daily.Static
    diff = np.diff(np.r_[0,delta])
    rng = np.random.default_rng(7301)
    intervals = []
    for block in [7,14,28]:
        starts = rng.integers(len(diff),size=(5000,int(np.ceil(len(diff)/block))))
        ids = ((starts[:,:,None]+np.arange(block))%len(diff)).reshape(5000,-1)[:,:len(diff)]
        lo,hi = np.quantile(diff[ids].sum(axis=1),[.025,.975])
        intervals.append(dict(block=block,low=lo,high=hi))
    pd.DataFrame(intervals).to_csv(OUT/"bootstrap.csv",index=False)
    fig,(ax,bx)=plt.subplots(2,1,figsize=(7.1,4.4),sharex=True,height_ratios=[3,1],layout="constrained")
    colors=["#303c50","#b5653a","#087e80","#76629b"]
    for (label,series),color in zip(daily.items(),colors):
        ax.plot(series.index,100*(series/CAPITAL-1),label=label,color=color,lw=1.65)
    ax.set_ylabel("Net return (%)")
    ax.legend(ncol=4,frameon=False,fontsize=9)
    bx.fill_between(paths["Band"].index,0,(paths["Band"].qty>0).astype(int).values,step="post",color=colors[2])
    bx.set_yticks([0,1],["Flat","Hedged"])
    bx.set_xlabel("2025 · UTC")
    for axis in [ax,bx]:
        axis.spines[["top","right"]].set_visible(False)
        axis.grid(axis="y",alpha=.2)
    fig.savefig(OUT/"holdout.png",dpi=190)
    plt.close(fig)


if __name__ == "__main__":
    run()
