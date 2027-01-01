#property copyright "BentelySniperBridge"
#property version   "1.00"
#property description "Scalping EA with news filter and dashboard. Test on DEMO first."
#include <Trade\Trade.mqh>

input group "Safety"
input bool   InpAllowLive    = false;   // Allow trading on a LIVE account
input long   InpMagic        = 20261228;
input double InpDailyLossPct = 0;       // Daily loss limit % (0 = off, you stop it yourself)
input double InpMaxSpreadATR = 0.20;    // Max spread as a fraction of ATR

input group "Lot sizing"
input double InpRiskSmall    = 0.50;    // Risk % per entry, smaller accounts
input double InpRiskBig      = 0.25;    // Risk % per entry, big accounts
input double InpBigEquity    = 10000;   // "Big account" starts at this equity
input double InpMaxLot       = 5.0;     // Hard lot cap

input group "Mode is set by the chart: M1-M5 scalping, M15-H1 intraday, H4+ swing"
input double InpBE_ATR       = 1.0;     // Move stop to entry after this profit
input double InpTrailStart   = 1.5;
input double InpTrail_ATR    = 1.0;

input group "Scaling and basket exit (hedging accounts)"
input double InpSmallEquity  = 1000;    // Below: 1 entry per signal. Below big: 2. Above: 3
input double InpAddStepATR   = 1.2;     // Price must move this far past the last entry
input double InpAddFactor    = 0.5;     // Add size compared with a normal entry
input double InpBasketStart  = 0.5;     // Basket trail starts at this profit (% of equity)
input double InpBasketGive   = 30;      // Close all if this % of peak basket profit is lost

input group "Sniper entries, profit locking and exits"
input bool   InpSMC          = true;    // Strategy: market structure, order blocks, sweeps, volume
input double InpVolMult      = 1.3;     // Volume must be this many times the 20-candle average
input bool   InpHoldForTarget = true;   // Hold for the equity step: no early profit exits
input bool   InpNoLimit      = true;    // While winning, keep adding protected positions
input double InpMinMargin    = 300;     // No more adds below this margin level %
input bool   InpOHLC         = true;    // OHLC structure method: M5 and M15 aligned, attach to M1
input bool   InpRunner       = false;   // OHLC: no fixed target, the trailing ladder exits
input bool   InpBreakout     = false;   // OHLC: also enter a breakout without waiting for a retest
input double InpZoneVolume   = 1.0;     // OHLC: entry candle volume against its 20-bar average
input double InpLadderPct    = 5;       // Lock account gains in steps of this % (0 = off)
input bool   InpUseModel     = true;    // Skip setups the trained setup model scores poorly
input bool   InpExternalOnly = true;    // OHLC: enter only on pullbacks to the M5/M15 external zone
input bool   InpTopDown      = true;    // Top-down: H4 rejection, then H1, M30, M15, M5 and M1 shift
input int    InpTouchBars    = 24;      // Top-down: H1 candles in which the H4 level must have been touched
input bool   InpSmartLock    = true;    // Lock profit when M1 / M5 candles signal a reversal
input double InpArmRange     = 3.0;     // Protection starts after this many M5 candle ranges of profit
input double InpLockM5       = 0.7;     // Share of profit locked on an M5 reversal candle
input bool   InpChartModel   = true;    // Chart model: level, rejection, market structure shift, target
input ENUM_TIMEFRAMES InpMssTF = PERIOD_M5;  // Chart model: timeframe that must shift structure
input double InpGoldFrom     = 0.618;   // Chart model: premium / discount zone starts at this Fib retracement
input int    InpRejectBars   = 24;      // Chart model: M5 candles in which the level must have been touched
input bool   InpUseVote      = true;    // Ask the model voter (mt5/voter.py) about each live setup
input bool   InpM5Confirm    = true;    // Never enter until M5 structure has turned the same way
input bool   InpRetest       = true;    // Higher external reached, lower structure shifts: enter on the retest
input bool   InpAlignSetup   = true;    // M5 + M15 external zones aligned: enter on an M5 reversal pattern
input bool   InpAlignOnly    = false;   // Trade ONLY the aligned M5 + M15 setup
input double InpModelRR      = 1.5;     // Chart model: minimum reward to risk
input double InpGoalPct      = 10;      // Top-down: size the trade to earn this % of equity at its target
input double InpMaxRiskPct   = 2.0;     // Top-down: never risk more than this % to reach that goal
input double InpBankPct      = 80;      // Top-down: % of the position closed when the goal or target is reached
input double InpReactVol     = 1.2;     // Top-down: reaction candle volume against its 20-bar average
input int    InpReactBars    = 10;      // Top-down: M1 candles since price touched the M15 level
input double InpOhlcRisk     = 0.5;     // Pullback mode: % of equity risked per trade (1:2 earns twice this)
input double InpSafeAt       = 0.7;     // Move the stop to entry once profit reaches this many R
input double InpRevLock      = 0.6;     // Share of profit locked when M1 and M5 both reverse
input double InpSLBuffer     = 0.10;    // Pullback mode: stop this far beyond the zone (M5 candle ranges)
input int    InpShiftBars    = 30;      // Pullback mode: M1 turn must start within this many candles
input double InpStopM5       = 1.0;     // OHLC: stop buffer and minimum, in average M5 candle ranges
input int    InpCooldownMin  = 15;      // OHLC: minutes to wait after a losing trade
input double InpMinRR        = 2.0;     // OHLC: skip unless the target is this many times the risk
input int    InpTFAgree      = 2;       // How many of M15, M30, H1 must agree (0 = off, 3 = all)
input bool   InpFollowTrend  = true;    // Only trade the way price is moving now
input bool   InpCutOnBreak   = true;    // Close a losing trade when structure breaks against it
input bool   InpStraddle     = false;   // Breakout straddle: buy stop + sell stop with fast trailing
input double InpStraddleDist = 0.6;     // Straddle: distance of the pending orders (ATR)
input double InpStraddleSL   = 0.8;     // Straddle: stop loss (ATR)
input double InpStraddleTrail= 0.4;     // Straddle: trailing distance once in profit (ATR)
input bool   InpConfirm      = true;    // Wait for the next candle to confirm a setup
input double InpSpikeATR     = 2.5;     // A candle this many ATR wide is a spike: do not chase
input int    InpSpikeWait    = 3;       // Candles to stand aside after a spike
input bool   InpReversalExit = true;    // Close profitable trades when reversal signs appear
input double InpStepPct      = 0;      // Bank all profit each time equity grows this % (0 = off)
input bool   InpFastEntry    = false;   // Enter inside the candle on a momentum breakout
input double InpTargetPct    = 10;      // Position profit (% of equity) that starts tight trailing (0 = off)
input double InpTargetLock   = 0.8;     // Share of profit locked once the target is reached
input int    InpSweepBars    = 12;      // Bars used to find liquidity sweeps and breakouts
input double InpLockStart    = 0.8;     // ATR profit at which profit locking starts
input double InpLockPct      = 0.5;     // Share of the gain to lock (0 to 0.9)
input double InpPartialAt    = 1.0;     // ATR profit for partial close (hedging)
input double InpPartialPct   = 50;      // Percent of the position to bank (0 = off)
input double InpExitRSI      = 85;      // Take profit when RSI is this stretched


input group "Intraday scalping"
input bool   InpFollowSignal = true;    // Also enter on a fresh website model signal
input int    InpCloseHour    = 24;      // Server hour to stop and close (24 = trade all day)
input int    InpMaxPerDay    = 0;       // Max entries per day on this chart (0 = no limit)

input group "News"
input bool   InpUseNews      = true;
input int    InpNewsBefore   = 15;      // Minutes with no entries before high impact news
input int    InpNewsWait     = 2;       // Minutes to let the spike settle
input int    InpNewsWindow   = 30;      // Minutes to trade in the surprise direction

input group "Website"
input string InpSiteURL       = "https://bentelysniperbridge.vercel.app";
input string InpToken         = "";      // Bridge token from the Broker accounts page
input bool   InpUseSignal     = true;    // Block entries against a fresh website signal
input bool   InpHeadlineBlock = true;    // Pause entries on a risky central bank headline
input int    InpPanelY        = 75;      // Panel distance from top (below one-click buttons)

#define P "BSB_"
ENUM_TIMEFRAMES highTF[3] = {PERIOD_M15, PERIOD_M30, PERIOD_H1};
int highFast[3], highSlow[3];

ENUM_TIMEFRAMES gTF, gTrend;
double gSL, gTP;
int gHold;              // minutes, 0 = no limit
long gMagic;
string gModeName;
string entryReason = "";
string siteSignal = "none", siteModel = "n/a", headline = "none", pUp = "0", siteState = "not connected";
int siteAge = 9999; bool siteRisk = false;
datetime siteOk = 0, siteTried = 0, statsTried = 0;
string perf[3];
string feed[5], cal[4];
color calColor[4];
datetime calRead = 0;
CTrade trade;
int hFast, hSlow, hPull, hRsi, hAtr;
struct Structure { int trend; double zoneLow, zoneHigh, breaker, extHigh, extLow; datetime extTime; };
struct Setup { ulong ticket; datetime when; double f[6]; double riskMoney; };
Setup setups[];
Structure s5, s15, s30, s60, s240;
datetime usedZone = 0;
double smcStop = 0, obHigh = 0, obLow = 0;
int obDir = 0, smcDir = 0, pendingDir = 0;
string smcWhy = "";
string exitReason = "", closedWhy = "";
double closedPL = 0; int closedCount = 0;
datetime closedAt = 0, fastBar = 0, lastBar = 0, newsChecked = 0;
int dayEntries = 0, entryDay = 0;
bool paused = false, minimized = false;
int newsState = 0, newsBias = 0;       // state: 0 normal, 1 blocked, 2 reaction
string newsText = "none", gStatus = "starting";

string GV(string k) { return P + (string)AccountInfoInteger(ACCOUNT_LOGIN) + "_" + k; }
bool IsDemo() { return AccountInfoInteger(ACCOUNT_TRADE_MODE) == ACCOUNT_TRADE_MODE_DEMO; }
bool Halted() { return GlobalVariableGet(GV("halt")) > 0; }

void SetMode()
{
   gTF = (ENUM_TIMEFRAMES)_Period;
   int m = PeriodSeconds(gTF) / 60;
   gMagic = InpMagic + m;                // each chart timeframe manages its own trades
   gTrend = m <= 1 ? PERIOD_M5 : m <= 5 ? PERIOD_M15 : m <= 15 ? PERIOD_H1 : m <= 60 ? PERIOD_H4 : PERIOD_D1;
   if(m <= 5)       { gModeName = "SCALP";    gSL = 1.5; gTP = 3.0; gHold = 60; }
   else if(m <= 60) { gModeName = "INTRADAY"; gSL = 1.8; gTP = 4.0; gHold = 480; }
   else             { gModeName = "SWING";    gSL = 2.0; gTP = 5.0; gHold = 0; }
}

bool Ours(long magic) { return magic >= InpMagic && magic < InpMagic + 100000; }

int OnInit()
{
   if(MQLInfoInteger(MQL_TESTER)) GlobalVariablesDeleteAll(P);
   SetMode();
   for(int i = 0; i < 3; i++)
   {
      highFast[i] = iMA(_Symbol, highTF[i], 20, 0, MODE_EMA, PRICE_CLOSE);
      highSlow[i] = iMA(_Symbol, highTF[i], 50, 0, MODE_EMA, PRICE_CLOSE);
   }
   hFast = iMA(_Symbol, gTrend, 50, 0, MODE_EMA, PRICE_CLOSE);
   hSlow = iMA(_Symbol, gTrend, 200, 0, MODE_EMA, PRICE_CLOSE);
   hPull = iMA(_Symbol, gTF, 20, 0, MODE_EMA, PRICE_CLOSE);
   hRsi  = iRSI(_Symbol, gTF, 7, PRICE_CLOSE);
   hAtr  = iATR(_Symbol, gTF, 14);
   if(hFast == INVALID_HANDLE || hSlow == INVALID_HANDLE || hPull == INVALID_HANDLE ||
      hRsi == INVALID_HANDLE || hAtr == INVALID_HANDLE) return INIT_FAILED;
   trade.SetExpertMagicNumber(gMagic);
   trade.SetTypeFillingBySymbol(_Symbol);
   trade.SetDeviationInPoints(20);
   ChartSetInteger(0, CHART_EVENT_MOUSE_WHEEL, true);
   ChartSetInteger(0, CHART_EVENT_MOUSE_MOVE, true);
   EventSetTimer(1);
   Draw();
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason) { ObjectsDeleteAll(0, "ZN_"); WriteSetups(); EventKillTimer(); DeletePending(); ChartSetInteger(0, CHART_MOUSE_SCROLL, true); ObjectsDeleteAll(0, P); }
void OnTimer() { DailyGuard(); CheckNews(); FlushCloses(); ReadCalendar(); SyncSite(); Stats(); Draw(); }

int Http(string method, string path, string body, string &reply)
{
   char data[], result[]; string headers = "Authorization: Bearer " + InpToken + "\r\nContent-Type: application/json\r\n", resp;
   int n = StringToCharArray(body, data, 0, WHOLE_ARRAY, CP_UTF8) - 1;
   ArrayResize(data, MathMax(n, 0));
   int code = WebRequest(method, InpSiteURL + "/api/v1/" + path, headers, 4000, data, result, resp);
   reply = CharArrayToString(result, 0, WHOLE_ARRAY, CP_UTF8);
   return code;
}

string Field(string text, string key)
{
   string lines[];
   for(int i = StringSplit(text, '\n', lines) - 1; i >= 0; i--)
      if(StringFind(lines[i], key + "=") == 0) return StringSubstr(lines[i], StringLen(key) + 1);
   return "";
}

// Every position the terminal still holds, so the website can clear ones already closed
string Tickets()
{
   string list = "";
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(t > 0) list += (list == "" ? "" : ",") + (string)t;
   }
   return list;
}

// Signals, headlines and the subscription check, plus account tracking on the website
void SyncSite()
{
   if(MQLInfoInteger(MQL_TESTER) || TimeLocal() - siteTried < 30) return;
   siteTried = TimeLocal();
   if(InpToken == "") { siteState = "add your token"; return; }
   string r;
   int code = Http("GET", "ea/feed?symbol=" + _Symbol + "&tf=" + StringSubstr(EnumToString(gTF), 7), "", r);
   if(code == 402) { siteState = "no active plan"; siteOk = 0; return; }
   if(code == 401) { siteState = "bad token"; siteOk = 0; return; }
   if(code != 200) { siteState = code == -1 ? "allow URL in options" : "error " + (string)code; return; }
   siteOk = TimeLocal(); siteState = "connected";
   siteSignal = Field(r, "signal"); pUp = Field(r, "p_up"); siteModel = Field(r, "model");
   siteAge = (int)StringToInteger(Field(r, "age")); headline = Field(r, "headline");
   siteRisk = Field(r, "risk") == "1";
   for(int i = 0; i < 5; i++) feed[i] = Field(r, "n" + (string)i);
   Http("POST", "snapshot", StringFormat("{\"balance\":%.2f,\"equity\":%.2f,\"open_positions\":%d,\"leverage\":%d,\"currency\":\"%s\",\"demo\":%s,\"tickets\":[%s]}",
        AccountInfoDouble(ACCOUNT_BALANCE), AccountInfoDouble(ACCOUNT_EQUITY), PositionsTotal(),
        (int)AccountInfoInteger(ACCOUNT_LEVERAGE), AccountInfoString(ACCOUNT_CURRENCY), IsDemo() ? "true" : "false", Tickets()), r);
}

void Notify(string message)
{
   if(MQLInfoInteger(MQL_TESTER) || InpToken == "") return;
   StringReplace(message, "\"", "'");
   string r;
   Http("POST", "events", "{\"message\":\"" + message + "\"}", r);
}

void FlushCloses()
{
   if(closedCount == 0 || TimeLocal() - closedAt < 3) return;
   Notify(StringFormat("%s CLOSED %d order(s): %s%.2f %s. %s. %s", _Symbol, closedCount, closedPL >= 0 ? "PROFIT +" : "LOSS ",
          closedPL, AccountInfoString(ACCOUNT_CURRENCY), closedWhy, IsDemo() ? "Demo" : "Real"));
   closedCount = 0; closedPL = 0;
}

