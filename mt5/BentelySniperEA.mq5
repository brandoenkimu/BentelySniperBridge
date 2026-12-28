#property copyright "BentelySniperBridge"
#property version   "1.00"
#property description "Scalping EA with news filter and dashboard. Test on DEMO first."
#include <Trade\Trade.mqh>

input group "Safety"
input bool   InpAllowLive    = false;   // Allow trading on a LIVE account
input long   InpMagic        = 20261228;
input double InpDailyLossPct = 3.0;     // Daily loss limit %: close EA trades, stop for the day
input double InpMaxSpreadATR = 0.20;    // Max spread as a fraction of ATR

input group "Lot sizing"
input double InpRiskSmall    = 0.50;    // Risk % per entry, smaller accounts
input double InpRiskBig      = 0.25;    // Risk % per entry, big accounts
input double InpBigEquity    = 10000;   // "Big account" starts at this equity
input double InpMaxLot       = 5.0;     // Hard lot cap

input group "Entry"
input ENUM_TIMEFRAMES InpTF      = PERIOD_M5;
input ENUM_TIMEFRAMES InpTrendTF = PERIOD_M15;

input group "Exits (multiples of ATR)"
input double InpSL_ATR       = 1.5;
input double InpTP_ATR       = 3.0;
input double InpBE_ATR       = 1.0;     // Move stop to entry after this profit
input double InpTrailStart   = 1.5;
input double InpTrail_ATR    = 1.0;

input group "Adding to winners (hedging accounts)"
input int    InpMaxAdds      = 2;
input double InpAddStepATR   = 1.2;     // Price must move this far past the last entry
input double InpAddFactor    = 0.5;     // Add size compared with a normal entry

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
input int    InpPanelY        = 120;     // Panel distance from top (below one-click buttons)

#define P "BSB_"
string siteSignal = "none", siteModel = "n/a", headline = "none", pUp = "0", siteState = "not connected";
int siteAge = 9999; bool siteRisk = false;
datetime siteOk = 0, siteTried = 0, statsTried = 0;
string perf[3];
CTrade trade;
int hFast, hSlow, hPull, hRsi, hAtr;
datetime lastBar = 0, newsChecked = 0;
bool paused = false, minimized = false;
int newsState = 0, newsBias = 0;       // state: 0 normal, 1 blocked, 2 reaction
string newsText = "none", gStatus = "starting";

string GV(string k) { return P + (string)AccountInfoInteger(ACCOUNT_LOGIN) + "_" + k; }
bool IsDemo() { return AccountInfoInteger(ACCOUNT_TRADE_MODE) == ACCOUNT_TRADE_MODE_DEMO; }
bool Halted() { return GlobalVariableGet(GV("halt")) > 0; }

int OnInit()
{
   hFast = iMA(_Symbol, InpTrendTF, 50, 0, MODE_EMA, PRICE_CLOSE);
   hSlow = iMA(_Symbol, InpTrendTF, 200, 0, MODE_EMA, PRICE_CLOSE);
   hPull = iMA(_Symbol, InpTF, 20, 0, MODE_EMA, PRICE_CLOSE);
   hRsi  = iRSI(_Symbol, InpTF, 7, PRICE_CLOSE);
   hAtr  = iATR(_Symbol, InpTF, 14);
   if(hFast == INVALID_HANDLE || hSlow == INVALID_HANDLE || hPull == INVALID_HANDLE ||
      hRsi == INVALID_HANDLE || hAtr == INVALID_HANDLE) return INIT_FAILED;
   trade.SetExpertMagicNumber(InpMagic);
   trade.SetTypeFillingBySymbol(_Symbol);
   trade.SetDeviationInPoints(20);
   EventSetTimer(1);
   Draw();
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason) { EventKillTimer(); ObjectsDeleteAll(0, P); }
void OnTimer() { DailyGuard(); CheckNews(); SyncSite(); Stats(); Draw(); }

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

