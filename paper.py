"""Typeset the four-page paper from the frozen experiment tables."""
import csv
from pathlib import Path
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, Table, TableStyle, Image

ROOT=Path(__file__).resolve().parent
RES=ROOT/"results"
story=[]
ink="#17292E"
accent="#166B6C"


def para(text, font="Times-Roman", size=11.7, leading=15.9, space=8, color=ink):
    story.append(Paragraph(text,ParagraphStyle("body",fontName=font,fontSize=size,leading=leading,
                          textColor=color,spaceAfter=space,alignment=TA_LEFT)))


def heading(text):
    para(text,"Helvetica-Bold",15,19,9,accent)


def sub(text):
    para(text,"Helvetica-Bold",10,13,4)


def table(rows,widths):
    t=Table(rows,colWidths=widths,hAlign="LEFT")
    t.setStyle(TableStyle([("FONTNAME",(0,0),(-1,0),"Helvetica-Bold"),
        ("FONTNAME",(0,1),(-1,-1),"Helvetica"),("FONTSIZE",(0,0),(-1,-1),9.5),
        ("TEXTCOLOR",(0,0),(-1,0),colors.HexColor(accent)),("ALIGN",(1,0),(-1,-1),"RIGHT"),
        ("LINEABOVE",(0,0),(-1,0),.8,colors.HexColor(accent)),
        ("LINEBELOW",(0,0),(-1,0),.5,colors.grey),("LINEBELOW",(0,-1),(-1,-1),.5,colors.grey),
        ("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5)]))
    story.extend([t,Spacer(1,8)])


def read(name):
    with (RES/name).open() as f:
        return list(csv.DictReader(f))


def page(canvas,doc):
    w,h=A4
    canvas.setTitle("When does it pay to switch off a Bitcoin basis trade?")
    canvas.setAuthor("Alim Archakov")
    canvas.setFont("Helvetica",8.4)
    canvas.setFillColor(colors.HexColor(accent))
    canvas.drawString(51,h-35,"BITCOIN BASIS TRADING   /   EMPIRICAL STUDY")
    canvas.drawRightString(w-51,31,f"Alim Archakov     /     {doc.page}")
    canvas.setStrokeColor(colors.HexColor("#BCCAC8"))
    canvas.line(51,h-42,w-51,h-42)


def source(label,url):
    para(f'<link href="{escape(url)}" color="{accent}">{escape(label)}</link>',size=10.2,leading=12.4,space=3)


def build():
    summary={r["model"]:r for r in read("summary.csv") if r["period"]=="holdout"}
    para("When does it pay to switch off a Bitcoin basis trade?","Times-Bold",27,30,10)
    para("Alim Archakov","Helvetica",12,15,17)
    heading("Abstract")
    para("A trader who owns Bitcoin and shorts a perpetual can avoid negative funding by closing both legs. Doing so also incurs four executions if the hedge is later restored. I test a cost-based switching rule on Coinbase spot and dYdX perpetual data from 2025. On a $10,000 portfolio in July–December, the rule earns $163 after costs. It saves $31 in execution costs relative to trading the sign of funding, yet earns $21 less than a fixed hedge and $24 less than a USDC lending benchmark. The ranking against the fixed hedge reverses when average dollar exposure is matched retrospectively. Trading less improves a noisy timing signal, but the remaining gain depends on the comparison portfolio.")
    heading("1   The decision to leave a hedge")
    para("A short perpetual earns funding when longs pay to keep leveraged exposure. Buying the same number of BTC in spot removes first-order common price exposure. The cross-venue basis still moves, and either sign of funding can persist. He et al. [1] relate trading costs to bounds on perpetual prices. Krestenko et al. [2] study when a solvent basis trader should transfer collateral or rebalance leverage. I hold the hedge size fixed and ask a narrower question. Does recent funding justify leaving or re-entering the trade once the cost of reversing that decision is included?")
    para("Let S and F denote spot and perpetual prices in dollars per BTC. Let q be BTC held in spot against an equal short, and let u be the sum of oracle price times settled funding rate during an hour, in dollars per BTC. With holdings measured immediately before settlement, the portfolio obeys")
    para("Change in equity = q × change in (S − F) + q × u − execution costs.","Times-Bold",12,16,8,accent)
    para("An expanding perpetual premium therefore hurts the hedge. A positive funding payment offsets part of that loss. Marking both legs at one price would remove the basis term by construction, including its largest excursion in this sample.")
    sub("Accounting and implementation")
    para("The strategy seeks higher terminal net equity subject to matched BTC quantities, nonnegative spot cash and an isolated margin buffer. The replay passes the hourly perpetual close and u divided by that close to fractal-defi’s SimplePerpEntity [6]. This preserves the dollar settlement on the actual oracle notional while allowing the derivative to be valued at its own price. The entity clears trades, realizes PnL, charges perpetual costs and tests maintenance margin. A second ledger verifies the displayed identity after every hour. Positions earn only funding events settled while they were open.")
    story.append(PageBreak())
    heading("2   Market data and portfolio construction")
    para("The sample is the last complete calendar year preceding the study. The dYdX v4 indexer supplies BTC-USD hourly trade candles and funding events with effective timestamps, rates and oracle prices [3]. Coinbase Exchange supplies separate BTC-USD spot closes and BTC volumes [4]. I align 8,760 hours in UTC by candle start and settle each event in its effective hour. Of those hours, 8,755 have one event, three have none, and the remaining two contain two and three events. All 8,760 events enter the ledger. Three absent perpetual candles in October carry the last close for valuation. Execution requires positive reported volume on both legs and an observed close.")
    para("Each evaluation window starts with $10,000. The spot account receives $6,000 and the perpetual account $4,000. Position size is $4,000 divided by the spot close preceding the window. This gives 40% initial notional per leg and approximately unit leverage on the derivative account. Cash earns zero. The experiment assumes prefunded venues, USDC at par, no borrowing and synchronous fills at the scheduled hourly closes. Each side pays 10 bp in spot or 5 bp in perpetual fees plus 2 bp per leg for spread and slippage. These are scenario inputs. Transfer fees, execution latency and volume-tier transitions lie outside the model.")
    sub("A cost-based entry and exit rule")
    para("Once a day, the trader computes the mean of the preceding 168 hourly rates. The current execution candle is excluded. Multiplying the mean by 672 hours gives forecast funding per dollar over H = 28 days. A completed round trip costs approximately 2 × (12 + 7) = 38 bp of one-leg notional. A flat trader enters above +38 bp. A hedged trader exits below −38 bp. Between these levels the position is unchanged. The exit threshold prices a subsequent re-entry. This is a persistence heuristic with a symmetric reversal penalty. An optimal stopping rule would also require a distribution for the duration of the next funding regime.")
    para("The weekly lookback smooths hourly payments across a full trading week. Four weeks specifies how long the trader is willing to wait for the projected carry to recover costs. Neither choice was fitted. January 1–7 initializes the signal. January 8–June 30 is the development window and July 1–December 31 is the holdout. Both start in cash, retain backward-looking market history, and close all positions at the final executable close. The ordinary execution hour starts at 00:00 UTC and closes at 01:00 UTC.")
    sub("Counterfactual portfolios")
    para("Static opens the same BTC quantity on the first bar and never rebalances before the scheduled closing trade. Its initial leverage is fixed and realized leverage drifts. Sign uses the same signal and execution rules with zero switching thresholds. Aave allocates the full account to Ethereum v3 USDC supply, using the latest available DeFiLlama base APY [5] at each hour’s start, compounded hourly, with $5 each for entry and exit. This is an indicative lending return with separate protocol and stablecoin risks.")
    story.append(PageBreak())
    heading("3   Returns, costs and opportunity cost")
    sub("Table 1. July–December 2025, net of entry and final exit")
    rows=[["Portfolio","Net ($)","Return","Max DD","Costs ($)","Switches*"]]
    for k,r in summary.items():
        rows.append([k,f"{float(r['pnl']):,.2f}",f"{float(r['ret']):.2%}",f"{float(r['dd']):.2%}",f"{float(r['cost']):.2f}",r['trades'] if k!="Aave" else "—"])
    table(rows,[82,74,70,72,72,79])
    para("* Paired entry/exit executions, including initial deployment and final close. Drawdowns use hourly marked equity and include initial capital.",size=9.4,leading=12,space=8)
    para("In development, Band earned $88.99, Static $71.22 and Sign $60.61. Out of sample, Band collected $188.56 of funding and earned $1.90 from basis changes, paying $27.33 across four paired executions. Sign traded eight times, paying $58.43. Cost savings explain $31.09 of Band’s $32.29 advantage over Sign using unrounded inputs. Static collected $11.03 more funding and paid $13.51 less in costs. Band’s $3.33 basis advantage only partly offset those losses.")
    story.append(Image(str(RES/"holdout.png"),width=443,height=274))
    para("Figure 1. Daily closing equity relative to the initial $10,000. The lower panel shows Band’s hourly position after each execution. Intraday marks enter maximum drawdown but do not all appear on a daily chart.",size=9.6,leading=12.5)
    para("Band held BTC for 82.0% of test hours. Scaling the fixed hedge to match Band’s realized dollar-notional hours gives 83.8% of the original size and $154.42 net, against Band’s $163.12. This retrospective attribution uses the eventual exposure path. It cannot be used to choose the comparator’s size at inception. From the investor’s original $10,000, lending still produced the highest ending value.")
    story.append(PageBreak())
    heading("4   What survives a change of assumptions?")
    para("At baseline costs, horizons of 14, 28 and 56 days earned $178.06, $163.12 and $143.77. All trailed Static. With the 28-day horizon, halving or doubling the per-leg costs yielded $165.41 and $163.41. Doubling costs also widened the band and reduced executions from four to two. At four times the base costs, Band earned $123.33. The cost experiment therefore changes both the price of a trade and the decision to place it.")
    para("A paired circular block bootstrap resamples consecutive daily dollar-PnL differences between Band and Static. For 5,000 draws of weekly blocks, the central 95% range for the 184-day difference was −$59.60 to +$12.78 around an observed −$21.21. With 14-day blocks the range was −$53.01 to +$6.33. This describes sampling sensitivity under recurring blocks. Four observed switches and one BTC market give little information about performance across future regimes.")
    sub("A drawdown measured from a stale peak")
    para("On October 10 the 22:00 bar had no dYdX candle. The carried perpetual close was $105,736 against a fresh $114,014.76 spot close. For a hedged BTC position that gap created a temporary marked gain. Its subsequent reversal accounts for Band’s 2.99% hourly peak-to-trough drawdown. Daily closes give 1.04%. Neither valuation establishes the price at which both legs could have been closed during the disruption. No Band trade took place then.")
    para("The minimum simulated margin surplus for Band was $3,541 using hourly perpetual highs and a 5% maintenance stress. Missing highs and trade-to-oracle deviations limit that check. The largest Band fill was 0.90% of the smaller leg’s hourly BTC volume. Hourly volume gives no depth guarantee at the close. Aave’s comparatively smooth curve likewise omits depegs, bad debt and withdrawal delays. Its $3.07 advantage over Static is smaller than a modest change in deployment costs.")
    sub("Conclusion")
    para("Pricing the reversal reduces the cost of chasing a sign change. The test provides no reliable evidence that a trader should abandon a fixed BTC hedge on this signal alone. The most informative extension would replay both legs against synchronized quotes during the October dislocation and test the frozen rule on a second market.")
    sub("References and reproducibility")
    source("[1] He, Manela, Ross & von Wachter. Fundamentals of Perpetual Futures. arXiv:2212.06888.","https://arxiv.org/abs/2212.06888")
    source("[2] Krestenko et al. Dynamic Collateral Control for Permissionless Spot Perpetual Basis Trading. arXiv:2605.05089.","https://arxiv.org/abs/2605.05089")
    source("[3] dYdX Chain. Funding mechanics and hourly settlement.","https://docs.dydx.xyz/concepts/trading/funding")
    source("[4] Coinbase Exchange. Historical product candles.","https://docs.cdp.coinbase.com/api-reference/exchange-api/rest-api/products/get-product-candles")
    source("[5] DeFiLlama. Ethereum Aave v3 USDC base APY series.","https://yields.llama.fi/chart/aa70268e-4b52-42bf-a116-608b370f9501")
    source("[6] Logarithm Labs. fractal-defi, revision 5a281205. SimplePerpEntity handles clearing, funding, fees and margin. Code and data accompany this paper.","https://github.com/Logarithm-Labs/fractal-defi/tree/5a2812054f9fba669c6c829f9d8b4b9ed7cc0586")
    doc=SimpleDocTemplate(str(ROOT/"whitepaper.pdf"),pagesize=A4,leftMargin=45,rightMargin=45,
                          topMargin=51,bottomMargin=41,author="Alim Archakov")
    doc.build(story,onFirstPage=page,onLaterPages=page)


if __name__ == "__main__":
    build()