// Report each new entry to the website
void OnTradeTransaction(const MqlTradeTransaction &t, const MqlTradeRequest &req, const MqlTradeResult &res)
{
   if(t.type != TRADE_TRANSACTION_DEAL_ADD || MQLInfoInteger(MQL_TESTER) || InpToken == "" || !HistoryDealSelect(t.deal)) return;
   if(HistoryDealGetInteger(t.deal, DEAL_MAGIC) != gMagic || HistoryDealGetString(t.deal, DEAL_SYMBOL) != _Symbol) return;
   if(HistoryDealGetInteger(t.deal, DEAL_ENTRY) == DEAL_ENTRY_OUT)
   {
      long why = HistoryDealGetInteger(t.deal, DEAL_REASON);
      closedWhy = why == DEAL_REASON_SL ? "Stop or trailing stop hit" : why == DEAL_REASON_TP ? "Take profit hit" : exitReason;
      closedPL += HistoryDealGetDouble(t.deal, DEAL_PROFIT) + HistoryDealGetDouble(t.deal, DEAL_SWAP) + HistoryDealGetDouble(t.deal, DEAL_COMMISSION);
      closedCount++; closedAt = TimeLocal();
      if(!MQLInfoInteger(MQL_TESTER) && InpToken != "")
      {
         string reply;
         Http("POST", "closes", StringFormat("{\"ticket\":%I64u,\"profit\":%.2f,\"reason\":\"%s\",\"open\":%s}", t.position,
              HistoryDealGetDouble(t.deal, DEAL_PROFIT) + HistoryDealGetDouble(t.deal, DEAL_SWAP) + HistoryDealGetDouble(t.deal, DEAL_COMMISSION),
              closedWhy, PositionSelectByTicket(t.position) ? "true" : "false"), reply);
      }
      return;
   }
   if(HistoryDealGetInteger(t.deal, DEAL_ENTRY) != DEAL_ENTRY_IN) return;
   string r, side = HistoryDealGetInteger(t.deal, DEAL_TYPE) == DEAL_TYPE_BUY ? "buy" : "sell";
   double sl = PositionSelectByTicket(t.position) ? PositionGetDouble(POSITION_SL) : 0;
   int code = Http("POST", "trades", StringFormat("{\"symbol\":\"%s\",\"side\":\"%s\",\"volume\":%.2f,\"entry_price\":%f,\"stop_loss\":%f,\"ticket\":%I64u,\"mode\":\"%s\",\"reason\":\"%s\",\"quiet\":true}",
        _Symbol, side, HistoryDealGetDouble(t.deal, DEAL_VOLUME), HistoryDealGetDouble(t.deal, DEAL_PRICE), sl, t.order, IsDemo() ? "demo" : "live", entryReason), r);
   if(code != 201) Print("Website did not record the trade: ", code, " ", r);
}

// Closed-trade results for this EA: today, 7 days, 30 days
void Stats()
{
   if(TimeLocal() - statsTried < 10) return;
   statsTried = TimeLocal();
   datetime now = TimeTradeServer(), since[3];
   since[0] = now - now % 86400; since[1] = now - 7 * 86400; since[2] = now - 30 * 86400;
   int n[3] = {0, 0, 0}, w[3] = {0, 0, 0}; double pl[3] = {0, 0, 0};
   if(!HistorySelect(since[2] < since[0] ? since[2] : since[0], now + 3600)) return;
   for(int i = HistoryDealsTotal() - 1; i >= 0; i--)
   {
      ulong d = HistoryDealGetTicket(i);
      if(HistoryDealGetInteger(d, DEAL_MAGIC) != gMagic || HistoryDealGetInteger(d, DEAL_ENTRY) != DEAL_ENTRY_OUT) continue;
      double p = HistoryDealGetDouble(d, DEAL_PROFIT) + HistoryDealGetDouble(d, DEAL_SWAP) + HistoryDealGetDouble(d, DEAL_COMMISSION);
      for(int k = 0; k < 3; k++)
         if(HistoryDealGetInteger(d, DEAL_TIME) >= since[k]) { n[k]++; pl[k] += p; if(p > 0) w[k]++; }
   }
   for(int k = 0; k < 3; k++)
      perf[k] = StringFormat("%.2f  |  %d  |  %.0f%%", pl[k], n[k], n[k] > 0 ? 100.0 * w[k] / n[k] : 0);
}

bool Gates(double atr)
{
   if(!IsDemo() && !InpAllowLive) { gStatus = "LIVE account: trading disabled"; return false; }
   if(Halted())                   { gStatus = "Daily loss limit hit"; return false; }
   if(paused)                     { gStatus = "Paused"; return false; }
   MqlDateTime now;
   TimeToStruct(TimeTradeServer(), now);
   if(entryDay != now.day_of_year) { entryDay = now.day_of_year; dayEntries = 0; }
   if(gHold > 0 && now.hour >= InpCloseHour) { gStatus = "Day finished"; return false; }
   if(InpMaxPerDay > 0 && dayEntries >= InpMaxPerDay && !(InpNoLimit && AccountInfoDouble(ACCOUNT_EQUITY) > GlobalVariableGet(GV("eq")))) { gStatus = "Daily entry limit reached"; return false; }
   bool tester = (bool)MQLInfoInteger(MQL_TESTER);
   if(!tester && (siteOk == 0 || TimeLocal() - siteOk > 600)) { gStatus = "Subscription: " + siteState; return false; }
   if(InpHeadlineBlock && siteRisk) { gStatus = "Risky headline: waiting"; return false; }
   if(newsState == 1)             { gStatus = "Waiting for news to pass"; return false; }
   if(SymbolInfoDouble(_Symbol, SYMBOL_ASK) - SymbolInfoDouble(_Symbol, SYMBOL_BID) > atr * InpMaxSpreadATR)
                                  { gStatus = "Spread too wide"; return false; }
   return true;
}

// Protected highs/lows: a close beyond them sets the trend, the wick at the origin is the zone
Structure ReadStructure(ENUM_TIMEFRAMES tf)
{
   Structure st = {0, 0, 0, 0, 0, 0, 0};
   MqlRates r[];
   int n = CopyRates(_Symbol, tf, 0, 300, r);       // oldest first, last one still forming
   if(n < 50) return st;
   double hi = r[0].high, lo = r[0].low;
   int lastBear = 0, lastBull = 0;
   bool pulled = false;
   for(int i = 1; i < n - 1; i++)
   {
      bool bull = r[i].close > r[i].open;
      int dir = r[i].close > hi ? 1 : r[i].close < lo ? -1 : 0;
      if(dir != 0 && (dir != st.trend || pulled))
      {
         int m = dir > 0 ? lastBear : lastBull;     // the external candle that started the break
         for(int k = m; k <= i; k++)
            if(dir > 0 ? r[k].low < r[m].low : r[k].high > r[m].high) m = k;
         st.breaker = dir > 0 ? hi : lo;     // broken level, now expected to flip its role
         st.extHigh = r[m].high; st.extLow = r[m].low; st.extTime = r[m].time;
         st.trend = dir; pulled = false;
         st.zoneLow  = dir > 0 ? r[m].low : MathMax(r[m].open, r[m].close);
         st.zoneHigh = dir > 0 ? MathMin(r[m].open, r[m].close) : r[m].high;
         if(dir > 0) { hi = r[i].high; lo = r[m].low; } else { lo = r[i].low; hi = r[m].high; }
      }
      else if(st.trend > 0) { if(!bull) pulled = true; if(!pulled) hi = MathMax(hi, r[i].high); }
      else if(st.trend < 0) { if(bull) pulled = true;  if(!pulled) lo = MathMin(lo, r[i].low); }
      else { hi = MathMax(hi, r[i].high); lo = MathMin(lo, r[i].low); }
      if(bull) lastBull = i; else lastBear = i;
   }
   return st;
}

// Nearest M15 resistance (for buys) or support (for sells) that price has not closed through
double Target(int d, double price)
{
   MqlRates r[];
   int n = CopyRates(_Symbol, PERIOD_M15, 0, 300, r);
   double best = 0, beyond = d > 0 ? 0 : DBL_MAX;    // furthest close seen since each candle
   for(int i = n - 2; i > 0; i--)
   {
      double edge = d > 0 ? MathMax(r[i].open, r[i].close) : MathMin(r[i].open, r[i].close);
      double tip = d > 0 ? r[i].high : r[i].low;
      bool opposite = (r[i].close - r[i].open) * d < 0;
      bool fresh = d > 0 ? beyond <= tip : beyond >= tip;
      if(opposite && fresh && (edge - price) * d > 0 && (best == 0 || (edge - best) * d < 0)) best = edge;
      beyond = d > 0 ? MathMax(beyond, r[i].close) : MathMin(beyond, r[i].close);
   }
   return best;
}

// Entry: both timeframes agree, the last candle dips into an M5 wick zone and closes back in trend
// Pin bar, engulfing, or an indecision candle that the next candle breaks, in direction d
string Pattern(int d)
{
   double o = iOpen(_Symbol, gTF, 1), c = iClose(_Symbol, gTF, 1), h = iHigh(_Symbol, gTF, 1), l = iLow(_Symbol, gTF, 1);
   double o2 = iOpen(_Symbol, gTF, 2), c2 = iClose(_Symbol, gTF, 2), h2 = iHigh(_Symbol, gTF, 2), l2 = iLow(_Symbol, gTF, 2);
   double body = MathAbs(c - o), range = h - l;
   if(range <= 0) return "";
   double wick = d > 0 ? MathMin(o, c) - l : h - MathMax(o, c);
   if(wick >= body * 2 && wick >= range * 0.55) return "pin bar";
   if((c - o) * d > 0 && (c2 - o2) * d < 0 && (c - o2) * d >= 0 && body > MathAbs(c2 - o2)) return "engulfing";
   if(h2 > l2 && MathAbs(c2 - o2) <= (h2 - l2) * 0.3 && (c - o) * d > 0 && (d > 0 ? c > h2 : c < l2)) return "indecision break";
   return "";
}

// The last two candles reached the external candle that started the move, and price has not closed beyond it
bool AtExternal(const Structure &st, int d, double tolerance)
{
   if(st.trend != d || st.extTime == 0) return false;
   double reach = d > 0 ? MathMin(iLow(_Symbol, gTF, 1), iLow(_Symbol, gTF, 2)) : MathMax(iHigh(_Symbol, gTF, 1), iHigh(_Symbol, gTF, 2));
   double near = d > 0 ? st.extHigh : st.extLow, end = d > 0 ? st.extLow : st.extHigh;
   return (near + d * tolerance - reach) * d >= 0 && (iClose(_Symbol, gTF, 1) - end) * d > 0;
}

// Next unretraced run of 2+ opposite M15 candles: returns its protected far edge, gate = near edge
double CleanRange(int d, double price, double &gate)
{
   MqlRates r[];
   int n = CopyRates(_Symbol, PERIOD_M15, 0, 300, r);
   double best = 0, reached = d > 0 ? 0 : DBL_MAX;     // how far price has come back since
   gate = 0;
   for(int i = n - 2; i > 1; i--)
   {
      int run = 0;
      while(i - run > 0 && (r[i - run].close - r[i - run].open) * d < 0) run++;
      if(run >= 2)
      {
         double nearEdge = r[i].close, farEdge = r[i - run + 1].open;
         bool clean = d > 0 ? reached < nearEdge : reached > nearEdge;
         if(clean && (nearEdge - price) * d > 0 && (best == 0 || (nearEdge - gate) * d < 0)) { gate = nearEdge; best = farEdge; }
      }
      for(int k = 0; k <= MathMax(run - 1, 0); k++)
         reached = d > 0 ? MathMax(reached, r[i - k].high) : MathMin(reached, r[i - k].low);
      i -= MathMax(run - 1, 0);
   }
   return best;
}

void DrawLevel(string name, datetime from, double a, double b, color c, string text)
{
   string n = "ZN_" + name;
   ObjectDelete(0, n);
   ObjectDelete(0, n + "t");
   if(a == 0 || b == 0 || from == 0) return;
   ObjectCreate(0, n, OBJ_RECTANGLE, 0, from, a, TimeCurrent() + 1800, b);
   ObjectSetInteger(0, n, OBJPROP_COLOR, c);
   ObjectSetInteger(0, n, OBJPROP_WIDTH, 2);
   ObjectCreate(0, n + "t", OBJ_TEXT, 0, TimeCurrent(), MathMax(a, b));
   ObjectSetString(0, n + "t", OBJPROP_TEXT, text);
   ObjectSetInteger(0, n + "t", OBJPROP_COLOR, c);
}

// One 2px box per external candle. Its name holds the candle time, so earlier levels stay on the chart
void MarkExternal(const Structure &st, string tf, color up, color down)
{
   if(st.trend == 0 || st.extTime == 0) return;
   string side = st.trend > 0 ? " external low" : " external high";
   string n = "ZN_" + tf + "_" + (string)(long)st.extTime + (st.trend > 0 ? "L" : "H");
   color col = st.trend > 0 ? up : down;
   if(ObjectFind(0, n) < 0)
   {
      ObjectCreate(0, n, OBJ_RECTANGLE, 0, st.extTime, st.extHigh, TimeCurrent(), st.extLow);
      ObjectSetInteger(0, n, OBJPROP_COLOR, col);
      ObjectSetInteger(0, n, OBJPROP_WIDTH, 2);
      ObjectCreate(0, n + "t", OBJ_TEXT, 0, st.extTime, st.extHigh);
      ObjectSetString(0, n + "t", OBJPROP_TEXT, tf + side);
      ObjectSetInteger(0, n + "t", OBJPROP_COLOR, col);
   }
   ObjectSetInteger(0, n, OBJPROP_TIME, 1, TimeCurrent() + 900);
}

void MarkAll()
{
   MarkExternal(s5,   "M5",  C'0,150,0',   C'255,140,0');
   MarkExternal(s15,  "M15", C'0,110,255', C'220,20,60');
   MarkExternal(s30,  "M30", C'85,107,47',  C'138,90,0');
   MarkExternal(s60,  "H1",  C'0,139,139', C'199,21,133');
   MarkExternal(s240, "H4",  C'0,0,139',   C'128,0,0');
}

// What the EA is watching, visible on the chart and in the visual tester
void DrawPlan()
{
   int d = (s5.trend != 0 && s5.trend == s15.trend) ? s5.trend : 0;
   double price = SymbolInfoDouble(_Symbol, SYMBOL_BID), gate = 0;
   double target = d != 0 ? CleanRange(d, price, gate) : 0;
   DrawLevel("zone", d != 0 ? s5.extTime : 0, s5.extLow, s5.extHigh, d > 0 ? clrGreen : clrRed,
             d > 0 ? "M5 external low: wait to BUY" : "M5 external high: wait to SELL");
   DrawLevel("target", d != 0 ? s5.extTime : 0, gate, target, clrDodgerBlue, "Target range");
}

bool InZone(const Structure &st, int d, double tip, double tolerance)
{
   if(st.trend != d || st.extTime == 0) return false;
   double near = d > 0 ? st.extHigh : st.extLow, end = d > 0 ? st.extLow : st.extHigh;
   return (near + d * tolerance - tip) * d >= 0 && (tip - end + d * tolerance) * d >= 0;
}

int HigherCount(int d) { return (s30.trend == d) + (s60.trend == d) + (s240.trend == d); }

// A higher timeframe against us has its external zone here: a reversal is expected, so no entry
bool Opposed(int d, double price)
{
   Structure st[3];
   st[0] = s30; st[1] = s60; st[2] = s240;
   for(int i = 0; i < 3; i++)
      if(st[i].trend == -d && price >= st[i].extLow && price <= st[i].extHigh) return true;
   return false;
}

// The M15 external high/low, cut short where an opposing higher timeframe zone sits first
double CascadeTarget(int d, double price)
{
   int bars = MathMax(iBarShift(_Symbol, PERIOD_M15, s15.extTime), 1);
   double target = d > 0 ? iHigh(_Symbol, PERIOD_M15, iHighest(_Symbol, PERIOD_M15, MODE_HIGH, bars + 1, 0))
                         : iLow(_Symbol, PERIOD_M15, iLowest(_Symbol, PERIOD_M15, MODE_LOW, bars + 1, 0));
   Structure st[3];
   st[0] = s30; st[1] = s60; st[2] = s240;
   bool countertrend = false;
   for(int i = 0; i < 3; i++)
   {
      if(st[i].trend != -d) continue;
      countertrend = true;
      double edge = d > 0 ? st[i].extLow : st[i].extHigh;
      if((edge - price) * d > 0 && (target - edge) * d > 0) target = edge;
   }
   // With every higher timeframe behind us and no level ahead, leave room for three times the risk
   if((target - price) * d <= 0) target = 0;
   return target;
}