// Signals, headlines and the subscription check, plus account tracking on the website
void SyncSite()
{
   if(MQLInfoInteger(MQL_TESTER) || TimeLocal() - siteTried < 30) return;
   siteTried = TimeLocal();
   if(InpToken == "") { siteState = "add your token"; return; }
   string r;
   int code = Http("GET", "ea/feed?symbol=" + _Symbol, "", r);
   if(code == 402) { siteState = "no active plan"; siteOk = 0; return; }
   if(code == 401) { siteState = "bad token"; siteOk = 0; return; }
   if(code != 200) { siteState = code == -1 ? "allow URL in options" : "error " + (string)code; return; }
   siteOk = TimeLocal(); siteState = "connected";
   siteSignal = Field(r, "signal"); pUp = Field(r, "p_up"); siteModel = Field(r, "model");
   siteAge = (int)StringToInteger(Field(r, "age")); headline = Field(r, "headline");
   siteRisk = Field(r, "risk") == "1";
   Http("POST", "snapshot", StringFormat("{\"balance\":%.2f,\"equity\":%.2f,\"open_positions\":%d,\"leverage\":%d,\"currency\":\"%s\"}",
        AccountInfoDouble(ACCOUNT_BALANCE), AccountInfoDouble(ACCOUNT_EQUITY), PositionsTotal(),
        (int)AccountInfoInteger(ACCOUNT_LEVERAGE), AccountInfoString(ACCOUNT_CURRENCY)), r);
}

// Report each new entry to the website
void OnTradeTransaction(const MqlTradeTransaction &t, const MqlTradeRequest &req, const MqlTradeResult &res)
{
   if(t.type != TRADE_TRANSACTION_DEAL_ADD || MQLInfoInteger(MQL_TESTER) || InpToken == "" || !HistoryDealSelect(t.deal)) return;
   if(HistoryDealGetInteger(t.deal, DEAL_MAGIC) != InpMagic || HistoryDealGetString(t.deal, DEAL_SYMBOL) != _Symbol ||
      HistoryDealGetInteger(t.deal, DEAL_ENTRY) != DEAL_ENTRY_IN) return;
   string r, side = HistoryDealGetInteger(t.deal, DEAL_TYPE) == DEAL_TYPE_BUY ? "buy" : "sell";
   double sl = PositionSelectByTicket(t.position) ? PositionGetDouble(POSITION_SL) : 0;
   int code = Http("POST", "trades", StringFormat("{\"symbol\":\"%s\",\"side\":\"%s\",\"volume\":%.2f,\"entry_price\":%f,\"stop_loss\":%f,\"ticket\":%I64u,\"mode\":\"%s\"}",
        _Symbol, side, HistoryDealGetDouble(t.deal, DEAL_VOLUME), HistoryDealGetDouble(t.deal, DEAL_PRICE), sl, t.order, IsDemo() ? "demo" : "live"), r);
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
      if(HistoryDealGetInteger(d, DEAL_MAGIC) != InpMagic || HistoryDealGetInteger(d, DEAL_ENTRY) != DEAL_ENTRY_OUT) continue;
      double p = HistoryDealGetDouble(d, DEAL_PROFIT) + HistoryDealGetDouble(d, DEAL_SWAP) + HistoryDealGetDouble(d, DEAL_COMMISSION);
      for(int k = 0; k < 3; k++)
         if(HistoryDealGetInteger(d, DEAL_TIME) >= since[k]) { n[k]++; pl[k] += p; if(p > 0) w[k]++; }
   }
   for(int k = 0; k < 3; k++)
      perf[k] = StringFormat("%.2f  (%d trades, %.0f%% win)", pl[k], n[k], n[k] > 0 ? 100.0 * w[k] / n[k] : 0);
}

void OnTick()
{
   DailyGuard();
   double atr = Val(hAtr, 1);
   if(atr <= 0) return;
   ManageStops(atr);                    // always protect open trades, even when paused

   datetime bar = iTime(_Symbol, InpTF, 0);
   if(bar == lastBar) return;
   lastBar = bar;
   CheckNews();

   if(!IsDemo() && !InpAllowLive) { gStatus = "LIVE account: trading disabled"; return; }
   if(Halted())                   { gStatus = "Daily loss limit hit"; return; }
   if(paused)                     { gStatus = "Paused"; return; }
   bool tester = (bool)MQLInfoInteger(MQL_TESTER);
   if(!tester && (siteOk == 0 || TimeLocal() - siteOk > 600)) { gStatus = "Subscription: " + siteState; return; }
   if(InpHeadlineBlock && siteRisk) { gStatus = "Risky headline: waiting"; return; }
   if(newsState == 1)             { gStatus = "Waiting for news to pass"; return; }
   if(SymbolInfoDouble(_Symbol, SYMBOL_ASK) - SymbolInfoDouble(_Symbol, SYMBOL_BID) > atr * InpMaxSpreadATR)
                                  { gStatus = "Spread too wide"; return; }

   int dir = (newsState == 2) ? NewsSignal() : TrendSignal();
   gStatus = "Watching";
   if(InpUseSignal && siteAge <= 30 && ((dir > 0 && siteSignal == "sell") || (dir < 0 && siteSignal == "buy")))
      { gStatus = "Website signal disagrees"; return; }
   if(dir != 0) Enter(dir, atr);
}