// Last closed M5 candle closed through the most recent candle that pushed our way
bool M5Reversal(int d)
{
   for(int i = 2; i < 12; i++)
      if((iClose(_Symbol, PERIOD_M5, i) - iOpen(_Symbol, PERIOD_M5, i)) * d > 0)
         return (iClose(_Symbol, PERIOD_M5, 1) - (d > 0 ? iLow(_Symbol, PERIOD_M5, i) : iHigh(_Symbol, PERIOD_M5, i))) * d < 0;
   return false;
}

void OhlcEntry(double atr)
{
   for(int i = PositionsTotal() - 1; i >= 0; i--) if(Mine(i)) { gStatus = "Managing trade"; return; }
   if(InpCooldownMin > 0 && HistorySelect(TimeCurrent() - InpCooldownMin * 60, TimeCurrent() + 60))
      for(int i = HistoryDealsTotal() - 1; i >= 0; i--)
      {
         ulong deal = HistoryDealGetTicket(i);
         if(HistoryDealGetInteger(deal, DEAL_MAGIC) == gMagic && HistoryDealGetString(deal, DEAL_SYMBOL) == _Symbol &&
            HistoryDealGetInteger(deal, DEAL_ENTRY) == DEAL_ENTRY_OUT && HistoryDealGetDouble(deal, DEAL_PROFIT) < 0)
         { gStatus = "Cooling down after a loss"; return; }
      }
   int d = s5.trend;
   if(d == 0 || s15.trend != d) { gStatus = "Waiting: M5 and M15 not aligned"; return; }
   double o = iOpen(_Symbol, gTF, 1), c = iClose(_Symbol, gTF, 1);
   double tip = d > 0 ? iLow(_Symbol, gTF, 1) : iHigh(_Symbol, gTF, 1);
   if(!InpExternalOnly && ((c - o) * d <= 0 || (c - iClose(_Symbol, gTF, 2)) * d <= 0)) { gStatus = "Aligned: waiting for rejection candle"; return; }
   MqlRates m[];
   ArraySetAsSeries(m, true);
   if(CopyRates(_Symbol, PERIOD_M5, 0, 8, m) < 8) return;
   double far = 0; datetime zone = 0; string why = "";
   double range5 = 0;
   for(int i = 1; i <= 14; i++) range5 += (iHigh(_Symbol, PERIOD_M5, i) - iLow(_Symbol, PERIOD_M5, i)) / 14.0;
   if(InpExternalOnly)
   {
      double o5 = iOpen(_Symbol, PERIOD_M5, 1), c5 = iClose(_Symbol, PERIOD_M5, 1);
      double h5 = iHigh(_Symbol, PERIOD_M5, 1), l5 = iLow(_Symbol, PERIOD_M5, 1);
      double tip5 = d > 0 ? l5 : h5, wick = d > 0 ? MathMin(o5, c5) - l5 : h5 - MathMax(o5, c5);
      bool at5 = InZone(s5, d, tip5, range5 * 0.15), at15 = InZone(s15, d, tip5, range5 * 0.15);
      if(!at5 && !at15) { gStatus = "Waiting for price at the M5/M15 external zone"; return; }
      if((c5 - o5) * d <= 0 || wick < (h5 - l5) * 0.25) { gStatus = "At zone: waiting for M5 rejection candle"; return; }
      if(ReadStructure(gTF).trend != d) { gStatus = "M5 confirmed: waiting for M1 shift"; return; }
      if((iClose(_Symbol, gTF, 1) - (d > 0 ? h5 : l5)) * d > range5) { gStatus = "Price already left the zone"; return; }
      zone = at5 ? s5.extTime : s15.extTime;
      far = at5 ? (d > 0 ? s5.extLow : s5.extHigh) : (d > 0 ? s15.extLow : s15.extHigh);
      if(at5 && at15) far = d > 0 ? MathMin(s5.extLow, s15.extLow) : MathMax(s5.extHigh, s15.extHigh);
      if(Opposed(d, SymbolInfoDouble(_Symbol, SYMBOL_BID))) { gStatus = "Inside a higher timeframe opposing zone"; return; }
      why = (at5 && at15 ? "M5+M15" : at5 ? "M5" : "M15") + " external, " + (string)HigherCount(d) + "/3 higher TFs agree";
   }
   for(int i = 1; i <= 6 && zone == 0 && !InpExternalOnly; i++)         // OLHC support / OHLC resistance of recent M5 candles
   {
      if((m[i].close - m[i].open) * d <= 0) continue;
      double edge = m[i].open, end = d > 0 ? m[i].low : m[i].high;
      if((edge - tip) * d >= 0 && (c - end) * d > 0) { zone = m[i].time; far = end; why = "retest of M5 wick"; }
   }
   double protEdge = d > 0 ? s5.zoneHigh : s5.zoneLow, protEnd = d > 0 ? s5.zoneLow : s5.zoneHigh;
   if(!InpExternalOnly && zone == 0 && (protEdge - tip) * d >= 0 && (c - protEnd) * d > 0) { zone = m[1].time; far = protEnd; why = "retest of protected level"; }
   double atr5 = atr * 2.2;
   // Breaker: the broken level retested from the other side
   if(!InpExternalOnly && zone == 0 && MathAbs(tip - s5.breaker) < atr5 * 0.25 && (c - s5.breaker) * d > 0) { zone = m[1].time; far = tip; why = "breaker retest"; }
   // Equal lows (or highs): a level that held twice and is being defended again
   if(!InpExternalOnly && zone == 0)
   {
      double level = d > 0 ? iLow(_Symbol, PERIOD_M5, iLowest(_Symbol, PERIOD_M5, MODE_LOW, 30, 4))
                           : iHigh(_Symbol, PERIOD_M5, iHighest(_Symbol, PERIOD_M5, MODE_HIGH, 30, 4));
      if(MathAbs(tip - level) < atr5 * 0.2 && (c - level) * d > 0) { zone = m[1].time; far = tip; why = "equal level held"; }
   }
   if(!InpExternalOnly && zone == 0 && InpBreakout)
   {
      double edge = d > 0 ? iHigh(_Symbol, gTF, iHighest(_Symbol, gTF, MODE_HIGH, InpSweepBars, 2))
                          : iLow(_Symbol, gTF, iLowest(_Symbol, gTF, MODE_LOW, InpSweepBars, 2));
      if((c - edge) * d > 0 && MathAbs(c - o) > atr * 0.6) { zone = m[1].time; far = tip; why = "breakout"; }
   }
   if(zone == 0) { gStatus = "Aligned: waiting for a zone retest"; return; }
   double average = 0;
   for(int i = 2; i < 22; i++) average += (double)Vol(i) / 20.0;
   double volume = average > 0 ? (double)Vol(1) / average : 1;
   if(!InpExternalOnly && volume < InpZoneVolume) { gStatus = "Zone hit, volume too low"; return; }
   if(zone == usedZone) return;
   if(InpUseSignal && siteAge <= 10 && siteSignal == (d > 0 ? "sell" : "buy")) { gStatus = "Model signal disagrees"; return; }

   double price = SymbolInfoDouble(_Symbol, d > 0 ? SYMBOL_ASK : SYMBOL_BID);
   double risk = MathMax((price - far) * d + range5 * InpStopM5 * 0.5, range5 * InpStopM5);
   if(InpExternalOnly)                 // just beyond the OHLC support / resistance
      risk = (price - far) * d + MathMax(range5 * InpSLBuffer, (SymbolInfoDouble(_Symbol, SYMBOL_ASK) - SymbolInfoDouble(_Symbol, SYMBOL_BID)) * 2);
   double sl = NormalizeDouble(price - d * risk, _Digits);
   double gate = 0;                    // where the clean range starts
   double tp = InpExternalOnly ? CascadeTarget(d, price) : Target(d, price);
   if(InpExternalOnly && tp != 0) gate = price + (tp - price) * 0.7;
   if(tp != 0 && (tp - price) * d < risk * InpMinRR) { gStatus = "Skipped: M15 level too close"; return; }
   if(tp == 0) tp = price + d * risk * 3;
   tp = (InpRunner && !InpExternalOnly) ? 0 : NormalizeDouble(tp, _Digits);
   Setup next;
   MqlDateTime t;
   TimeToStruct(TimeTradeServer(), t);
   double range = iHigh(_Symbol, gTF, 1) - iLow(_Symbol, gTF, 1), slow = 0;
   for(int i = 1; i <= 50; i++) slow += (iHigh(_Symbol, gTF, i) - iLow(_Symbol, gTF, i)) / 50.0;
   next.f[0] = risk / atr;                                             // stop size
   next.f[1] = volume;                                                 // volume
   next.f[2] = range > 0 ? (MathMin(o, c) - iLow(_Symbol, gTF, 1) - (iHigh(_Symbol, gTF, 1) - MathMax(o, c))) * d / range : 0;
   next.f[3] = slow > 0 ? atr / slow : 1;                              // volatility
   next.f[4] = HigherCount(d) / 3.0;                                   // higher timeframes agreeing
   next.f[5] = (price - (d > 0 ? s5.zoneHigh : s5.zoneLow)) * d / atr; // distance from protected level
   if(InpUseModel && !ModelAllows(next.f)) { gStatus = "Setup model: low score, skipped"; usedZone = zone; return; }
   double usual = AccountInfoDouble(ACCOUNT_EQUITY) >= InpBigEquity ? InpRiskBig : InpRiskSmall;
   double lots = Lots(d, price, sl, InpExternalOnly ? InpOhlcRisk / usual : 1.0);
   if(lots <= 0) { gStatus = "Account too small for this stop"; return; }
   if(!(d > 0 ? trade.Buy(lots, _Symbol, 0, sl, tp, "OHLC") : trade.Sell(lots, _Symbol, 0, sl, tp, "OHLC")))
   { Print("Order failed: ", trade.ResultRetcodeDescription()); return; }
   usedZone = zone; dayEntries++;
   GlobalVariableSet(GV("g" + (string)trade.ResultOrder()), gate);
   double loss = 0;
   if(OrderCalcProfit(d > 0 ? ORDER_TYPE_BUY : ORDER_TYPE_SELL, _Symbol, lots, price, sl, loss))
   {
      int size = ArraySize(setups);
      next.ticket = trade.ResultOrder(); next.when = TimeTradeServer(); next.riskMoney = MathAbs(loss);
      ArrayResize(setups, size + 1);
      setups[size] = next;
   }
   GlobalVariableSet(GV("r" + (string)trade.ResultOrder()), risk);
   entryReason = "OHLC: M5 and M15 aligned, " + why;
   Notify(StringFormat("%s %s %.2f lots, stop %s, target %s. %s", _Symbol, d > 0 ? "BUY" : "SELL", lots,
          DoubleToString(sl, _Digits), DoubleToString(tp, _Digits), entryReason));
}

// Let winners run: breakeven at 1R, trail M5 lows/highs from 2R, leave if M5 structure flips
void OhlcManage()
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      if(!Mine(i)) continue;
      ulong ticket = PositionGetInteger(POSITION_TICKET);
      int d = PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY ? 1 : -1;
      if(s5.trend == -d) { exitReason = "M5 structure flipped"; trade.PositionClose(ticket); continue; }
      double open = PositionGetDouble(POSITION_PRICE_OPEN), sl = PositionGetDouble(POSITION_SL);
      double price = SymbolInfoDouble(_Symbol, d > 0 ? SYMBOL_BID : SYMBOL_ASK);
      double risk = GlobalVariableGet(GV("r" + (string)ticket));
      if(risk <= 0) continue;
      double gain = (price - open) * d, lock = -1;
      if(InpExternalOnly && gain >= risk * InpSafeAt) lock = SymbolInfoDouble(_Symbol, SYMBOL_ASK) - SymbolInfoDouble(_Symbol, SYMBOL_BID);
      if(InpExternalOnly && gain >= risk * InpSafeAt && M5Reversal(d) && ReadStructure(gTF).trend == -d) lock = gain * InpRevLock;
      if(lock > 0 && gain > lock)
      {
         double protect = NormalizeDouble(open + d * lock, _Digits);
         if((protect - sl) * d > _Point && (price - protect) * d > SymbolInfoInteger(_Symbol, SYMBOL_TRADE_STOPS_LEVEL) * _Point)
            { trade.PositionModify(ticket, protect, PositionGetDouble(POSITION_TP)); sl = protect; }
      }
      if(gain < risk) continue;
      double gate = GlobalVariableGet(GV("g" + (string)ticket));
      if(InpExternalOnly && gate > 0 && (price - gate) * d >= 0)
      {
         double half = NormalizeDouble(open + d * (price - open) * d * 0.5, _Digits);
         if((half - sl) * d > _Point && (price - half) * d > SymbolInfoInteger(_Symbol, SYMBOL_TRADE_STOPS_LEVEL) * _Point)
            { trade.PositionModify(ticket, half, PositionGetDouble(POSITION_TP)); sl = half; }
      }
      // M1 reversal: once 1R ahead, a close through the last five candles banks the trade
      double back = d > 0 ? iLow(_Symbol, gTF, iLowest(_Symbol, gTF, MODE_LOW, 5, 2))
                          : iHigh(_Symbol, gTF, iHighest(_Symbol, gTF, MODE_HIGH, 5, 2));
      if(!InpExternalOnly && (iClose(_Symbol, gTF, 1) - back) * d < 0) { exitReason = "M1 reversal, profit banked"; trade.PositionClose(ticket); continue; }
      // Ladder: breakeven at 1R, then lock 1R at 2R, 2R at 3R and so on
      int steps = (int)MathFloor((price - open) * d / risk);
      double spread = SymbolInfoDouble(_Symbol, SYMBOL_ASK) - SymbolInfoDouble(_Symbol, SYMBOL_BID);
      double target = open + d * (steps >= 2 ? (steps - 1) * risk : spread);
      if(steps >= 2)
      {
         double swing = d > 0 ? iLow(_Symbol, PERIOD_M5, iLowest(_Symbol, PERIOD_M5, MODE_LOW, 3, 1))
                              : iHigh(_Symbol, PERIOD_M5, iHighest(_Symbol, PERIOD_M5, MODE_HIGH, 3, 1));
         if(!InpExternalOnly && (swing - target) * d > 0) target = swing;
      }
      target = NormalizeDouble(target, _Digits);
      if((target - sl) * d > _Point && (price - target) * d > SymbolInfoInteger(_Symbol, SYMBOL_TRADE_STOPS_LEVEL) * _Point)
         trade.PositionModify(ticket, target, PositionGetDouble(POSITION_TP));
   }
}

// Account ladder: at +5%, +10%, +15% ... the floor moves up, half a step behind
void EquityLadder()
{
   if(InpLadderPct <= 0) return;
   double eq = AccountInfoDouble(ACCOUNT_EQUITY), base = GlobalVariableGet(GV("ladder"));
   if(base <= 0) { GlobalVariableSet(GV("ladder"), eq); GlobalVariableSet(GV("rung"), 0); return; }
   double rung = GlobalVariableGet(GV("rung")), step = InpLadderPct / 100.0;
   double reached = MathFloor((eq / base - 1) / step);
   if(reached > rung) { GlobalVariableSet(GV("rung"), reached); rung = reached; }
   if(rung >= 1 && eq <= base * (1 + (rung - 0.5) * step))
   {
      exitReason = "Account profit floor";
      CloseAll();
      GlobalVariableSet(GV("ladder"), AccountInfoDouble(ACCOUNT_EQUITY));
      GlobalVariableSet(GV("rung"), 0);
   }
}

// Weights written by mt5/train_setups.py: threshold, bias, then one weight per feature
bool ModelAllows(const double &f[])
{
   int h = FileOpen("bsb_model_" + _Symbol + ".txt", FILE_READ | FILE_TXT | FILE_ANSI | FILE_COMMON);
   if(h == INVALID_HANDLE) return true;
   string part[];
   int n = StringSplit(FileReadString(h), ',', part);
   FileClose(h);
   if(n != 8) return true;
   double z = StringToDouble(part[1]);
   for(int i = 0; i < 6; i++) z += StringToDouble(part[i + 2]) * f[i];
   return 1.0 / (1.0 + MathExp(-z)) >= StringToDouble(part[0]);
}

// What each setup looked like and what it earned after costs, in units of the money risked
void WriteSetups()
{
   if(ArraySize(setups) == 0) return;
   int h = FileOpen("bsb_setups_" + _Symbol + ".csv", FILE_READ | FILE_WRITE | FILE_TXT | FILE_ANSI | FILE_COMMON);
   if(h == INVALID_HANDLE) return;
   if(MQLInfoInteger(MQL_TESTER)) { FileClose(h); h = FileOpen("bsb_setups_" + _Symbol + ".csv", FILE_WRITE | FILE_TXT | FILE_ANSI | FILE_COMMON); }
   else FileSeek(h, 0, SEEK_END);
   for(int i = 0; i < ArraySize(setups); i++)
   {
      if(PositionSelectByTicket(setups[i].ticket) || !HistorySelectByPosition(setups[i].ticket)) continue;
      double net = 0;
      for(int k = HistoryDealsTotal() - 1; k >= 0; k--)
      {
         ulong deal = HistoryDealGetTicket(k);
         net += HistoryDealGetDouble(deal, DEAL_PROFIT) + HistoryDealGetDouble(deal, DEAL_SWAP) + HistoryDealGetDouble(deal, DEAL_COMMISSION);
      }
      string line = (string)(long)setups[i].when;
      for(int j = 0; j < 6; j++) line += "," + DoubleToString(setups[i].f[j], 5);
      FileWriteString(h, line + "," + DoubleToString(net / setups[i].riskMoney, 4) + "\r\n");
   }
   FileClose(h);
}

// The swing price is heading for on one timeframe: the extreme since its external candle
double Swing(const Structure &st, ENUM_TIMEFRAMES tf, int d)
{
   int bars = MathMax(iBarShift(_Symbol, tf, st.extTime), 1) + 1;
   return d > 0 ? iHigh(_Symbol, tf, iHighest(_Symbol, tf, MODE_HIGH, bars, 0))
                : iLow(_Symbol, tf, iLowest(_Symbol, tf, MODE_LOW, bars, 0));
}

string TGV(string k) { return GV(k + "_" + _Symbol + "_" + (string)gMagic); }

// Zone timeframes from the strongest setup down. Every timeframe below the zone must agree with H4,
// and the stop sits beyond that zone's own OHLC support / resistance.
void TopDownEntry()
{
   for(int i = PositionsTotal() - 1; i >= 0; i--) if(Mine(i)) { gStatus = "Managing targets"; return; }
   int d = s240.trend;
   if(d == 0) { gStatus = "H4: no structure yet"; return; }
   Structure z[4], below[5];
   z[0] = s240; z[1] = s60; z[2] = s30; z[3] = s15;
   below[0] = s240; below[1] = s60; below[2] = s30; below[3] = s15; below[4] = s5;
   string names[4] = {"H4", "H1", "M30", "M15"};
   int window[4] = {0, 48, 24, 12};            // M5 candles since the touch (H4 uses H1 candles)
   double o = iOpen(_Symbol, gTF, 1), c = iClose(_Symbol, gTF, 1), average = 0;
   for(int i = 2; i < 22; i++) average += (double)Vol(i) / 20.0;
   double volume = average > 0 ? (double)Vol(1) / average : 1;
   string pattern = Pattern(d);
   bool breaks = (c - (d > 0 ? iHigh(_Symbol, gTF, 2) : iLow(_Symbol, gTF, 2))) * d > 0;
   double range5 = 0;
   for(int i = 1; i <= 14; i++) range5 += (iHigh(_Symbol, PERIOD_M5, i) - iLow(_Symbol, PERIOD_M5, i)) / 14.0;

   int pick = -1; double touch = 0;
   gStatus = "Waiting for price at an external zone";
   for(int k = 0; k < 4 && pick < 0; k++)
   {
      if(z[k].trend != d || z[k].extTime == 0 || z[k].extTime == usedZone) continue;
      ENUM_TIMEFRAMES tf = k == 0 ? PERIOD_H1 : PERIOD_M5;
      int bars = k == 0 ? InpTouchBars : window[k];
      double reach = d > 0 ? iLow(_Symbol, tf, iLowest(_Symbol, tf, MODE_LOW, bars, 0))
                           : iHigh(_Symbol, tf, iHighest(_Symbol, tf, MODE_HIGH, bars, 0));
      double near = d > 0 ? z[k].zoneHigh : z[k].zoneLow, end = d > 0 ? z[k].zoneLow : z[k].zoneHigh;
      if((near + d * range5 * 0.25 - reach) * d < 0) continue;          // not touched
      if((iClose(_Symbol, PERIOD_M5, 1) - end) * d <= 0) continue;      // closed through: zone failed
      bool aligned = true;
      for(int j = k + 1; j < 5; j++) if(below[j].trend != d) aligned = false;
      if(!aligned) { gStatus = "At " + names[k] + " zone: waiting for lower timeframes to align"; continue; }
      pick = k; touch = reach;
   }
   if(pick < 0) return;
   if((c - o) * d <= 0 || (pattern == "" && !breaks)) { gStatus = names[pick] + " zone ready: waiting for M1 reaction"; return; }
   if(volume < InpReactVol) { gStatus = "Reaction has too little volume"; return; }
   if(InpUseSignal && siteAge <= 10 && siteSignal == (d > 0 ? "sell" : "buy")) { gStatus = "Model signal disagrees"; return; }

   double price = SymbolInfoDouble(_Symbol, d > 0 ? SYMBOL_ASK : SYMBOL_BID);
   double spread = SymbolInfoDouble(_Symbol, SYMBOL_ASK) - SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double end = d > 0 ? z[pick].zoneLow : z[pick].zoneHigh;
   double extreme = d > 0 ? MathMin(end, touch) : MathMax(end, touch);
   double sl = NormalizeDouble(extreme - d * spread * 3, _Digits);
   double risk = (price - sl) * d;
   if(risk <= 0) return;

   double raw[6];
   Structure s1 = ReadStructure(PERIOD_M1);
   raw[0] = Swing(s1, PERIOD_M1, d);
   raw[1] = Swing(s5, PERIOD_M5, d);   raw[2] = Swing(s15, PERIOD_M15, d); raw[3] = Swing(s30, PERIOD_M30, d);
   raw[4] = Swing(s60, PERIOD_H1, d);  raw[5] = Swing(s240, PERIOD_H4, d);
   double targets[6], last = price;
   int n = 0;
   for(int i = 0; i < 6; i++) if((raw[i] - last) * d > spread * 3) { targets[n++] = raw[i]; last = raw[i]; }
   if(n == 0 || (targets[n - 1] - price) * d < risk * InpMinRR) { gStatus = "Skipped: targets too close for the " + names[pick] + " stop"; return; }

   Setup next;
   double range = iHigh(_Symbol, gTF, 1) - iLow(_Symbol, gTF, 1), atr = Val(hAtr, 1);
   next.f[0] = atr > 0 ? risk / atr : 0;
   next.f[1] = volume;
   next.f[2] = range > 0 ? (MathMin(o, c) - iLow(_Symbol, gTF, 1) - (iHigh(_Symbol, gTF, 1) - MathMax(o, c))) * d / range : 0;
   next.f[3] = range5 > 0 ? atr / range5 : 0;
   next.f[4] = pick / 3.0;                                   // which zone: H4 ... M15
   next.f[5] = (targets[n - 1] - price) * d / risk;          // reward to risk
   if(InpUseModel && !ModelAllows(next.f)) { gStatus = "Setup model: low score, skipped"; usedZone = z[pick].extTime; return; }

   // Size for the nearest target far enough to be worth it, then apply the risk cap
   double aim = targets[n - 1];
   for(int i = n - 1; i >= 0; i--) if((targets[i] - price) * d >= risk * InpMinRR) aim = targets[i];
   ENUM_ORDER_TYPE type = d > 0 ? ORDER_TYPE_BUY : ORDER_TYPE_SELL;
   double lose = 0, win = 0, equity = AccountInfoDouble(ACCOUNT_EQUITY);
   if(!OrderCalcProfit(type, _Symbol, 1.0, price, sl, lose) || !OrderCalcProfit(type, _Symbol, 1.0, price, aim, win) || lose == 0 || win <= 0) return;
   double step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP), least = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double wanted = MathMin(equity * InpGoalPct / 100.0 / win, equity * InpMaxRiskPct / 100.0 / MathAbs(lose));
   wanted = MathMin(wanted, MathMin(InpMaxLot, SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX)));
   double each = NormalizeDouble(MathFloor(wanted / step + 0.000001) * step, 8);
   if(each < least) { gStatus = "Account too small for this stop"; return; }
   double tp = NormalizeDouble(targets[n - 1], _Digits);
   if(!(d > 0 ? trade.Buy(each, _Symbol, 0, sl, tp, names[pick]) : trade.Sell(each, _Symbol, 0, sl, tp, names[pick])))
   { Print("Order failed: ", trade.ResultRetcodeDescription()); return; }
   int opened = 1; ulong runner = trade.ResultOrder();
   GlobalVariableSet(TGV("goal"), equity * InpGoalPct / 100.0);
   GlobalVariableSet(TGV("aim"), aim);
   GlobalVariableSet(TGV("banked"), 0);
   GlobalVariableDel(TGV("passed"));
   usedZone = z[pick].extTime; dayEntries += opened;
   double loss = 0;
   if(OrderCalcProfit(d > 0 ? ORDER_TYPE_BUY : ORDER_TYPE_SELL, _Symbol, each, price, sl, loss))
   {
      int size = ArraySize(setups);
      next.ticket = runner; next.when = TimeTradeServer(); next.riskMoney = MathAbs(loss);
      ArrayResize(setups, size + 1);
      setups[size] = next;
   }
   entryReason = names[pick] + " external zone, lower timeframes aligned, " + (pattern == "" ? "momentum break" : pattern);
   GlobalVariableSet(TGV("n"), n);
   GlobalVariableSet(TGV("dir"), d);
   for(int i = 0; i < n; i++) GlobalVariableSet(TGV("t" + (string)i), targets[i]);
   Notify(StringFormat("%s %s %d order(s), %.2f lots, stop %s, first target %s, final %s. %s", _Symbol, d > 0 ? "BUY" : "SELL",
          opened, each * opened, DoubleToString(sl, _Digits), DoubleToString(targets[0], _Digits),
          DoubleToString(targets[n - 1], _Digits), entryReason));
}

// Name of the reversal pattern pointing in direction r on the last closed candles, or ""
string Reversal(ENUM_TIMEFRAMES tf, int r)
{
   MqlRates c[];
   ArraySetAsSeries(c, true);
   if(CopyRates(_Symbol, tf, 0, 8, c) < 8) return "";
   double body1 = MathAbs(c[1].close - c[1].open), body2 = MathAbs(c[2].close - c[2].open);
   double range1 = c[1].high - c[1].low, range2 = c[2].high - c[2].low;
   bool with1 = (c[1].close - c[1].open) * r > 0, with2 = (c[2].close - c[2].open) * r > 0;
   if(range1 <= 0 || range2 <= 0) return "";
   double wick = r > 0 ? MathMin(c[1].open, c[1].close) - c[1].low : c[1].high - MathMax(c[1].open, c[1].close);
   if(wick >= body1 * 2 && wick >= range1 * 0.55) return "pin bar";
   if(with1 && !with2 && (c[1].close - c[2].open) * r >= 0 && body1 > body2) return "engulfing";
   if(with1 && body2 <= range2 * 0.3 && (c[1].close - (r > 0 ? c[2].high : c[2].low)) * r > 0) return "indecision break";
   // Harami: a small candle inside a large one against r, then a close that confirms it
   double body3 = MathAbs(c[3].close - c[3].open);
   if(with1 && (c[3].close - c[3].open) * r < 0 && body2 < body3 * 0.6 &&
      MathMax(c[2].open, c[2].close) <= MathMax(c[3].open, c[3].close) &&
      MathMin(c[2].open, c[2].close) >= MathMin(c[3].open, c[3].close) &&
      (c[1].close - (c[2].open + c[2].close) / 2) * r > 0) return "harami";
   bool three = true;                  // three white soldiers / black crows
   for(int i = 1; i <= 3; i++)
      if((c[i].close - c[i].open) * r <= 0 || MathAbs(c[i].close - c[i].open) < (c[i].high - c[i].low) * 0.5 ||
         (c[i].close - c[i + 1].close) * r <= 0) three = false;
   if(three) return r > 0 ? "three white soldiers" : "three black crows";
   double edge = r > 0 ? c[2].high : c[2].low;
   for(int i = 3; i < 7; i++) edge = r > 0 ? MathMax(edge, c[i].high) : MathMin(edge, c[i].low);
   if((c[1].close - edge) * r > 0) return "structure break";
   return "";
}

// Breakeven once armed, then keep a bigger share of the gain the stronger the reversal signal
void ProtectProfits()
{
   if(!InpSmartLock) return;
   double range5 = 0;
   for(int i = 1; i <= 14; i++) range5 += (iHigh(_Symbol, PERIOD_M5, i) - iLow(_Symbol, PERIOD_M5, i)) / 14.0;
   double spread = SymbolInfoDouble(_Symbol, SYMBOL_ASK) - SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double minGap = SymbolInfoInteger(_Symbol, SYMBOL_TRADE_STOPS_LEVEL) * _Point + spread;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      if(!Mine(i)) continue;
      int d = PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY ? 1 : -1;
      double open = PositionGetDouble(POSITION_PRICE_OPEN), sl = PositionGetDouble(POSITION_SL);
      double price = SymbolInfoDouble(_Symbol, d > 0 ? SYMBOL_BID : SYMBOL_ASK), gain = (price - open) * d;
      if(range5 <= 0 || gain < range5 * InpArmRange) continue;
      datetime opened = (datetime)PositionGetInteger(POSITION_TIME);
      double lock = spread * 2;                          // breakeven plus costs
      string why = "";
      string big = iTime(_Symbol, PERIOD_M5, 1) >= opened ? Reversal(PERIOD_M5, -d) : "";
      if(big != "") { lock = MathMax(lock, gain * InpLockM5); why = "M5 " + big; }
      if(gain - lock <= minGap) continue;
      double stop = NormalizeDouble(open + d * lock, _Digits);
      if(sl == 0 || (stop - sl) * d > _Point)
         if(trade.PositionModify(PositionGetInteger(POSITION_TICKET), stop, PositionGetDouble(POSITION_TP)))
            gStatus = "Profit locked" + (why == "" ? "" : ": " + why);
   }
}

// Goal money or sizing target reached: bank most of the position at once, protect the rest
void BankGoal()
{
   if(GlobalVariableGet(TGV("banked")) > 0) return;
   double goal = GlobalVariableGet(TGV("goal")), aim = GlobalVariableGet(TGV("aim"));
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      if(!Mine(i) || goal <= 0) continue;
      ulong ticket = PositionGetInteger(POSITION_TICKET);
      int d = PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY ? 1 : -1;
      double open = PositionGetDouble(POSITION_PRICE_OPEN), volume = PositionGetDouble(POSITION_VOLUME);
      double price = SymbolInfoDouble(_Symbol, d > 0 ? SYMBOL_BID : SYMBOL_ASK);
      double money = PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP);
      if(money < goal && (price - aim) * d < 0) continue;
      double step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP), least = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
      double part = NormalizeDouble(MathFloor(volume * InpBankPct / 100.0 / step + 0.000001) * step, 8);
      exitReason = "Goal reached, profit banked";
      bool hedging = AccountInfoInteger(ACCOUNT_MARGIN_MODE) == ACCOUNT_MARGIN_MODE_RETAIL_HEDGING;
      if(InpBankPct >= 100 || !hedging || part < least || volume - part < least)
      { if(trade.PositionClose(ticket)) GlobalVariableSet(TGV("banked"), 1); continue; }
      if(!trade.PositionClosePartial(ticket, part)) continue;
      GlobalVariableSet(TGV("banked"), 1);
      double stop = NormalizeDouble(open + d * (price - open) * d * 0.6, _Digits);
      if((price - stop) * d > SymbolInfoInteger(_Symbol, SYMBOL_TRADE_STOPS_LEVEL) * _Point)
         trade.PositionModify(ticket, stop, PositionGetDouble(POSITION_TP));
   }
}