double Val(int handle, int shift)
{
   double b[1];
   return CopyBuffer(handle, 0, shift, 1, b) == 1 ? b[0] : 0;
}

// Pullback in the direction of the higher timeframe trend
int TrendSignal()
{
   double f = Val(hFast, 1), s = Val(hSlow, 1), ema = Val(hPull, 1);
   double r1 = Val(hRsi, 1), r2 = Val(hRsi, 2), close = iClose(_Symbol, InpTF, 1);
   if(f <= 0 || s <= 0 || r1 <= 0 || r2 <= 0) return 0;
   if(f > s && close > ema && r2 < 45 && r1 >= 45) return 1;
   if(f < s && close < ema && r2 > 55 && r1 <= 55) return -1;
   return 0;
}

// After a release: the last candle must agree with the surprise
int NewsSignal()
{
   double o = iOpen(_Symbol, InpTF, 1), c = iClose(_Symbol, InpTF, 1);
   if(newsBias > 0 && c > o && c > iHigh(_Symbol, InpTF, 2)) return 1;
   if(newsBias < 0 && c < o && c < iLow(_Symbol, InpTF, 2)) return -1;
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

bool Mine(int i)
{
   ulong t = PositionGetTicket(i);
   return t > 0 && PositionGetString(POSITION_SYMBOL) == _Symbol && PositionGetInteger(POSITION_MAGIC) == InpMagic;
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
      if(count > InpMaxAdds || !safe || (price - lastEntry) * dir < atr * InpAddStepATR) return;
   }
   double sl = NormalizeDouble(price - dir * atr * InpSL_ATR, _Digits);
   double tp = NormalizeDouble(price + dir * atr * InpTP_ATR, _Digits);
   double lots = Lots(dir, price, sl, count > 0 ? InpAddFactor : 1.0);
   if(lots <= 0) { gStatus = "Account too small for this stop"; return; }
   bool ok = dir > 0 ? trade.Buy(lots, _Symbol, 0, sl, tp, "BSB") : trade.Sell(lots, _Symbol, 0, sl, tp, "BSB");
   if(!ok) Print("Order failed: ", trade.ResultRetcodeDescription());
}

void ManageStops(double atr)
{
   double minGap = SymbolInfoInteger(_Symbol, SYMBOL_TRADE_STOPS_LEVEL) * _Point;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      if(!Mine(i)) continue;
      int d = PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY ? 1 : -1;
      double open = PositionGetDouble(POSITION_PRICE_OPEN), sl = PositionGetDouble(POSITION_SL);
      double price = SymbolInfoDouble(_Symbol, d > 0 ? SYMBOL_BID : SYMBOL_ASK);
      double gain = (price - open) * d, target = 0;
      if(gain >= atr * InpBE_ATR) target = open;
      if(gain >= atr * InpTrailStart)
      {
         double trail = price - d * atr * InpTrail_ATR;
         if((trail - open) * d > 0) target = trail;
      }
      if(target == 0 || (price - target) * d <= minGap) continue;
      target = NormalizeDouble(target, _Digits);
      if(sl == 0 || (target - sl) * d > atr * 0.1)      // only ever tighten
         trade.PositionModify(PositionGetInteger(POSITION_TICKET), target, PositionGetDouble(POSITION_TP));
   }
}

void CloseAll()
{
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);                   // all symbols, this EA only
      if(t > 0 && PositionGetInteger(POSITION_MAGIC) == InpMagic)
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
   if(eq <= GlobalVariableGet(GV("eq")) * (1 - InpDailyLossPct / 100.0)) GlobalVariableSet(GV("halt"), 1);
   if(Halted()) CloseAll();             // retried until everything is closed
}