// Market structure shift: the last close is the first to break the most recent minor swing
bool Shift(ENUM_TIMEFRAMES tf, int d)
{
   MqlRates r[];
   ArraySetAsSeries(r, true);
   if(CopyRates(_Symbol, tf, 0, 60, r) < 60) return false;
   for(int i = 4; i < 57; i++)
   {
      bool swing = true;
      for(int k = 1; k <= 2; k++)
         if(d > 0 ? (r[i].high <= r[i - k].high || r[i].high < r[i + k].high)
                  : (r[i].low >= r[i - k].low || r[i].low > r[i + k].low)) swing = false;
      if(!swing) continue;
      double level = d > 0 ? r[i].high : r[i].low;
      return (r[1].close - level) * d > 0 && (r[2].close - level) * d <= 0;
   }
   return false;
}

// Wick of the latest swing candle: OLHC support below price (d > 0) or OHLC resistance above it
bool SwingWick(ENUM_TIMEFRAMES tf, int d, double &inner, double &outer, datetime &when)
{
   MqlRates r[];
   ArraySetAsSeries(r, true);
   if(CopyRates(_Symbol, tf, 0, 80, r) < 80) return false;
   for(int i = 3; i < 77; i++)
   {
      bool swing = true;
      for(int k = 1; k <= 2; k++)
         if(d > 0 ? (r[i].low >= r[i - k].low || r[i].low > r[i + k].low)
                  : (r[i].high <= r[i - k].high || r[i].high < r[i + k].high)) swing = false;
      if(!swing) continue;
      inner = d > 0 ? MathMin(r[i].open, r[i].close) : MathMax(r[i].open, r[i].close);
      outer = d > 0 ? r[i].low : r[i].high;
      when = r[i].time;
      return true;
   }
   return false;
}

// One level on one timeframe: touched, closed back out, not yet traded, then a structure shift
bool Ready(int d, double inner, double outer, datetime id, int zoneMinutes, double &stopAt, string &waiting)
{
   if(id == 0 || GlobalVariableCheck(TGV("u" + (string)(long)id + (d > 0 ? "B" : "S")))) return false;
   ENUM_TIMEFRAMES look = PERIOD_M5, mss = InpMssTF == PERIOD_M1 ? PERIOD_M5 : InpMssTF;
   int bars = (int)MathMax(12, zoneMinutes * 4 / 5);
   double reach = d > 0 ? iLow(_Symbol, look, iLowest(_Symbol, look, MODE_LOW, bars, 0))
                        : iHigh(_Symbol, look, iHighest(_Symbol, look, MODE_HIGH, bars, 0));
   if((inner - reach) * d < 0) return false;                            // not touched
   if((iClose(_Symbol, look, 1) - inner) * d <= 0) return false;        // not rejected yet
   if(!Shift(mss, d)) { waiting = "waiting for the structure shift"; return false; }
   stopAt = d > 0 ? MathMin(outer, reach) : MathMax(outer, reach);
   return true;
}

// Ask mt5/voter.py on this PC. No answer within 6 seconds: the chart rules decide alone.
bool Vote(const double &f[], string &summary, double &chance)
{
   summary = "no model vote";
   chance = 0.5;
   if(!InpUseVote || MQLInfoInteger(MQL_TESTER)) return true;
   string key = (string)(long)TimeTradeServer(), line = key;
   for(int i = 0; i < 6; i++) line += "," + DoubleToString(f[i], 5);
   int h = FileOpen("bsb_ask_" + _Symbol + ".csv", FILE_WRITE | FILE_TXT | FILE_ANSI | FILE_COMMON);
   if(h == INVALID_HANDLE) return true;
   FileWriteString(h, line);
   FileClose(h);
   for(int tries = 0; tries < 30; tries++)
   {
      Sleep(200);
      h = FileOpen("bsb_vote_" + _Symbol + ".txt", FILE_READ | FILE_TXT | FILE_ANSI | FILE_COMMON);
      if(h == INVALID_HANDLE) continue;
      string part[];
      int n = StringSplit(FileReadString(h), ',', part);
      FileClose(h);
      if(n != 5 || part[0] != key) continue;
      summary = "models " + part[2] + "/" + part[3] + " yes";
      chance = StringToDouble(part[4]);
      return part[1] == "1";
   }
   FileDelete("bsb_ask_" + _Symbol + ".csv", FILE_COMMON);
   return true;
}

// Publish the setup: the website stores it and alerts linked Telegram members
void PublishSignal(int d, string why, double price, double sl, double tp, string votes, double chance)
{
   if(MQLInfoInteger(MQL_TESTER) || InpToken == "") return;
   string frame = StringFind(why, "H4") == 0 ? "H4" : StringFind(why, "H1") == 0 ? "H1" :
                  StringFind(why, "M30") == 0 ? "M30" : StringFind(why, "M15") == 0 ? "M15" : "M5";
   string reason = why + ". Entry " + DoubleToString(price, _Digits) + ", stop " + DoubleToString(sl, _Digits) +
                   ", target " + DoubleToString(tp, _Digits) + ". " + votes;
   string reply;
   int code = Http("POST", "signals", StringFormat("{\"symbol\":\"%s\",\"timeframe\":\"%s\",\"direction\":\"%s\",\"probability_up\":%.3f,\"price\":%f,\"model\":\"EA setup vote\",\"reason\":\"%s\"}",
                   _Symbol, frame, d > 0 ? "buy" : "sell", d > 0 ? chance : 1 - chance, price, reason), reply);
   if(code != 201) Print("Signal not published: ", code, " ", reply);
}

// The same chart model on H4, H1, M30, M15 and M5 (highest first)
void ModelEntry()
{
   for(int i = PositionsTotal() - 1; i >= 0; i--) if(Mine(i)) { gStatus = "Managing trade"; return; }
   ENUM_TIMEFRAMES tfs[6] = {PERIOD_H4, PERIOD_H1, PERIOD_M30, PERIOD_M15, PERIOD_M5, PERIOD_M1};
   string names[6] = {"H4", "H1", "M30", "M15", "M5", "M1"};
   Structure st[6];
   st[0] = s240; st[1] = s60; st[2] = s30; st[3] = s15; st[4] = s5; st[5] = s5;

   int d = 0; datetime id = 0; string why = "", waiting = "waiting for a rejection at a level";
   double stopAt = 0, target = 0; bool withTrend = false;
   // First choice: M5 and M15 trend the same way and their external zones overlap
   if(InpAlignSetup && s5.trend != 0 && s5.trend == s15.trend && s5.extTime != 0 && s15.extTime != 0)
   {
      int a = s5.trend;
      double low = MathMax(s5.extLow, s15.extLow), high = MathMin(s5.extHigh, s15.extHigh);
      if(low <= high && !GlobalVariableCheck(TGV("u" + (string)(long)s5.extTime + (a > 0 ? "B" : "S"))))
      {
         double reach = a > 0 ? iLow(_Symbol, PERIOD_M5, iLowest(_Symbol, PERIOD_M5, MODE_LOW, 4, 1))
                              : iHigh(_Symbol, PERIOD_M5, iHighest(_Symbol, PERIOD_M5, MODE_HIGH, 4, 1));
         double inner = a > 0 ? high : low, outer = a > 0 ? MathMin(s5.extLow, s15.extLow) : MathMax(s5.extHigh, s15.extHigh);
         double last = iClose(_Symbol, PERIOD_M5, 1);
         if((inner - reach) * a >= 0 && (last - outer) * a > 0)        // touched, and not closed through
         {
            string pattern = Reversal(PERIOD_M5, a);
            if(pattern == "") waiting = "M5+M15 zone reached: waiting for a reversal candle";
            else
            {
               d = a; id = s5.extTime; withTrend = true; why = "M5+M15 " + pattern;
               stopAt = a > 0 ? MathMin(outer, reach) : MathMax(outer, reach);
               target = Swing(s15, PERIOD_M15, a);
            }
         }
      }
   }
   // Price reached a higher timeframe external level, the timeframe below shifted structure from it,
   // and now retests that move: golden zone, breaker block, or the external candle that caused the break
   double range5 = 0;
   for(int i = 1; i <= 14; i++) range5 += (iHigh(_Symbol, PERIOD_M5, i) - iLow(_Symbol, PERIOD_M5, i)) / 14.0;
   for(int k = 0; k < 4 && d == 0 && InpRetest && !InpAlignOnly; k++)
   {
      Structure leg = st[k + 1];
      int a = leg.trend;
      if(a == 0 || leg.extTime == 0) continue;
      double inner = 0, outer = 0; datetime when = 0;
      if(st[k].trend == a) inner = a > 0 ? st[k].zoneHigh : st[k].zoneLow;
      else if(!SwingWick(tfs[k], a, inner, outer, when)) continue;
      double origin = a > 0 ? leg.extLow : leg.extHigh;
      if((inner - origin) * a < 0) continue;                           // the move did not start at that level
      if(GlobalVariableCheck(TGV("u" + (string)(long)leg.extTime + (a > 0 ? "B" : "S")))) continue;
      double swing = Swing(leg, tfs[k + 1], a), gold = swing + (origin - swing) * InpGoldFrom;
      double reach = a > 0 ? iLow(_Symbol, PERIOD_M5, iLowest(_Symbol, PERIOD_M5, MODE_LOW, 3, 1))
                           : iHigh(_Symbol, PERIOD_M5, iHighest(_Symbol, PERIOD_M5, MODE_HIGH, 3, 1));
      if((iClose(_Symbol, PERIOD_M5, 1) - origin) * a <= 0) continue;  // level failed
      string level = "";
      if((gold - reach) * a >= 0) level = "golden zone";
      else if(MathAbs(reach - leg.breaker) <= range5 * 0.25) level = "breaker block";
      else if(((a > 0 ? leg.extHigh : leg.extLow) - reach) * a >= 0) level = "external candle";
      if(level == "") { waiting = names[k + 1] + " shifted: waiting for the retest"; continue; }
      string pattern = Reversal(PERIOD_M5, a);
      if(pattern == "") { waiting = names[k + 1] + " " + level + ": waiting for a reversal candle"; continue; }
      d = a; id = leg.extTime; withTrend = true; stopAt = origin; target = swing;
      why = names[k + 1] + " retest of " + level + " from " + names[k] + " external, " + pattern;
   }
   for(int k = 0; k < 5 && d == 0 && !InpAlignOnly; k++)
   {
      int trend = st[k].trend, minutes = PeriodSeconds(tfs[k]) / 60;
      if(trend == 0 || st[k].extTime == 0) continue;
      double origin = trend < 0 ? st[k].extHigh : st[k].extLow;
      double swing = Swing(st[k], tfs[k], trend);
      double gold = swing + (origin - swing) * InpGoldFrom;
      DrawLevel("g" + names[k], st[k].extTime, gold, origin, trend > 0 ? C'184,134,11' : C'218,165,32', names[k] + " golden zone");

      // A) with this timeframe's trend, from its premium / discount zone
      if(Ready(trend, gold, origin, st[k].extTime, minutes, stopAt, waiting))
      { d = trend; id = st[k].extTime; target = swing; withTrend = true; why = names[k] + " premium/discount"; break; }

      // Hidden demand / supply: the external candle of the timeframe below, inside this leg
      Structure low = st[k + 1];
      if(k < 4 && low.trend == trend && low.extTime > st[k].extTime)
      {
         double inner = trend > 0 ? low.extHigh : low.extLow, outer = trend > 0 ? low.extLow : low.extHigh;
         if(Ready(trend, inner, outer, low.extTime, PeriodSeconds(tfs[k + 1]) / 60, stopAt, waiting))
         { d = trend; id = low.extTime; target = swing; withTrend = true; why = names[k] + " hidden zone (" + names[k + 1] + " external)"; break; }
      }

      // B) back toward this zone, from a swing wick on one of the two timeframes below
      for(int j = k + 1; j <= k + 2 && j < 5 && d == 0; j++)
      {
         double inner = 0, outer = 0; datetime when = 0;
         if(!SwingWick(tfs[j], -trend, inner, outer, when)) continue;
         if((gold - inner) * trend <= 0) continue;                      // already at the higher zone
         if(Ready(-trend, inner, outer, when, PeriodSeconds(tfs[j]) / 60, stopAt, waiting))
         { d = -trend; id = when; target = gold; why = names[j] + " wick toward the " + names[k] + " zone"; }
      }
   }
   if(d == 0) { gStatus = "Chart model: " + waiting; return; }
   if(InpM5Confirm && s5.trend != d)
      { gStatus = d > 0 ? "Waiting for M5 to break its external high" : "Waiting for M5 to break its external low"; return; }
   if(InpUseSignal && siteAge <= 10 && siteSignal == (d > 0 ? "sell" : "buy")) { gStatus = "Model signal disagrees"; return; }
   string used = TGV("u" + (string)(long)id + (d > 0 ? "B" : "S"));

   double price = SymbolInfoDouble(_Symbol, d > 0 ? SYMBOL_ASK : SYMBOL_BID);
   double spread = SymbolInfoDouble(_Symbol, SYMBOL_ASK) - SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double sl = NormalizeDouble(stopAt - d * spread * 3, _Digits), tp = NormalizeDouble(target, _Digits);
   double risk = (price - sl) * d;
   if(risk <= 0 || (tp - price) * d < risk * InpModelRR) { gStatus = "Skipped " + why + ": reward too small"; return; }

   double atr = Val(hAtr, 1), o = iOpen(_Symbol, gTF, 1), c = iClose(_Symbol, gTF, 1), average = 0;
   for(int i = 2; i < 22; i++) average += (double)Vol(i) / 20.0;
   double range = iHigh(_Symbol, gTF, 1) - iLow(_Symbol, gTF, 1);
   Setup next;
   next.f[0] = atr > 0 ? risk / atr : 0;
   next.f[1] = average > 0 ? (double)Vol(1) / average : 1;
   next.f[2] = range > 0 ? (c - o) * d / range : 0;
   next.f[3] = risk / price * 100;
   next.f[4] = withTrend ? 1 : 0;
   next.f[5] = (tp - price) * d / risk;
   if(InpUseModel && !ModelAllows(next.f)) { gStatus = "Setup model: low score, skipped"; GlobalVariableSet(used, 1); return; }
   string votes; double chance;
   if(!Vote(next.f, votes, chance)) { gStatus = "Model vote says no: " + votes; GlobalVariableSet(used, 1); return; }
   GlobalVariableSet(used, 1);
   PublishSignal(d, why, price, sl, tp, votes, chance);

   ENUM_ORDER_TYPE type = d > 0 ? ORDER_TYPE_BUY : ORDER_TYPE_SELL;
   double lose = 0, win = 0, equity = AccountInfoDouble(ACCOUNT_EQUITY);
   if(!OrderCalcProfit(type, _Symbol, 1.0, price, sl, lose) || !OrderCalcProfit(type, _Symbol, 1.0, price, tp, win) || lose == 0 || win <= 0) return;
   double step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP), least = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double wanted = MathMin(equity * InpGoalPct / 100.0 / win, equity * InpMaxRiskPct / 100.0 / MathAbs(lose));
   wanted = MathMin(wanted, MathMin(InpMaxLot, SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX)));
   double lots = NormalizeDouble(MathFloor(wanted / step + 0.000001) * step, 8);
   if(lots < least) { gStatus = "Account too small for this stop"; return; }
   string tag = why;
   if(!(d > 0 ? trade.Buy(lots, _Symbol, 0, sl, tp, StringSubstr(tag, 0, 30)) : trade.Sell(lots, _Symbol, 0, sl, tp, StringSubstr(tag, 0, 30))))
   { Print("Order failed: ", trade.ResultRetcodeDescription()); return; }
   GlobalVariableSet(used, 1);
   dayEntries++;
   int size = ArraySize(setups);
   next.ticket = trade.ResultOrder(); next.when = TimeTradeServer(); next.riskMoney = MathAbs(lose) * lots;
   ArrayResize(setups, size + 1);
   setups[size] = next;
   GlobalVariableSet(TGV("goal"), equity * InpGoalPct / 100.0);
   GlobalVariableSet(TGV("aim"), tp);
   GlobalVariableSet(TGV("banked"), 0);
   GlobalVariableSet(TGV("n"), 1);
   GlobalVariableSet(TGV("dir"), d);
   GlobalVariableSet(TGV("t0"), tp);
   GlobalVariableDel(TGV("passed"));
   entryReason = why + ", structure shift";
   Notify(StringFormat("%s %s %.2f lots, stop %s, target %s. %s", _Symbol, d > 0 ? "BUY" : "SELL", lots,
          DoubleToString(sl, _Digits), DoubleToString(tp, _Digits), entryReason));
}