//--- Dashboard
void Box(string n, int x, int y, int w, int h, color bg, ENUM_OBJECT type, string text = "", color fg = clrWhite)
{
   string name = P + n;
   if(ObjectFind(0, name) < 0) ObjectCreate(0, name, type, 0, 0, 0);
   ObjectSetInteger(0, name, OBJPROP_XDISTANCE, x);
   ObjectSetInteger(0, name, OBJPROP_YDISTANCE, y);
   if(type != OBJ_LABEL)
   {
      ObjectSetInteger(0, name, OBJPROP_XSIZE, w);
      ObjectSetInteger(0, name, OBJPROP_YSIZE, h);
      ObjectSetInteger(0, name, OBJPROP_BGCOLOR, bg);
   }
   if(type != OBJ_RECTANGLE_LABEL)
   {
      ObjectSetString(0, name, OBJPROP_TEXT, text);
      ObjectSetInteger(0, name, OBJPROP_COLOR, fg);
      ObjectSetInteger(0, name, OBJPROP_FONTSIZE, 9);
   }
}

void Row(int i, string key, string value, color c = clrWhite)
{
   int y = InpPanelY + 42 + i * 18;
   Box("k" + (string)i, 22, y, 0, 0, clrNONE, OBJ_LABEL, key, C'140,160,200');
   Box("v" + (string)i, 130, y, 0, 0, clrNONE, OBJ_LABEL, value, c);
}

void Draw()
{
   if(!minimized)   // panel first, so it sits behind the text
      Box("body", 10, InpPanelY + 32, 360, 354, C'18,26,52', OBJ_RECTANGLE_LABEL);
   Box("head", 10, InpPanelY, 360, 32, C'36,52,110', OBJ_RECTANGLE_LABEL);
   Box("title", 22, InpPanelY + 8, 0, 0, clrNONE, OBJ_LABEL, "BENTELY SNIPER", clrGold);
   Box("min", 334, InpPanelY + 4, 30, 24, C'60,80,150', OBJ_BUTTON, minimized ? "+" : "-");
   if(!minimized)
   {
      int n = 0; double pl = 0, vol = 0;
      for(int i = PositionsTotal() - 1; i >= 0; i--)
         if(Mine(i)) { n++; pl += PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP); vol += PositionGetDouble(POSITION_VOLUME); }
      double eq = AccountInfoDouble(ACCOUNT_EQUITY), start = GlobalVariableGet(GV("eq"));
      Row(0, "Account", IsDemo() ? "DEMO" : (InpAllowLive ? "LIVE - REAL MONEY" : "LIVE - locked"), IsDemo() ? clrAqua : clrOrangeRed);
      Row(1, "Balance", DoubleToString(AccountInfoDouble(ACCOUNT_BALANCE), 2));
      Row(2, "Equity", DoubleToString(eq, 2));
      Row(3, "Today", DoubleToString(eq - start, 2), eq >= start ? clrLime : clrTomato);
      Row(4, "Positions", StringFormat("%d  (%.2f lots)", n, vol));
      Row(5, "Open P/L", DoubleToString(pl, 2), pl >= 0 ? clrLime : clrTomato);
      Row(6, "Spread", (string)SymbolInfoInteger(_Symbol, SYMBOL_SPREAD) + " points");
      Row(7, "News", StringSubstr(newsText, 0, 28), newsState == 0 ? clrWhite : clrOrange);
      Row(8, "Website", siteState, siteState == "connected" ? clrLime : clrOrange);
      Row(9, "Model", siteModel);
      Row(10, "Signal", siteSignal + "  p_up " + pUp + (siteAge < 9999 ? "  " + (string)siteAge + "m ago" : ""), clrAqua);
      Row(11, "Headline", StringSubstr(headline, 0, 34), siteRisk ? clrOrange : clrWhite);
      Row(12, "Closed today", perf[0]);
      Row(13, "Closed 7 days", perf[1]);
      Row(14, "Closed 30 days", perf[2]);
      Row(15, "Status", gStatus, clrGold);
      Box("pause", 22, InpPanelY + 344, 162, 30, paused ? C'20,150,90' : C'200,130,20', OBJ_BUTTON, paused ? "RESUME" : "PAUSE");
      Box("close", 196, InpPanelY + 344, 162, 30, C'190,50,50', OBJ_BUTTON, "CLOSE ALL");
   }
   ChartRedraw();
}

void OnChartEvent(const int id, const long &lp, const double &dp, const string &name)
{
   if(id != CHARTEVENT_OBJECT_CLICK) return;
   if(name == P + "min") { minimized = !minimized; ObjectsDeleteAll(0, P); }
   else if(name == P + "pause") paused = !paused;
   else if(name == P + "close") { paused = true; CloseAll(); }
   else return;
   ObjectSetInteger(0, name, OBJPROP_STATE, false);
   Draw();
}
//+------------------------------------------------------------------+