// Each target passed moves the remaining stops up: first to entry, then to the target before
void TopDownManage()
{
   BankGoal();
   ProtectProfits();
   int n = (int)GlobalVariableGet(TGV("n")), d = (int)GlobalVariableGet(TGV("dir"));
   if(n == 0 || d == 0) return;
   double price = SymbolInfoDouble(_Symbol, d > 0 ? SYMBOL_BID : SYMBOL_ASK);
   int passed = 0;
   for(int i = 0; i < n; i++) if((price - GlobalVariableGet(TGV("t" + (string)i))) * d >= 0) passed = i + 1;
   string key = TGV("passed");
   bool any = false;
   for(int i = PositionsTotal() - 1; i >= 0; i--) if(Mine(i)) any = true;
   if(!any) { GlobalVariableDel(key); return; }
   passed = (int)MathMax(passed, GlobalVariableCheck(key) ? GlobalVariableGet(key) : 0);
   if(passed == 0) return;
   GlobalVariableSet(key, passed);
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      if(!Mine(i)) continue;
      double stop = passed == 1 ? PositionGetDouble(POSITION_PRICE_OPEN) : GlobalVariableGet(TGV("t" + (string)(passed - 2)));
      stop = NormalizeDouble(stop, _Digits);
      if((stop - PositionGetDouble(POSITION_SL)) * d > _Point && (price - stop) * d > SymbolInfoInteger(_Symbol, SYMBOL_TRADE_STOPS_LEVEL) * _Point)
         trade.PositionModify(PositionGetInteger(POSITION_TICKET), stop, PositionGetDouble(POSITION_TP));
   }
}

void OnTick()
{
   DailyGuard();
   double atr = Val(hAtr, 1);
   if(atr <= 0) return;
   if(InpOHLC && InpTopDown)
   {
      TopDownManage();
      EquityLadder();
      datetime minute = iTime(_Symbol, PERIOD_M5, 0);
      if(minute == lastBar) return;
      lastBar = minute;
      s5 = ReadStructure(PERIOD_M5);
      s15 = ReadStructure(PERIOD_M15);
      s30 = ReadStructure(PERIOD_M30);
      s60 = ReadStructure(PERIOD_H1);
      s240 = ReadStructure(PERIOD_H4);
      MarkAll();
      CheckNews();
      if(Gates(atr)) { if(InpChartModel) ModelEntry(); else TopDownEntry(); }
      return;
   }
   if(InpOHLC)
   {
      OhlcManage();
      EquityLadder();
      datetime closedBar = iTime(_Symbol, gTF, 0);
      if(closedBar == lastBar) return;
      lastBar = closedBar;
      s5 = ReadStructure(PERIOD_M5);
      s15 = ReadStructure(PERIOD_M15);
      s30 = ReadStructure(PERIOD_M30);
      s60 = ReadStructure(PERIOD_H1);
      s240 = ReadStructure(PERIOD_H4);
      CheckNews();
      DrawPlan();
      if(Gates(atr)) OhlcEntry(atr);
      return;
   }
   if(InpStraddle) { TimeExits(); Straddle(atr); return; }
   ManageStops(atr);                    // always protect open trades, even when paused
   TimeExits();
   ManageBasket();

   datetime bar = iTime(_Symbol, gTF, 0);
   if(bar != lastBar) CutOnBreak();
   if(InpFastEntry && bar != fastBar && bar == lastBar) FastEntry(atr, bar);
   if(bar == lastBar) return;
   lastBar = bar;
   CheckNews();

   if(!Gates(atr)) return;

   int dir = (newsState == 2) ? NewsSignal() : TrendSignal();
   if(dir == 0 && newsState == 0 && InpFollowSignal && siteAge <= 2 * PeriodSeconds(gTF) / 60)
      dir = siteSignal == "buy" ? 1 : siteSignal == "sell" ? -1 : 0;
   entryReason = newsState == 2 ? "EA: news surprise breakout" : "EA: trend pullback";
   if(InpSMC && smcDir == dir && dir != 0) entryReason = smcWhy;
   gStatus = "Watching";
   if(InpUseSignal && siteAge <= 3 * PeriodSeconds(gTF) / 60 && ((dir > 0 && siteSignal == "sell") || (dir < 0 && siteSignal == "buy")))
      { gStatus = "Website signal disagrees"; return; }
   if(InpConfirm && newsState == 0)
   {
      int ready = 0;
      if(pendingDir != 0 && (iClose(_Symbol, gTF, 1) - iClose(_Symbol, gTF, 2)) * pendingDir > 0) ready = pendingDir;
      pendingDir = ready == 0 ? dir : 0;
      if(ready == 0) { if(dir != 0) gStatus = "Setup found: waiting to confirm"; return; }
      dir = ready;
      entryReason = InpSMC && smcDir == dir ? "Confirmed: " + smcWhy : "Confirmed setup";
   }
   if(dir == 0) return;
   if(newsState == 0 && Spike(atr))        { gStatus = "Volatility spike: not chasing"; return; }
   if(ReversalScore(dir, atr) >= 2)        { gStatus = "Reversal signs: entry skipped"; return; }
   Enter(dir, atr);
}

// Breakout with momentum in the trend direction, without waiting for the close. One per candle.
void FastEntry(double atr, datetime bar)
{
   double f = Val(hFast, 1), sl = Val(hSlow, 1), o = iOpen(_Symbol, gTF, 0), c = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   int dir = 0;
   if(f > sl && c - o > atr * 0.6 && c > iHigh(_Symbol, gTF, iHighest(_Symbol, gTF, MODE_HIGH, InpSweepBars, 1))) dir = 1;
   if(f < sl && o - c > atr * 0.6 && c < iLow(_Symbol, gTF, iLowest(_Symbol, gTF, MODE_LOW, InpSweepBars, 1))) dir = -1;
   if(dir == 0 || f <= 0 || sl <= 0 || newsState != 0 || !Gates(atr)) return;
   if(Spike(atr) || ReversalScore(dir, atr) >= 2) return;
   if(InpUseSignal && siteAge <= 3 * PeriodSeconds(gTF) / 60 && siteSignal == (dir > 0 ? "sell" : "buy")) return;
   fastBar = bar;
   entryReason = "EA: fast breakout";
   Enter(dir, atr);
}

bool Spike(double atr)
{
   for(int i = 0; i <= InpSpikeWait; i++)
      if(iHigh(_Symbol, gTF, i) - iLow(_Symbol, gTF, i) > atr * InpSpikeATR) return true;
   return false;
}

// Signs that a move in direction d is running out: RSI divergence, rejection wick, engulfing candle
int ReversalScore(int d, double atr)
{
   int score = 0;
   double o = iOpen(_Symbol, gTF, 1), c = iClose(_Symbol, gTF, 1), h = iHigh(_Symbol, gTF, 1), l = iLow(_Symbol, gTF, 1);
   int k = d > 0 ? iHighest(_Symbol, gTF, MODE_HIGH, 20, 4) : iLowest(_Symbol, gTF, MODE_LOW, 20, 4);
   bool newExtreme = d > 0 ? h > iHigh(_Symbol, gTF, k) : l < iLow(_Symbol, gTF, k);
   if(newExtreme && (Val(hRsi, 1) - Val(hRsi, k)) * d < -5) score++;                  // divergence
   double wick = d > 0 ? h - MathMax(o, c) : MathMin(o, c) - l;
   if(wick > MathAbs(c - o) * 1.5 && wick > atr * 0.4) score++;                       // rejection
   if((c - o) * d < 0 && MathAbs(c - o) > MathAbs(iClose(_Symbol, gTF, 2) - iOpen(_Symbol, gTF, 2)) && (c - iOpen(_Symbol, gTF, 2)) * d < 0) score++;
   return score;
}

double Val(int handle, int shift)
{
   double b[1];
   return CopyBuffer(handle, 0, shift, 1, b) == 1 ? b[0] : 0;
}

// Pullback in the direction of the higher timeframe trend
// Most recent confirmed swing high (d = 1) or low (d = -1): 3 lower or higher candles each side
double Swing(int d)
{
   for(int i = 4; i < 120; i++)
   {
      double v = d > 0 ? iHigh(_Symbol, gTF, i) : iLow(_Symbol, gTF, i);
      bool pivot = true;
      for(int k = 1; k <= 3; k++)
         if((d > 0 ? iHigh(_Symbol, gTF, i - k) - v : v - iLow(_Symbol, gTF, i - k)) > 0 ||
            (d > 0 ? iHigh(_Symbol, gTF, i + k) - v : v - iLow(_Symbol, gTF, i + k)) > 0) { pivot = false; break; }
      if(pivot) return v;
   }
   return 0;
}

long Vol(int shift)      // real (exchange) volume where the broker sends it, else tick volume
{
   long real = iRealVolume(_Symbol, gTF, shift);
   return real > 0 ? real : iVolume(_Symbol, gTF, shift);
}

bool Surge(int shift)
{
   double sum = 0;
   for(int i = shift + 1; i <= shift + 20; i++) sum += (double)Vol(i);
   return Vol(shift) >= sum / 20 * InpVolMult;
}

bool VolumeSurge() { return Surge(1); }

int SmcSetup(int dir, double stop, string why) { smcDir = dir; smcStop = stop; smcWhy = why; return dir; }

// Reversals at swept peaks and lows, and retests of the order block behind a break of structure
int SmcSignal()
{
   double o = iOpen(_Symbol, gTF, 1), c = iClose(_Symbol, gTF, 1), h = iHigh(_Symbol, gTF, 1), l = iLow(_Symbol, gTF, 1);
   double high = Swing(1), low = Swing(-1);
   if(high <= 0 || low <= 0) return 0;
   bool surge = VolumeSurge();
   if(surge && l < low && c > low && c > o) return SmcSetup(1, l, "Swept a swing low and closed back above on high volume");
   if(surge && h > high && c < high && c < o) return SmcSetup(-1, h, "Swept a swing high and closed back below on high volume");

   double atr = Val(hAtr, 1);
   // Support / resistance: a level that has turned price at least twice, rejected again on volume
   for(int d = -1; d <= 1 && surge; d += 2)
   {
      double level = d > 0 ? low : high, extreme = d > 0 ? l : h;
      if(MathAbs(extreme - level) > atr * 0.25 || (c - level) * d <= 0 || (c - o) * d <= 0) continue;
      int touches = 0;
      for(int i = 8; i < 120; i++)
         if(MathAbs((d > 0 ? iLow(_Symbol, gTF, i) : iHigh(_Symbol, gTF, i)) - level) < atr * 0.25) { touches++; i += 5; }
      if(touches >= 2) return SmcSetup(d, extreme, d > 0 ? "Support held again on high volume" : "Resistance held again on high volume");
   }
   // Volume gap: an imbalance left by a high-volume impulse, retested and rejected
   for(int i = 3; i <= 30; i++)
   {
      int d = iClose(_Symbol, gTF, i) > iOpen(_Symbol, gTF, i) ? 1 : -1;
      double near = d > 0 ? iLow(_Symbol, gTF, i - 1) : iHigh(_Symbol, gTF, i - 1);
      double far = d > 0 ? iHigh(_Symbol, gTF, i + 1) : iLow(_Symbol, gTF, i + 1);
      if((near - far) * d < atr * 0.2 || !Surge(i)) continue;
      double touch = d > 0 ? l : h;
      if((near - touch) * d < 0 || (c - near) * d <= 0 || (c - o) * d <= 0) continue;
      bool fresh = true;               // only the first return into the gap counts
      for(int k = 2; k < i - 1; k++)
         if((near - (d > 0 ? iLow(_Symbol, gTF, k) : iHigh(_Symbol, gTF, k))) * d >= 0) { fresh = false; break; }
      if(fresh) return SmcSetup(d, d > 0 ? MathMin(l, far) : MathMax(h, far), "Retest of a high-volume gap, rejected");
   }

   int broke = (c > high && iClose(_Symbol, gTF, 2) <= high) ? 1 : (c < low && iClose(_Symbol, gTF, 2) >= low) ? -1 : 0;
   if(broke != 0 && surge)              // order block: last opposite candle before the break
   {
      for(int i = 2; i <= 15; i++)
         if((iClose(_Symbol, gTF, i) - iOpen(_Symbol, gTF, i)) * broke < 0)
         { obDir = broke; obHigh = iHigh(_Symbol, gTF, i); obLow = iLow(_Symbol, gTF, i); break; }
      return 0;                          // wait for price to come back to it
   }
   if(obDir > 0 && c < obLow)  obDir = 0;
   if(obDir < 0 && c > obHigh) obDir = 0;
   if(obDir > 0 && l <= obHigh && c > obHigh && c > o) { obDir = 0; return SmcSetup(1, obLow, "Bullish order block retest after break of structure"); }
   if(obDir < 0 && h >= obLow && c < obLow && c < o)   { obDir = 0; return SmcSetup(-1, obHigh, "Bearish order block retest after break of structure"); }
   return 0;
}

int TrendSignal()
{
   if(InpSMC) return SmcSignal();
   double f = Val(hFast, 1), s = Val(hSlow, 1), ema = Val(hPull, 1);
   double r1 = Val(hRsi, 1), r2 = Val(hRsi, 2), close = iClose(_Symbol, gTF, 1);
   if(f <= 0 || s <= 0 || r1 <= 0 || r2 <= 0) return 0;
   int sniper = SniperSignal();
   if(sniper != 0 && sniper == (f > s ? 1 : -1)) return sniper;   // only with the trend
   if(f > s && close > ema && r2 < 45 && r1 >= 45) return 1;
   if(f < s && close < ema && r2 > 55 && r1 <= 55) return -1;
   return 0;
}

// Liquidity sweep (stop hunt that closes back inside) or a strong breakout
int SniperSignal()
{
   double o = iOpen(_Symbol, gTF, 1), c = iClose(_Symbol, gTF, 1), atr = Val(hAtr, 1);
   double hi = iHigh(_Symbol, gTF, iHighest(_Symbol, gTF, MODE_HIGH, InpSweepBars, 2));
   double lo = iLow(_Symbol, gTF, iLowest(_Symbol, gTF, MODE_LOW, InpSweepBars, 2));
   if(iLow(_Symbol, gTF, 1) < lo && c > lo && c > o) return 1;
   if(iHigh(_Symbol, gTF, 1) > hi && c < hi && c < o) return -1;
   if(c > hi && c - o > atr * 0.8) return 1;
   if(c < lo && o - c > atr * 0.8) return -1;
   return 0;
}

// After a release: the last candle must agree with the surprise
int NewsSignal()
{
   double o = iOpen(_Symbol, gTF, 1), c = iClose(_Symbol, gTF, 1);
   if(newsBias > 0 && c > o && c > iHigh(_Symbol, gTF, 2)) return 1;
   if(newsBias < 0 && c < o && c < iLow(_Symbol, gTF, 2)) return -1;
   return 0;
}

void CheckNews()
{
   datetime now = TimeTradeServer();
   if(!InpUseNews || now - newsChecked < 15) return;
   newsChecked = now;
   newsState = 0; newsBias = 0; newsText = "none";
   int score = 0; bool blocked = false, reacting = false;
   string cur[2];
   cur[0] = SymbolInfoString(_Symbol, SYMBOL_CURRENCY_BASE);
   cur[1] = SymbolInfoString(_Symbol, SYMBOL_CURRENCY_PROFIT);
   for(int i = 0; i < 2; i++)
   {
      if(i == 1 && cur[1] == cur[0]) break;
      MqlCalendarValue v[];
      if(!CalendarValueHistory(v, now - InpNewsWindow * 60, now + InpNewsBefore * 60, NULL, cur[i])) continue;
      for(int j = 0; j < ArraySize(v); j++)
      {
         MqlCalendarEvent e;
         if(!CalendarEventById(v[j].event_id, e) || e.importance != CALENDAR_IMPORTANCE_HIGH) continue;
         newsText = cur[i] + " " + e.name;
         long age = (long)(now - v[j].time);
         if(age < InpNewsWait * 60) { blocked = true; continue; }
         int s = 0;                      // +1 good for that currency, -1 bad
         if(v[j].HasActualValue() && v[j].impact_type == CALENDAR_IMPACT_POSITIVE) s = 1;
         if(v[j].HasActualValue() && v[j].impact_type == CALENDAR_IMPACT_NEGATIVE) s = -1;
         score += (i == 0) ? s : -s;     // good for quote currency pushes price down
         reacting = true;
      }
   }
   // No data, neutral or conflicting releases: stand aside
   if(blocked || (reacting && score == 0)) newsState = 1;
   else if(reacting) { newsState = 2; newsBias = score > 0 ? 1 : -1; }
}

string Clock(long secs) { return StringFormat("%02d:%02d:%02d", secs / 3600, (secs / 60) % 60, secs % 60); }

// High and medium events for this symbol: the last 2 hours and the next 24
void ReadCalendar()
{
   datetime now = TimeTradeServer();
   if(now - calRead < 1) return;
   calRead = now;
   for(int k = 0; k < 4; k++) { cal[k] = ""; calColor[k] = clrSilver; }
   string cur[2];
   cur[0] = SymbolInfoString(_Symbol, SYMBOL_CURRENCY_BASE);
   cur[1] = SymbolInfoString(_Symbol, SYMBOL_CURRENCY_PROFIT);
   datetime when[]; string line[]; color col[];
   int n = 0;
   for(int i = 0; i < 2; i++)
   {
      MqlCalendarValue v[];
      if((i == 1 && cur[1] == cur[0]) || !CalendarValueHistory(v, now - 7200, now + 86400, NULL, cur[i])) continue;
      for(int j = 0; j < ArraySize(v); j++)
      {
         MqlCalendarEvent e;
         if(!CalendarEventById(v[j].event_id, e) || e.importance < CALENDAR_IMPORTANCE_MODERATE) continue;
         long secs = (long)v[j].time - (long)now;
         string t = secs >= 0 ? "in " + Clock(secs) : Clock(-secs) + " ago";
         if(v[j].HasActualValue()) t += " A:" + DoubleToString(v[j].GetActualValue(), 1);
         if(v[j].HasForecastValue()) t += " F:" + DoubleToString(v[j].GetForecastValue(), 1);
         ArrayResize(when, n + 1); ArrayResize(line, n + 1); ArrayResize(col, n + 1);
         when[n] = v[j].time;
         line[n] = cur[i] + " " + StringSubstr(e.name, 0, 24) + "  " + t;
         col[n] = e.importance == CALENDAR_IMPORTANCE_HIGH ? C'255,90,90' : clrOrange;
         n++;
      }
   }
   // soonest upcoming first; recent releases rank by how long ago they were
   for(int k = 0; k < 4 && k < n; k++)
   {
      int best = -1; long score = LONG_MAX;
      for(int j = 0; j < n; j++)
      {
         long s = MathAbs((long)when[j] - (long)now);
         if(line[j] != "" && s < score) { score = s; best = j; }
      }
      if(best < 0) break;
      cal[k] = line[best]; calColor[k] = col[best]; line[best] = "";
   }
}

bool Mine(int i)
{
   ulong t = PositionGetTicket(i);
   return t > 0 && PositionGetString(POSITION_SYMBOL) == _Symbol && PositionGetInteger(POSITION_MAGIC) == gMagic;
}

double Lots(int dir, double price, double sl, double factor)
{
   double equity = AccountInfoDouble(ACCOUNT_EQUITY), loss = 0;
   double risk = (equity >= InpBigEquity ? InpRiskBig : InpRiskSmall) / 100.0 * factor;
   if(!OrderCalcProfit(dir > 0 ? ORDER_TYPE_BUY : ORDER_TYPE_SELL, _Symbol, 1.0, price, sl, loss) || loss == 0) return 0;
   double step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   double lots = MathFloor(equity * risk / MathAbs(loss) / step) * step;
   lots = MathMin(lots, MathMin(InpMaxLot, SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX)));
   if(lots < SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN)) return 0;   // never force a bigger risk
   return NormalizeDouble(lots, 8);
}

void Enter(int dir, double atr)
{
   int count = 0; double lastEntry = 0; datetime newest = 0; bool safe = true;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      if(!Mine(i)) continue;
      int d = PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY ? 1 : -1;
      if(d != dir) return;                              // no opposite positions
      double open = PositionGetDouble(POSITION_PRICE_OPEN), sl = PositionGetDouble(POSITION_SL);
      if(sl == 0 || (sl - open) * d < 0) safe = false;  // stop not yet at entry
      datetime t = (datetime)PositionGetInteger(POSITION_TIME);
      if(t >= newest) { newest = t; lastEntry = open; }
      count++;
   }
   double price = SymbolInfoDouble(_Symbol, dir > 0 ? SYMBOL_ASK : SYMBOL_BID);
   if(count > 0)
   {
      if(AccountInfoInteger(ACCOUNT_MARGIN_MODE) != ACCOUNT_MARGIN_MODE_RETAIL_HEDGING) return;
      double margin = AccountInfoDouble(ACCOUNT_MARGIN_LEVEL);
      if((!InpNoLimit && count >= MaxPositions()) || !safe || (price - lastEntry) * dir < atr * InpAddStepATR) return;
      if(margin > 0 && margin < InpMinMargin) { gStatus = "Margin floor: no more adds"; return; }
   }
   double swing = dir > 0 ? iLow(_Symbol, gTF, iLowest(_Symbol, gTF, MODE_LOW, 10, 0))
                          : iHigh(_Symbol, gTF, iHighest(_Symbol, gTF, MODE_HIGH, 10, 0));
   double dist = MathMax(atr * gSL, (price - swing) * dir + atr * 0.3);
   if(InpSMC && smcDir == dir && smcStop > 0) dist = MathMax(atr * 0.5, (price - smcStop) * dir + atr * 0.2);
   double sl = NormalizeDouble(price - dir * MathMin(dist, atr * (InpSMC ? 4 : 3)), _Digits);
   double tp = InpHoldForTarget ? 0 : NormalizeDouble(price + dir * atr * gTP, _Digits);
   if(!WithMarket(dir)) { gStatus = "Against M15/M30/H1 or current move: skipped"; return; }
   // Total risk per signal stays the same; bigger accounts split it into more orders
   int orders = count > 0 ? 1 : BaseEntries();
   double factor = count > 0 ? InpAddFactor : 1.0;
   double lots = Lots(dir, price, sl, factor / orders);
   if(lots <= 0 && orders > 1) { orders = 1; lots = Lots(dir, price, sl, factor); }
   if(lots <= 0) { gStatus = "Account too small for this stop"; return; }
   int opened = 0;
   for(int k = 0; k < orders; k++)
   {
      // later orders take profit further out, leaving runners for the trail
      double target = tp == 0 ? 0 : NormalizeDouble(price + (tp - price) * (1.0 + 0.5 * k), _Digits);
      bool ok = dir > 0 ? trade.Buy(lots, _Symbol, 0, sl, target, "BSB") : trade.Sell(lots, _Symbol, 0, sl, target, "BSB");
      if(!ok) { Print("Order failed: ", trade.ResultRetcodeDescription()); break; }
      dayEntries++; opened++;
   }
   if(opened > 0) smcDir = 0;
   if(opened > 0)
      Notify(StringFormat("%s %s %d order(s), %.2f lots at %s, stop %s. Why: %s, %s chart, RSI %.0f. %s", _Symbol,
             dir > 0 ? "BUY" : "SELL", opened, lots * opened, DoubleToString(price, _Digits), DoubleToString(sl, _Digits),
             entryReason, StringSubstr(EnumToString(gTF), 7), Val(hRsi, 1), IsDemo() ? "Demo" : "Real"));
}

int BaseEntries()
{
   if(AccountInfoInteger(ACCOUNT_MARGIN_MODE) != ACCOUNT_MARGIN_MODE_RETAIL_HEDGING) return 1;
   double eq = AccountInfoDouble(ACCOUNT_EQUITY);
   int orders = eq < InpSmallEquity ? 1 : eq < InpBigEquity ? 2 : 3;
   if(!GlobalVariableCheck(GV("base"))) GlobalVariableSet(GV("base"), eq);
   double base = GlobalVariableGet(GV("base"));
   if(base > 0 && eq >= base * 2) orders += (int)MathFloor(MathLog(eq / base) / MathLog(2.0));
   return (int)MathMin(orders, 5);
}

// Two adds normally, one more after three winning closes in a row
int MaxPositions()
{
   int wins = 0, seen = 0;
   if(HistorySelect(TimeTradeServer() - 7 * 86400, TimeTradeServer() + 3600))
      for(int i = HistoryDealsTotal() - 1; i >= 0 && seen < 3; i--)
      {
         ulong d = HistoryDealGetTicket(i);
         if(HistoryDealGetInteger(d, DEAL_MAGIC) != gMagic || HistoryDealGetString(d, DEAL_SYMBOL) != _Symbol ||
            HistoryDealGetInteger(d, DEAL_ENTRY) != DEAL_ENTRY_OUT) continue;
         seen++;
         if(HistoryDealGetDouble(d, DEAL_PROFIT) > 0) wins++;
      }
   return BaseEntries() + 2 + (wins == 3 ? 1 : 0);
}

// Trail the whole group: once every trade is in profit, protect the peak and close all together
void ManageBasket()
{
   if(InpHoldForTarget) return;
   int n = 0, dir = 0; bool allGreen = true; double total = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      if(!Mine(i)) continue;
      double p = PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP);
      dir = PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY ? 1 : -1;
      n++; total += p;
      if(p <= 0) allGreen = false;
   }
   string key = GV("peak_" + _Symbol + "_" + (string)gMagic);
   if(n < 2) { GlobalVariableDel(key); return; }
   double peak = GlobalVariableCheck(key) ? GlobalVariableGet(key) : 0;
   if(peak == 0 && (!allGreen || total < AccountInfoDouble(ACCOUNT_EQUITY) * InpBasketStart / 100.0)) return;
   if(total > peak) { peak = total; GlobalVariableSet(key, peak); }
   bool flipped = siteAge <= 2 * PeriodSeconds(gTF) / 60 && ((dir > 0 && siteSignal == "sell") || (dir < 0 && siteSignal == "buy"));
   if(total > peak * (1 - InpBasketGive / 100.0) && !(flipped && total > 0)) return;
   exitReason = flipped ? "Model signal reversed" : "Group trailing exit";
   for(int i = PositionsTotal() - 1; i >= 0; i--)
      if(Mine(i)) trade.PositionClose(PositionGetInteger(POSITION_TICKET));
}

// Price must be on the right side of a rising/falling average, and the higher timeframe not against it

// +1 up, -1 down, 0 unclear: a break of the last 5 candles wins, otherwise the moving averages
int Bias(int i)
{
   double close = iClose(_Symbol, highTF[i], 1);
   if(close > iHigh(_Symbol, highTF[i], iHighest(_Symbol, highTF[i], MODE_HIGH, 5, 2))) return 1;
   if(close < iLow(_Symbol, highTF[i], iLowest(_Symbol, highTF[i], MODE_LOW, 5, 2))) return -1;
   double fast = Val(highFast[i], 1), slow = Val(highSlow[i], 1);
   if(fast <= 0 || slow <= 0) return 0;
   if(close > slow && fast > slow) return 1;
   if(close < slow && fast < slow) return -1;
   return 0;
}

bool HigherAgree(int d)
{
   int agree = 0;
   for(int i = 0; i < 3; i++) if(Bias(i) == d) agree++;
   return agree >= InpTFAgree;
}

string Side(int t) { return t > 0 ? "up" : t < 0 ? "down" : "none"; }
string Arrow(int i) { int b = Bias(i); return b > 0 ? "up" : b < 0 ? "down" : "flat"; }

bool WithMarket(int d)
{
   if(!HigherAgree(d)) return false;
   if(!InpFollowTrend) return true;
   double now = Val(hPull, 1), before = Val(hPull, 4), higher = Val(hFast, 1);
   double close = iClose(_Symbol, gTF, 1);
   return now > 0 && higher > 0 && (close - now) * d > 0 && (now - before) * d > 0 &&
          (SymbolInfoDouble(_Symbol, SYMBOL_BID) - higher) * d > 0;
}

void CutOnBreak()
{
   if(!InpCutOnBreak) return;
   double low = iLow(_Symbol, gTF, iLowest(_Symbol, gTF, MODE_LOW, 10, 2));
   double high = iHigh(_Symbol, gTF, iHighest(_Symbol, gTF, MODE_HIGH, 10, 2));
   double close = iClose(_Symbol, gTF, 1);
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      if(!Mine(i) || PositionGetDouble(POSITION_PROFIT) >= 0) continue;
      int d = PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY ? 1 : -1;
      if((d > 0 && close < low) || (d < 0 && close > high))
      { exitReason = "Structure broke against the trade"; trade.PositionClose(PositionGetInteger(POSITION_TICKET)); }
   }
}

void DeletePending()
{
   for(int i = OrdersTotal() - 1; i >= 0; i--)
   {
      ulong t = OrderGetTicket(i);
      if(t > 0 && OrderGetString(ORDER_SYMBOL) == _Symbol && OrderGetInteger(ORDER_MAGIC) == gMagic) trade.OrderDelete(t);
   }
}

// Both sides wait around price; the first to fill cancels the other and is trailed on every tick
void Straddle(double atr)
{
   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK), bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double minGap = SymbolInfoInteger(_Symbol, SYMBOL_TRADE_STOPS_LEVEL) * _Point + (ask - bid);
   bool open = false;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      if(!Mine(i)) continue;
      open = true;
      int d = PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY ? 1 : -1;
      double entry = PositionGetDouble(POSITION_PRICE_OPEN), sl = PositionGetDouble(POSITION_SL), price = d > 0 ? bid : ask;
      if((price - entry) * d < atr * InpStraddleTrail) continue;
      double target = NormalizeDouble(price - d * MathMax(atr * InpStraddleTrail, minGap), _Digits);
      if(sl == 0 || (target - sl) * d > atr * 0.05)
         trade.PositionModify(PositionGetInteger(POSITION_TICKET), target, PositionGetDouble(POSITION_TP));
   }
   static datetime placedAt = 0;
   if(open) { DeletePending(); return; }
   if(TimeCurrent() - placedAt < 5) return;               // re-centre at most every 5 seconds
   placedAt = TimeCurrent();
   DeletePending();
   if(!Gates(atr)) return;
   double gap = MathMax(atr * InpStraddleDist, minGap), stop = MathMax(atr * InpStraddleSL, minGap);
   for(int d = -1; d <= 1; d += 2)
   {
      double entry = NormalizeDouble((d > 0 ? ask : bid) + d * gap, _Digits);
      double sl = NormalizeDouble(entry - d * stop, _Digits);
      if(!HigherAgree(d)) continue;
      double lots = Lots(d, entry, sl, 1.0);
      if(lots <= 0) { gStatus = "Account too small for this stop"; continue; }
      bool ok = d > 0 ? trade.BuyStop(lots, entry, _Symbol, sl) : trade.SellStop(lots, entry, _Symbol, sl);
      if(!ok) Print("Pending order failed: ", trade.ResultRetcodeDescription());
   }
   gStatus = "Straddle armed";
}

void ManageStops(double atr)
{
   double minGap = SymbolInfoInteger(_Symbol, SYMBOL_TRADE_STOPS_LEVEL) * _Point;
   double spread = SymbolInfoDouble(_Symbol, SYMBOL_ASK) - SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double rsi = Val(hRsi, 0);
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      if(!Mine(i)) continue;
      ulong ticket = PositionGetInteger(POSITION_TICKET);
      int d = PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY ? 1 : -1;
      double open = PositionGetDouble(POSITION_PRICE_OPEN), sl = PositionGetDouble(POSITION_SL);
      double tp = PositionGetDouble(POSITION_TP), volume = PositionGetDouble(POSITION_VOLUME);
      double price = SymbolInfoDouble(_Symbol, d > 0 ? SYMBOL_BID : SYMBOL_ASK);
      double gain = (price - open) * d;

      // Sniper exit: bank the profit when the move is exhausted
      if(!InpHoldForTarget && gain >= atr * InpBE_ATR && rsi > 0 && (d > 0 ? rsi >= InpExitRSI : rsi <= 100 - InpExitRSI))
      { exitReason = "Move exhausted (RSI)"; trade.PositionClose(ticket); continue; }

      if(!InpHoldForTarget && InpReversalExit && gain >= atr * InpBE_ATR && ReversalScore(d, atr) >= 2)
      { exitReason = "Reversal signs, profit taken"; trade.PositionClose(ticket); continue; }

      // Partial close, once per position
      if(!InpHoldForTarget && InpPartialPct > 0 && gain >= atr * InpPartialAt && !GlobalVariableCheck(GV("p" + (string)ticket)) &&
         AccountInfoInteger(ACCOUNT_MARGIN_MODE) == ACCOUNT_MARGIN_MODE_RETAIL_HEDGING)
      {
         double step = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP), min = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
         double part = NormalizeDouble(MathFloor(volume * InpPartialPct / 100.0 / step) * step, 8);
         if(part >= min && volume - part >= min)
         {
            exitReason = "Partial profit banked";
            if(trade.PositionClosePartial(ticket, part)) GlobalVariableSet(GV("p" + (string)ticket), 1);
         }
      }

      // Stop only ever moves in the trade's favour: breakeven + costs, then lock a share of the gain, then trail
      double locked = -1;                    // profit distance to protect
      if(gain >= atr * InpBE_ATR)      locked = spread * 2;
      if(gain >= atr * InpLockStart)   locked = MathMax(locked, gain * MathMin(InpLockPct, 0.9));
      if(gain >= atr * InpTrailStart)  locked = MathMax(locked, gain - atr * InpTrail_ATR);
      // Target reached: keep the trade open, lock most of the profit and push the take profit out
      bool extend = false;
      if(InpTargetPct > 0 && gain > 0 && PositionGetDouble(POSITION_PROFIT) >= AccountInfoDouble(ACCOUNT_EQUITY) * InpTargetPct / 100.0)
      {
         locked = MathMax(locked, gain * MathMin(InpTargetLock, 0.95));
         if((tp - price) * d < atr) { tp = NormalizeDouble(price + d * atr * 2, _Digits); extend = true; }
      }
      if(InpHoldForTarget)       // breakeven plus costs, then only behind new swing points
      {
         extend = false;
         locked = gain >= atr * InpBE_ATR ? spread * 2 : -1;
         double point = Swing(-d);
         if(locked >= 0 && point > 0) locked = MathMax(locked, (point - d * atr * 0.2 - open) * d);
      }
      if(locked < 0 || gain - locked <= minGap) continue;
      double target = NormalizeDouble(open + d * locked, _Digits);
      if(sl != 0 && (target - sl) * d <= atr * 0.05) { if(!extend) continue; target = sl; }
      trade.PositionModify(ticket, target, tp);
   }
}

// Intraday only: nothing is held too long or past the closing hour
void TimeExits()
{
   MqlDateTime now;
   TimeToStruct(TimeTradeServer(), now);
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      if(!Mine(i)) continue;
      if(gHold > 0 && (now.hour >= InpCloseHour || (!InpHoldForTarget && TimeCurrent() - PositionGetInteger(POSITION_TIME) >= gHold * 60)))
         { exitReason = "Time limit or end of day"; trade.PositionClose(PositionGetInteger(POSITION_TICKET)); }
   }
}

void CloseAll()
{
   DeletePending();
   if(Halted()) exitReason = "Daily loss limit";
   else if(exitReason != "Equity step banked") exitReason = "Closed from dashboard";
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);                   // all symbols, this EA only
      if(t > 0 && Ours(PositionGetInteger(POSITION_MAGIC)))
      {
         trade.SetTypeFillingBySymbol(PositionGetString(POSITION_SYMBOL));
         trade.PositionClose(t);
      }
   }
   trade.SetTypeFillingBySymbol(_Symbol);
}

void DailyGuard()
{
   double day = (double)(TimeTradeServer() / 86400), eq = AccountInfoDouble(ACCOUNT_EQUITY);
   if(eq <= 0) return;
   if(GlobalVariableGet(GV("day")) != day)
   {
      GlobalVariableSet(GV("day"), day);
      GlobalVariableSet(GV("eq"), eq);
      GlobalVariableSet(GV("halt"), 0);
   }
   if(InpDailyLossPct <= 0) GlobalVariableSet(GV("halt"), 0);
   else if(eq <= GlobalVariableGet(GV("eq")) * (1 - InpDailyLossPct / 100.0)) GlobalVariableSet(GV("halt"), 1);
   if(Halted()) { CloseAll(); return; }  // retried until everything is closed
   // Profit ladder: bank everything each time equity climbs a step, then aim for the next step
   if(InpStepPct <= 0) return;
   double base = GlobalVariableGet(GV("step"));
   if(base <= 0) { GlobalVariableSet(GV("step"), eq); return; }
   int mine = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
      if(PositionGetTicket(i) > 0 && Ours(PositionGetInteger(POSITION_MAGIC))) mine++;
   if(mine > 0 && eq >= base * (1 + InpStepPct / 100.0))
   {
      exitReason = "Equity step banked";
      CloseAll();
      GlobalVariableSet(GV("step"), AccountInfoDouble(ACCOUNT_EQUITY));
   }
}

//--- Dashboard (all positions scale with the Windows display setting)
int S(int v) { return (int)MathRound(v * TerminalInfoInteger(TERMINAL_SCREEN_DPI) / 96.0); }

int scrollY = 0, viewBottom = 500;      // scroll position and panel height
#define CONTENT_END 646

bool Pinned(string n)
{
   return n == "body" || n == "head" || n == "title" || n == "mode" || n == "min" || n == "up" || n == "dn" || n == "pause" || n == "close";
}

void Scroll(int delta)
{
   int maxScroll = (int)MathMax(0, CONTENT_END - (viewBottom - 44));
   int next = (int)MathMax(0, MathMin(maxScroll, scrollY + delta));
   if(next == scrollY) return;
   scrollY = next;
   ObjectsDeleteAll(0, P);               // rebuild so the layering stays right
   Draw();
}

void Box(string n, int x, int y, int w, int h, color bg, ENUM_OBJECT type, string text = "", color fg = clrWhite, int size = 9)
{
   string name = P + n;
   if(!Pinned(n))
   {
      y -= scrollY;
      int limit = viewBottom - 44;
      if(type == OBJ_RECTANGLE_LABEL)   // clip backgrounds to the visible area
      {
         int top = (int)MathMax(y, 34), bottom = (int)MathMin(y + h, limit);
         if(bottom <= top) { ObjectDelete(0, name); return; }
         y = top; h = bottom - top;
      }
      else if(y < 34 || y + (type == OBJ_LABEL ? 18 : h) > limit) { ObjectDelete(0, name); return; }
   }
   if(ObjectFind(0, name) < 0) ObjectCreate(0, name, type, 0, 0, 0);
   ObjectSetInteger(0, name, OBJPROP_XDISTANCE, S(x));
   ObjectSetInteger(0, name, OBJPROP_YDISTANCE, S(InpPanelY + y));
   if(type != OBJ_LABEL)
   {
      ObjectSetInteger(0, name, OBJPROP_XSIZE, S(w));
      ObjectSetInteger(0, name, OBJPROP_YSIZE, S(h));
      ObjectSetInteger(0, name, OBJPROP_BGCOLOR, bg);
      ObjectSetInteger(0, name, OBJPROP_BORDER_TYPE, BORDER_FLAT);
   }
   if(type != OBJ_RECTANGLE_LABEL)
   {
      ObjectSetString(0, name, OBJPROP_TEXT, text == "" ? " " : text);
      ObjectSetString(0, name, OBJPROP_FONT, "Segoe UI");
      ObjectSetInteger(0, name, OBJPROP_COLOR, fg);
      ObjectSetInteger(0, name, OBJPROP_FONTSIZE, size);
   }
}

void Text(string n, int x, int y, string text, color c = clrWhite, int size = 9)
{
   Box(n, x, y, 0, 0, clrNONE, OBJ_LABEL, text, c, size);
}

string Fit(string t, int max) { return StringLen(t) <= max ? t : StringSubstr(t, 0, max - 3) + "..."; }

void Section(string n, int y, string title)
{
   Box(n + "bar", 16, y, 328, 18, C'34,48,96', OBJ_RECTANGLE_LABEL);
   Text(n + "t", 22, y + 1, title, C'120,200,255', 8);
}

void Row(string n, int y, string key, string value, color c = clrWhite)
{
   Text(n + "k", 22, y, key, C'140,155,190');
   Text(n + "v", 112, y, Fit(value, 33), c);
}

void Draw()
{
   int room = (int)(ChartGetInteger(0, CHART_HEIGHT_IN_PIXELS) * 96 / TerminalInfoInteger(TERMINAL_SCREEN_DPI)) - InpPanelY - 6;
   room = (int)MathMax(160, MathMin(CONTENT_END + 44, room));
   if(room != viewBottom) { viewBottom = room; ObjectsDeleteAll(0, P); }
   scrollY = (int)MathMax(0, MathMin(scrollY, CONTENT_END - (viewBottom - 44)));
   if(!minimized)   // panel first, so it sits behind the text
      Box("body", 10, 30, 340, viewBottom - 30, C'15,21,42', OBJ_RECTANGLE_LABEL);
   Box("head", 10, 0, 340, 32, C'40,56,120', OBJ_RECTANGLE_LABEL);
   Text("title", 22, 6, "BENTELY SNIPER", clrGold, 11);
   Box("up", 154, 6, 24, 20, C'65,88,165', OBJ_BUTTON, ShortToString(0x25B2), clrWhite, 8);
   Box("dn", 182, 6, 24, 20, C'65,88,165', OBJ_BUTTON, ShortToString(0x25BC), clrWhite, 8);
   Box("min", 312, 4, 30, 24, C'65,88,165', OBJ_BUTTON, minimized ? "+" : "-");
   if(!minimized)
   {
      int n = 0; double pl = 0, vol = 0;
      for(int i = PositionsTotal() - 1; i >= 0; i--)
         if(Mine(i)) { n++; pl += PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP); vol += PositionGetDouble(POSITION_VOLUME); }
      double eq = AccountInfoDouble(ACCOUNT_EQUITY), today = eq - GlobalVariableGet(GV("eq"));

      Section("a", 38, "ACCOUNT #" + (string)AccountInfoInteger(ACCOUNT_LOGIN) + "  |  " + gModeName + " " + StringSubstr(EnumToString(gTF), 7));
      Row("bal", 59, "Balance", DoubleToString(AccountInfoDouble(ACCOUNT_BALANCE), 2));
      Row("eq", 76, "Equity", DoubleToString(eq, 2));
      Row("day", 93, "Today", DoubleToString(today, 2), today >= 0 ? clrLime : clrTomato);
      Row("pos", 110, "Positions", StringFormat("%d  (%.2f lots)", n, vol));
      Row("pl", 127, "Open P/L", DoubleToString(pl, 2), pl >= 0 ? clrLime : clrTomato);

      Section("m", 148, InpOHLC ? "STRUCTURE  M5 " + Side(s5.trend) + "  M15 " + Side(s15.trend)
              : "TREND  M15 " + Arrow(0) + "  M30 " + Arrow(1) + "  H1 " + Arrow(2));
      Row("spr", 169, "Spread", (string)SymbolInfoInteger(_Symbol, SYMBOL_SPREAD) + " points");
      Row("web", 186, "Website", siteState, siteState == "connected" ? clrLime : clrOrange);
      Row("mod", 203, "Model", siteModel);
      color sc = siteSignal == "buy" ? clrLime : siteSignal == "sell" ? clrTomato : clrSilver;
      string sig = siteSignal;
      StringToUpper(sig);
      Row("sig", 220, "Signal", siteAge < 9999 ? sig + "  p_up " + pUp + "  (" + (string)siteAge + "m)" : "none yet", sc);

      // Banner: red = high impact news or risky headline, orange = waiting, green = calm
      bool high = newsText != "none", alert = high || siteRisk;
      color band = newsState == 1 ? C'190,100,0' : alert ? C'185,30,40' : C'20,95,65';
      string label = newsState == 1 ? "HIGH IMPACT NEWS - WAITING" : newsState == 2 ? "HIGH IMPACT NEWS - REACTING"
                     : high ? "HIGH IMPACT NEWS" : siteRisk ? "RISKY HEADLINE" : "NO HIGH IMPACT NEWS";
      Box("band", 16, 241, 328, 40, band, OBJ_RECTANGLE_LABEL);
      Text("band1", 22, 243, label, clrWhite, 10);
      Text("band2", 22, 262, high ? Fit(newsText, 48) : "Calendar is clear for this symbol", clrWhite, 8);
      for(int k = 0; k < 4; k++)
         Text("cal" + (string)k, 22, 286 + k * 16, k == 0 && cal[0] == "" ? "No high or medium events in 24h" : Fit(cal[k], 52), calColor[k], 8);

      Section("h", 354, "HEADLINES  (red high | orange medium)");
      for(int k = 0; k < 5; k++)
      {
         string part[];
         string top = "", rest = "";
         color c = clrSilver;
         if(StringSplit(feed[k], '|', part) >= 3)
         {
            c = part[0] == "H" ? C'255,90,90' : part[0] == "M" ? clrOrange : clrSilver;
            string full = Clock(StringToInteger(part[1]) + (long)(TimeLocal() - siteOk)) + "  " + part[2];
            top = StringSubstr(full, 0, 52);
            rest = Fit(StringSubstr(full, 52), 52);
         }
         else if(k == 0) top = "No headlines for this symbol yet";
         Text("h" + (string)k + "a", 22, 376 + k * 32, top, c, 8);
         Text("h" + (string)k + "b", 22, 390 + k * 32, rest, c, 8);
      }

      Section("p", 540, "CLOSED TRADES  (profit | trades | wins)");
      Row("p0", 561, "Today", perf[0]);
      Row("p1", 578, "7 days", perf[1]);
      Row("p2", 595, "30 days", perf[2]);

      Box("st", 16, 618, 328, 24, C'34,40,66', OBJ_RECTANGLE_LABEL);
      Text("stv", 22, 622, Fit(Halted() ? "Daily loss limit hit" : paused ? "Paused" : gStatus, 46), clrGold);
      Box("pause", 16, viewBottom - 38, 158, 32, paused ? C'20,150,90' : C'200,130,20', OBJ_BUTTON, paused ? "RESUME" : "PAUSE", clrWhite, 10);
      Box("close", 186, viewBottom - 38, 158, 32, C'190,50,50', OBJ_BUTTON, "CLOSE ALL", clrWhite, 10);
   }
   ChartRedraw();
}

void OnChartEvent(const int id, const long &lp, const double &dp, const string &name)
{
   if(id == CHARTEVENT_CHART_CHANGE) { Draw(); return; }
   if(id == CHARTEVENT_MOUSE_MOVE || id == CHARTEVENT_MOUSE_WHEEL)
   {
      int mx = id == CHARTEVENT_MOUSE_WHEEL ? (int)(short)lp : (int)lp;
      int my = id == CHARTEVENT_MOUSE_WHEEL ? (int)(short)(lp >> 16) : (int)dp;
      bool over = !minimized && mx >= S(10) && mx <= S(350) && my >= S(InpPanelY) && my <= S(InpPanelY + viewBottom);
      ChartSetInteger(0, CHART_MOUSE_SCROLL, !over);   // keep the chart still over the panel
      if(over && id == CHARTEVENT_MOUSE_WHEEL) Scroll(dp < 0 ? 34 : -34);
      return;
   }
   if(id != CHARTEVENT_OBJECT_CLICK) return;
   if(name == P + "up" || name == P + "dn")
   {
      ObjectSetInteger(0, name, OBJPROP_STATE, false);
      Scroll(name == P + "up" ? -68 : 68);
      return;
   }
   if(name == P + "mode") ObjectSetInteger(0, name, OBJPROP_STATE, false);
   if(name == P + "min") { minimized = !minimized; ObjectsDeleteAll(0, P); }
   else if(name == P + "pause") { paused = !paused; if(paused) DeletePending(); }
   else if(name == P + "close") { paused = true; CloseAll(); }
   else return;
   ObjectSetInteger(0, name, OBJPROP_STATE, false);
   Draw();
}
//+------------------------------------------------------------------+
